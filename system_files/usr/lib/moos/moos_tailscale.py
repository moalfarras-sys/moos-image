"""Read-only Tailscale diagnostics for Mawj (Mo PC Remote).

Reads `tailscale status --json` and `tailscale serve status --json` with bounded
timeouts, parses them strictly, and reports problems that plain `tailscale status`
hides — most notably an expired peer or self node key (Tailscale keeps showing an
expired phone as "-" or online while dropping every packet and removing its route).

Never modifies Tailscale state, never touches credentials, and never claims healthy
when the CLI is missing, times out, or returns malformed JSON.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import math
import os
import re
import stat
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

DEFAULT_PORT = 8765
EXPIRY_WARNING_DAYS = 14
ADMIN_MACHINES_URL = "https://login.tailscale.com/admin/machines"
MOBILE_OSES = frozenset({"ios", "android"})
TS_NET_HOST = re.compile(r"[a-zA-Z0-9.-]+\.ts\.net")
TS_ENDPOINT = re.compile(r"[a-zA-Z0-9.-]+\.ts\.net:([0-9]{1,5})")
NUMBERED_HOST = re.compile(r"^(.+)-([0-9]+)$")
MAX_HEALTH_ITEMS = 5
MAX_HEALTH_CHARS = 240
MAX_PEERS_REPORTED = 12


def configured_port(environ=None) -> int:
    """Return the port published by the running agent, else settings.json, else 8765."""
    env = os.environ if environ is None else environ
    runtime = env.get("XDG_RUNTIME_DIR")
    if runtime and os.path.isabs(runtime):
        try:
            with open(os.path.join(runtime, "mo-remote", "endpoint.json"), encoding="utf-8") as source:
                endpoint = json.load(source)
            port = endpoint.get("port")
            pid = endpoint.get("pid")
            if (
                endpoint.get("schema") == 1
                and isinstance(port, int) and not isinstance(port, bool)
                and 0 < port < 65536
                and isinstance(pid, int) and not isinstance(pid, bool) and pid > 0
            ):
                os.kill(pid, 0)
                return port
        except (OSError, ValueError, TypeError, AttributeError):
            pass
    data_home = env.get("XDG_DATA_HOME")
    if not data_home:
        home = env.get("HOME") or os.path.expanduser("~")
        data_home = os.path.join(home, ".local", "share")
    try:
        with open(os.path.join(data_home, "MoRemotePersonal", "settings.json"), encoding="utf-8") as source:
            settings = json.load(source)
        port = settings.get("Port", settings.get("port"))
        if isinstance(port, int) and not isinstance(port, bool) and 0 < port < 65536:
            return port
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return DEFAULT_PORT


def parse_iso_utc(value: object) -> datetime | None:
    """Parse a Go RFC3339/RFC3339Nano timestamp into UTC, ignoring zero sentinels."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or text.startswith("0001-01-01"):
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    match = re.fullmatch(
        r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?([+-]\d{2}:\d{2})",
        text,
    )
    if not match:
        return None
    head, frac, offset = match.groups()
    if frac:
        frac = (frac[:6]).ljust(6, "0")
        normalized = f"{head}.{frac}{offset}"
    else:
        normalized = f"{head}{offset}"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.year < 2000:
        return None
    return parsed.astimezone(timezone.utc)


def days_until(value: object, now: datetime) -> int | None:
    """Whole days remaining until expiry (negative when already past)."""
    expiry = parse_iso_utc(value)
    if expiry is None:
        return None
    return math.floor((expiry - now).total_seconds() / 86400.0)


def peer_display_name(peer: dict) -> str:
    """Prefer the unique MagicDNS short name over generic HostName (iOS sends 'localhost')."""
    dns = peer.get("DNSName")
    if isinstance(dns, str):
        stripped = dns.strip().rstrip(".")
        if stripped:
            return stripped.split(".", 1)[0]
    host = peer.get("HostName")
    if isinstance(host, str) and host.strip():
        return host.strip()
    return "unknown"


def _serve_route_status(serve: object, dns_name: str, port: int) -> tuple[bool, str, bool]:
    """Validate `tailscale serve status --json` strictly.

    Returns (serve_ok, serve_problem, has_legacy_audio_mount).
    """
    if not isinstance(serve, dict) or not dns_name or not TS_NET_HOST.fullmatch(dns_name):
        return (False, "invalid", False)
    if type(port) is not int or not 1 <= port <= 65535:
        return (False, "invalid", False)
    funnel = serve.get("AllowFunnel", {})
    if not isinstance(funnel, dict) or any(type(value) is not bool for value in funnel.values()):
        return (False, "invalid", False)
    tcp_map = serve.get("TCP")
    web_map = serve.get("Web")
    if not isinstance(tcp_map, dict) or not isinstance(web_map, dict):
        return (False, "missing", False)

    target_endpoint = f"{dns_name}:443"
    web_entry = web_map.get(target_endpoint)
    handlers = web_entry.get("Handlers") if isinstance(web_entry, dict) else None
    has_audio = isinstance(handlers, dict) and "/audio" in handlers

    # Refuse public Funnel exposure of Mawj itself, while allowing an unrelated
    # public service on another HTTPS port/path (matching mo-remote-greeter).
    for endpoint, public in funnel.items():
        if not public:
            continue
        match = TS_ENDPOINT.fullmatch(endpoint) if isinstance(endpoint, str) else None
        if not match or not 1 <= int(match[1]) <= 65535 or endpoint == target_endpoint:
            return (False, "funnel", has_audio)
        public_tcp = tcp_map.get(match[1])
        public_web = web_map.get(endpoint)
        if (
            not isinstance(public_tcp, dict)
            or public_tcp.get("HTTPS") is not True
            or public_tcp.get("TCPForward") is not None
            or not isinstance(public_web, dict)
            or not isinstance(public_web.get("Handlers"), dict)
        ):
            return (False, "funnel", has_audio)
        for handler in public_web["Handlers"].values():
            if not isinstance(handler, dict):
                return (False, "invalid", has_audio)
            if "Proxy" not in handler:
                continue
            try:
                parsed = urlsplit(handler["Proxy"])
                if (
                    parsed.scheme not in ("http", "https")
                    or not parsed.hostname
                    or parsed.username is not None
                    or parsed.password is not None
                    or parsed.port == port
                ):
                    return (False, "funnel", has_audio)
            except (ValueError, TypeError, AttributeError):
                return (False, "invalid", has_audio)

    tcp = tcp_map.get("443")
    if not isinstance(tcp, dict) or not isinstance(handlers, dict):
        return (False, "missing", has_audio)
    root = handlers.get("/")
    if not isinstance(root, dict):
        return (False, "missing", has_audio)
    proxy = root.get("Proxy")
    expected = (f"http://127.0.0.1:{port}", f"http://localhost:{port}")
    if tcp.get("TCPForward") is not None:
        return (False, "mismatch", has_audio)
    # A more specific handler can direct the diagnostic away from the app.
    for path in ("/api", "/api/", "/api/status"):
        if path in handlers and handlers[path] != root:
            return (False, "mismatch", has_audio)
    if tcp.get("HTTPS") is True and proxy in expected:
        return (True, "", has_audio)
    return (False, "mismatch", has_audio)


def _find_duplicate_host(dns_name: str, peers: dict) -> str:
    """Detect when this node received a `-1`/`-2` suffix due to an offline stale node."""
    if not dns_name or "." not in dns_name:
        return ""
    short, suffix = dns_name.split(".", 1)
    match = NUMBERED_HOST.fullmatch(short)
    if not match:
        return ""
    bare_fqdn = f"{match.group(1)}.{suffix}".lower()
    for peer in peers.values():
        if not isinstance(peer, dict):
            continue
        peer_dns = peer.get("DNSName")
        if not isinstance(peer_dns, str):
            continue
        if peer_dns.strip().rstrip(".").lower() == bare_fqdn and peer.get("Online") is not True:
            return peer_dns.strip().rstrip(".")
    return ""


def _empty(state: str, *, available: bool) -> dict:
    return {
        "available": available,
        "state": state,
        "backendState": "",
        "dnsName": "",
        "url": "",
        "serveOk": False,
        "serveProblem": "",
        "hasLegacyAudioMount": False,
        "health": [],
        "selfExpired": False,
        "selfKeyExpiry": "",
        "selfExpiryDays": None,
        "expiredPeers": [],
        "expiringPeers": [],
        "duplicateHost": "",
    }


def key_expired(node, now=None):
    """Treat the expiry instant itself as expired, even before a daemon refresh."""
    if not isinstance(node, dict):
        return False
    expiry = parse_iso_utc(node.get("KeyExpiry"))
    return node.get("Expired") is True or (expiry is not None and expiry <= (now or datetime.now(timezone.utc)))


def mobile_key_warning(status, now):
    """Online describes coordination, not key validity. Only inspect our own mobile peers."""
    owner = status.get("Self")
    peers = status.get("Peer")
    if not isinstance(owner, dict) or not owner.get("UserID") or not isinstance(peers, dict):
        return None
    soon = False
    for peer in peers.values():
        if (not isinstance(peer, dict) or peer.get("UserID") != owner["UserID"]
                or peer.get("OS") not in ("iOS", "android", "Android")):
            continue
        expired = peer.get("Expired") is True
        if not expired:
            expiry = parse_iso_utc(peer.get("KeyExpiry"))
            if expiry is None:
                continue
            expired = expiry <= now
            soon |= expiry <= now + timedelta(days=7)
        if expired:
            return (
                "انتهت صلاحية مفتاح Tailscale لأحد أجهزتك المحمولة. افتح Tailscale على الجهاز وجدّد تسجيل الدخول، ثم افتح موج.",
                "A mobile device on your account has an expired Tailscale key. Sign in again in Tailscale on that device, then open Mawj.")
    if soon:
        return (
            "تنتهي صلاحية مفتاح Tailscale لأحد أجهزتك المحمولة خلال أسبوع. جدّد تسجيل الدخول على الجهاز لتجنّب انقطاع الاتصال.",
            "A mobile Tailscale key expires within a week. Sign in again on that device to avoid losing access.")
    return None


def inspect(
    node: object,
    serve: object = None,
    port: int = DEFAULT_PORT,
    now: datetime | None = None,
) -> dict:
    """Interpret parsed `tailscale status --json` and `tailscale serve status --json`."""
    if not isinstance(node, dict):
        return _empty("unknown", available=True)
    backend = node.get("BackendState")
    if not isinstance(backend, str) or not backend:
        return _empty("unknown", available=True)

    current = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    own = node.get("Self")
    if not isinstance(own, dict):
        own = {}
    dns_raw = own.get("DNSName")
    dns_name = dns_raw.strip().rstrip(".") if isinstance(dns_raw, str) else ""
    self_expiry_raw = own.get("KeyExpiry")
    self_expiry = self_expiry_raw.strip() if isinstance(self_expiry_raw, str) and parse_iso_utc(self_expiry_raw) else ""
    self_days = days_until(self_expiry, current) if self_expiry else None
    self_expired = key_expired(own, current)

    health_raw = node.get("Health")
    health = []
    if isinstance(health_raw, list):
        for entry in health_raw:
            if isinstance(entry, str) and entry.strip():
                health.append(" ".join(entry.split())[:MAX_HEALTH_CHARS])
                if len(health) >= MAX_HEALTH_ITEMS:
                    break

    peers_raw = node.get("Peer")
    peers = peers_raw if isinstance(peers_raw, dict) else {}
    expired_peers = []
    expiring_peers = []
    for peer in peers.values():
        if not isinstance(peer, dict) or not own.get("UserID") or peer.get("UserID") != own["UserID"]:
            continue
        p_expiry_raw = peer.get("KeyExpiry")
        p_expiry = p_expiry_raw.strip() if isinstance(p_expiry_raw, str) and parse_iso_utc(p_expiry_raw) else ""
        p_days = days_until(p_expiry, current) if p_expiry else None
        p_expired = key_expired(peer, current)
        os_name = peer.get("OS").strip() if isinstance(peer.get("OS"), str) else ""
        online = peer.get("Online") is True
        p_dns = peer.get("DNSName").strip().rstrip(".") if isinstance(peer.get("DNSName"), str) else ""
        p_last = peer.get("LastSeen").strip() if isinstance(peer.get("LastSeen"), str) and parse_iso_utc(peer.get("LastSeen")) else ""
        item = {
            "name": peer_display_name(peer),
            "dnsName": p_dns,
            "os": os_name,
            "keyExpiry": p_expiry,
            "lastSeen": p_last,
            "isMobile": os_name.lower() in MOBILE_OSES,
            "online": online,
        }
        if p_expired:
            expired_peers.append(item)
        elif p_days is not None and 0 <= p_days <= EXPIRY_WARNING_DAYS:
            expiring_peers.append({**item, "daysLeft": p_days})

    expired_peers.sort(key=lambda p: (not p["isMobile"], not p["online"], p["name"].lower()))
    expiring_peers.sort(key=lambda p: (p["daysLeft"], not p["isMobile"], p["name"].lower()))
    expired_peers = expired_peers[:MAX_PEERS_REPORTED]
    expiring_peers = expiring_peers[:MAX_PEERS_REPORTED]
    duplicate_host = _find_duplicate_host(dns_name, peers) if dns_name else ""

    serve_ok = False
    serve_problem = ""
    has_audio = False
    if backend == "Running":
        serve_ok, serve_problem, has_audio = _serve_route_status(serve, dns_name, port)

    # Serve settings can survive disconnection. Never offer the QR/link solely
    # because the daemon is running and a proxy was configured in the past.
    self_online = own.get("Online")
    url = f"https://{dns_name}/" if serve_ok and not self_expired and self_online is True else ""

    if backend in ("NeedsLogin", "NoState"):
        state = "needs_login"
    elif backend == "Stopped":
        state = "stopped"
    elif backend != "Running":
        state = "unknown"
    elif self_expired:
        state = "self_expired"
    elif serve_problem == "funnel":
        state = "serve_funnel"
    elif self_online is False:
        state = "self_offline"
    elif self_online is not True:
        state = "online_unknown"
    elif serve_problem == "mismatch":
        state = "serve_mismatch"
    elif serve_problem in ("missing", "invalid"):
        state = "serve_missing"
    elif expired_peers:
        state = "peer_expired"
    elif (self_days is not None and 0 <= self_days <= EXPIRY_WARNING_DAYS) or expiring_peers:
        state = "expiring_soon"
    elif health:
        state = "health_warning"
    else:
        state = "ok"

    return {
        "available": True,
        "state": state,
        "backendState": backend,
        "dnsName": dns_name,
        "url": url,
        "serveOk": serve_ok,
        "serveProblem": serve_problem,
        "hasLegacyAudioMount": has_audio,
        "health": health,
        "selfExpired": self_expired,
        "selfKeyExpiry": self_expiry,
        "selfExpiryDays": self_days,
        "mobileWarning": mobile_key_warning(node, current),
        "expiredPeers": expired_peers,
        "expiringPeers": expiring_peers,
        "duplicateHost": duplicate_host,
    }


def _run_json(argv: list[str], timeout: float) -> tuple[bool, object]:
    """Return (binary_present, parsed_json_or_None)."""
    try:
        result = subprocess.run(
            argv,
            text=True,
            capture_output=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        return (False, None)
    except (OSError, subprocess.SubprocessError):
        return (True, None)
    if result.returncode != 0:
        return (True, None)
    try:
        return (True, json.loads(result.stdout or ""))
    except ValueError:
        return (True, None)


def collect(port: int | None = None, timeout: float = 5.0) -> dict:
    """Query the local Tailscale daemon (read-only) and classify Mawj reachability."""
    resolved_port = configured_port() if port is None else port
    present, node = _run_json(["tailscale", "status", "--json"], timeout=timeout)
    if not present:
        return _empty("unavailable", available=False)
    if not isinstance(node, dict):
        return _empty("unknown", available=True)
    serve = None
    if node.get("BackendState") == "Running":
        _, serve = _run_json(["tailscale", "serve", "status", "--json"], timeout=timeout)
    return inspect(node, serve, port=resolved_port)


def status_label(diag: dict) -> tuple[str, str]:
    """Short (Arabic, English) row label for the Tailscale status line."""
    state = diag.get("state")
    return {
        "ok": ("نشطة وجاهزة", "active and ready"),
        "peer_expired": ("مفتاح جهاز منتهٍ", "device key expired"),
        "expiring_soon": ("مفتاح ينتهي قريباً", "key expiring soon"),
        "self_expired": ("انتهت صلاحية هذا الجهاز", "this device's key expired"),
        "needs_login": ("تحتاج تسجيل دخول", "sign-in required"),
        "stopped": ("متوقفة", "stopped"),
        "self_offline": ("الجهاز غير متصل", "this device is offline"),
        "online_unknown": ("اتصال الجهاز غير مؤكّد", "device connectivity unverified"),
        "serve_missing": ("الرابط الخاص غير مهيّأ", "private URL not configured"),
        "serve_mismatch": ("الرابط الخاص يشير لمنفذ آخر", "private URL points elsewhere"),
        "serve_funnel": ("الرابط مكشوف للإنترنت", "public exposure detected"),
        "health_warning": ("تحذير في الاتصال", "connection warning"),
        "unavailable": ("غير مثبّتة", "not installed"),
    }.get(state, ("تعذّر التحقق", "could not verify"))


def warning_messages(diag: dict) -> tuple[str, str] | None:
    """Return actionable (Arabic, English) guidance, or None when completely healthy."""
    state = diag.get("state")
    duplicate = diag.get("duplicateHost") or ""
    dns_name = diag.get("dnsName") or ""

    def with_duplicate(ar: str, en: str) -> tuple[str, str]:
        if duplicate and dns_name:
            return (
                f"{ar}\nملاحظة: يوجد جهاز قديم غير متصل باسم {duplicate}. استخدم {dns_name} على هاتفك أو احذف الجهاز القديم من لوحة Tailscale.",
                f"{en}\nNote: an older offline node holds {duplicate}. Use {dns_name} on your phone or remove the old node in the Tailscale admin console.",
            )
        return (ar, en)

    if state == "ok":
        if duplicate and dns_name:
            return (
                f"يوجد جهاز قديم غير متصل باسم {duplicate}. تأكد أن هاتفك يفتح {dns_name}.",
                f"An older offline node holds {duplicate}. Make sure your phone opens {dns_name}.",
            )
        return None
    if state == "unavailable":
        return with_duplicate(
            "Tailscale غير مثبّت على هذا الجهاز، لذلك لن يتمكن الهاتف من الاتصال عبر رابط خاص.",
            "Tailscale is not installed on this device, so your phone cannot connect over a private address.",
        )
    if state == "unknown":
        return with_duplicate(
            "تعذّر التحقق من حالة Tailscale. تأكد أن خدمة tailscaled تعمل ثم اضغط «تحديث».",
            "Could not verify Tailscale state. Check that tailscaled is running and click Refresh.",
        )
    if state == "needs_login":
        return with_duplicate(
            "جهاز Tailscale يحتاج إلى تسجيل دخول. اضغط «تفعيل الوصول من أي مكان» وأعد المصادقة.",
            "Tailscale needs sign-in on this PC. Press Enable access from anywhere to sign in again.",
        )
    if state == "stopped":
        return with_duplicate(
            "شبكة Tailscale متوقفة على هذا الجهاز. شغّلها أو اضغط «تفعيل الوصول من أي مكان».",
            "Tailscale is stopped on this PC. Turn it on or press Enable access from anywhere.",
        )
    if state == "self_offline":
        return ("يظهر هذا الجهاز غير متصل بشبكة Tailscale. تحقّق من الشبكة وأبقِ الجلسة الحالية مفتوحة.",
                "Tailscale reports this device offline. Check connectivity and keep your current session open.")
    if state == "online_unknown":
        return ("تعذّر التأكد من اتصال هذا الجهاز بشبكة Tailscale. أعد الفحص قبل مغادرة الجلسة.",
                "Could not verify this device’s Tailscale connection. Check again before leaving this session.")
    if state == "self_expired":
        return with_duplicate(
            "انتهت صلاحية مفتاح Tailscale لهذا الحاسوب، لذلك يحجب Tailscale اتصال الهاتف. أعد تسجيل الدخول عبر «تفعيل الوصول من أي مكان».",
            "This PC's Tailscale key has expired, so Tailscale blocks phone connections. Sign in again via Enable access from anywhere.",
        )
    if state == "serve_funnel":
        return with_duplicate(
            "تم رفض الرابط لأن Tailscale Funnel يبدو مكشوفاً للإنترنت العام. أوقف Funnel للرابط الخاص بموج.",
            "The private link was refused because Tailscale Funnel exposes this port publicly. Disable Funnel for Mawj.",
        )
    if state == "serve_mismatch":
        return with_duplicate(
            "رابط Tailscale Serve لا يشير إلى منفذ موج الحالي. اضغط «تفعيل الوصول من أي مكان» لإصلاح التوجيه.",
            "Tailscale Serve does not point to Mawj's current port. Press Enable access from anywhere to repair routing.",
        )
    if state == "serve_missing":
        return with_duplicate(
            "لم يُفعّل رابط HTTPS الخاص على Tailscale لهذا المنفذ بعد. اضغط «تفعيل الوصول من أي مكان» لإعداده.",
            "The private Tailscale HTTPS address is not configured for this port yet. Press Enable access from anywhere to set it up.",
        )
    if state == "peer_expired":
        expired = diag.get("expiredPeers") or []
        names = "، ".join(p.get("name", "?") for p in expired[:4])
        names_en = ", ".join(p.get("name", "?") for p in expired[:4])
        return with_duplicate(
            f"انتهت صلاحية مفتاح Tailscale للجهاز: {names}. يحجب Tailscale أي اتصال من هذا الجهاز حتى تعيد تسجيل الدخول داخل تطبيق Tailscale عليه. راجع أجهزتك في {ADMIN_MACHINES_URL}.",
            f"Tailscale key expired for: {names_en}. Tailscale blocks every packet from that device until you sign in again in the Tailscale app on it. Review your devices at {ADMIN_MACHINES_URL}.",
        )
    if state == "expiring_soon":
        parts_ar = []
        parts_en = []
        self_days = diag.get("selfExpiryDays")
        if self_days is not None and 0 <= self_days <= EXPIRY_WARNING_DAYS:
            parts_ar.append(f"هذا الحاسوب ({self_days} يوم)")
            parts_en.append(f"this PC ({self_days}d)")
        for peer in (diag.get("expiringPeers") or [])[:4]:
            parts_ar.append(f"{peer.get('name', '?')} ({peer.get('daysLeft', '?')} يوم)")
            parts_en.append(f"{peer.get('name', '?')} ({peer.get('daysLeft', '?')}d)")
        return with_duplicate(
            f"قرب انتهاء مفتاح Tailscale لـ: {'، '.join(parts_ar)}. جدّد تسجيل الدخول على الأجهزة المذكورة قبل انتهاء الصلاحية.",
            f"Tailscale key expires soon for: {', '.join(parts_en)}. Sign in again on each affected device before the key expires.",
        )
    if state == "health_warning":
        first = (diag.get("health") or [""])[0]
        return with_duplicate(
            f"تحذير من Tailscale: {first}",
            f"Tailscale warning: {first}",
        )
    return None


def _session_units():
    """Track both unit invocations across the check, including a fast restart."""
    ids = []
    for unit in ("mo-remote-personal.service", "mo-remote-watchdog.timer"):
        result = subprocess.run(
            ["/usr/bin/systemctl", "--user", "show", unit, "-p", "ActiveState",
             "-p", "UnitFileState", "-p", "InvocationID"],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=3, check=True,
        )
        fields = dict(line.split("=", 1) for line in result.stdout.splitlines())
        invocation = fields.get("InvocationID", "")
        if (fields.get("ActiveState") != "active" or fields.get("UnitFileState") != "enabled"
                or not re.fullmatch("[0-9a-f]{32}", invocation) or invocation == "0" * 32):
            return None
        ids.append(invocation)
    return tuple(ids)


def _session_endpoint():
    # configured_port() can fall back to a preference. A live check cannot.
    uid = os.getuid()
    path = f"/run/user/{uid}/mo-remote/endpoint.json"
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > 4096):
            return None
        data = json.loads(os.read(fd, 4097))
    finally:
        os.close(fd)
    if not isinstance(data, dict) or type(data.get("schema")) is not int or data["schema"] != 1:
        return None
    pid, port = data.get("pid"), data.get("port")
    if type(pid) is not int or not 1 < pid <= 2**31 - 1 or type(port) is not int or not 0 < port < 65536:
        return None
    group = f"0::/user.slice/user-{uid}.slice/user@{uid}.service/app.slice/mo-remote-personal.service"
    if group not in Path(f"/proc/{pid}/cgroup").read_text().splitlines():
        return None
    return pid, port, info.st_ino, info.st_ctime_ns


def _ready_scope(base):
    # A separate process for each request. No cookies, proxy, redirects or TLS exceptions.
    result = subprocess.run(
        ["/usr/bin/curl", "-qfsS", "--noproxy", "*", "--max-time", "4", "--max-filesize", "65536",
         "--write-out", "\\n%{http_code}", base + "api/status"],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=5, check=True,
    )
    body, _, code = result.stdout.rpartition("\n")
    data = json.loads(body)
    if code != "200" or not isinstance(data, dict):
        return None
    scope = data.get("credentialScope")
    if (data.get("firstRun") is False and data.get("preLogin") is False
            and data.get("locked") is False and type(data.get("lockoutSeconds")) is int
            and data["lockoutSeconds"] == 0 and isinstance(data.get("input"), dict)
            and data["input"].get("ready") is True and isinstance(scope, str)
            and re.fullmatch("account-[a-f0-9]{24}", scope)):
        return scope
    return None


def session_report():
    """Opt-in host checks only. The remote viewer must confirm its own picture."""
    result = {"units": False, "local": False, "privateRequests": 0, "stable": False,
              "route": "unknown", "viewerVerified": False}
    try:
        units = _session_units()
        if not units:
            return result
        result["units"] = True
        endpoint = _session_endpoint()
        if not endpoint:
            return result
        port = endpoint[1]
        scope = _ready_scope(f"http://127.0.0.1:{port}/")
        if not scope:
            return result
        result["local"] = True
        diag = collect(port=port, timeout=3)
        result["route"] = diag["state"]
        url = diag["url"]
        if (not url or diag["serveOk"] is not True or not TS_NET_HOST.fullmatch(diag["dnsName"])
                or url != f'https://{diag["dnsName"]}/'):
            return result
        for _ in range(2):
            if _ready_scope(url) != scope:
                return result
            result["privateRequests"] += 1
        after = collect(port=port, timeout=3)
        result["route"] = after["state"]
        result["stable"] = (after["url"] == url and after["serveOk"] is True
                            and endpoint == _session_endpoint() and units == _session_units())
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        pass
    return result


if __name__ == "__main__":
    if sys.argv[1:] != ["--session"]:
        sys.exit(2)
    report = session_report()
    print(json.dumps(report))
    sys.exit(0 if report["stable"] else 1)
