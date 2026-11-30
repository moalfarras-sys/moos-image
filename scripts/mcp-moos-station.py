#!/usr/bin/env python3
"""moos-station — a read-only MCP server for the questions every MoOS agent must ask first.

AGENTS.md requires identifying the physical host, the booted and staged signed deployments,
the desktop session, output geometry and scale, the installed component and every live
development copy BEFORE editing. Agents re-derived that from a dozen shell commands and
regularly missed one (a ~/.local copy shadowing /usr, a staged deployment, a failed unit).
This server answers it in one call each, and changes nothing:

  station_overview  host, booted/staged/rollback deployments, session, outputs, failed units
  live_copies       user-local files that shadow the signed image, runtime drop-ins and the
                    documented live-copy records under ~/.local/state/moos/live-*
  kwin_state        which MoOS KWin scripts and effects are loaded, and kwinrc overrides
  store_state       Mo Store's index, last job, pending updates and kept files

Standard library only, JSON-RPC 2.0 over stdio (MCP). Every command is read-only, bounded by
a timeout and run through `flatpak-spawn --host` when the agent runs inside a Flatpak editor.
See docs/MCP.md.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# MCP versions whose initialize/tools/list/tools/call this server implements, newest first.
SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")
PROTOCOL = SUPPORTED[0]
HOME = Path.home()
IN_FLATPAK = Path("/.flatpak-info").exists()


def image_root() -> Path | None:
    """Where this process sees the booted image's /usr and /etc, or None.

    Inside a Flatpak editor /usr and /etc are the runtime's own; the host's appear under
    /run/host only when the app may read them (VS Code's --filesystem=host grants it).
    Without that view an answer about the image would describe the sandbox, so callers
    report it as unavailable instead. MOOS_STATION_ROOT names a root explicitly (tests,
    a mounted deployment).
    """
    explicit = os.environ.get("MOOS_STATION_ROOT")
    if explicit:
        return Path(explicit)
    if not IN_FLATPAK:
        return Path("/")
    host_root = Path("/run/host")
    return host_root if (host_root / "usr/share").is_dir() else None
QDBUS = "/usr/lib64/qt6/bin/qdbus"
SCRIPTS = ("moos-arrange", "moos-nasaq")
EFFECTS = ("moos-glide", "moos-quiet-lift", "blur", "maximize", "magiclamp", "scale")


def host(argv: list[str], timeout: float = 10, limit: int = 200_000) -> tuple[int, str]:
    command = (["flatpak-spawn", "--host", *argv] if IN_FLATPAK and shutil.which("flatpak-spawn") else argv)
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                              stdin=subprocess.DEVNULL)
        return done.returncode, done.stdout[:limit]
    except (OSError, subprocess.TimeoutExpired) as error:
        return 127, f"unavailable: {error}"


def read_text(path: Path, limit: int = 64 * 1024) -> str:
    try:
        with path.open("rb") as stream:
            return stream.read(limit).decode("utf-8", "replace")
    except OSError:
        return ""


def os_release() -> dict:
    root = image_root()
    candidates = [root / "etc/os-release", root / "usr/lib/os-release"] if root else []
    if IN_FLATPAK:
        candidates.append(Path("/run/host/os-release"))  # flatpak always shares this one
    text = next((read_text(path) for path in candidates if read_text(path)), "")
    if not text:
        return {"unavailable": "this sandbox cannot read the host's os-release"}
    fields = {}
    for line in text.splitlines():
        key, _, value = line.partition("=")
        if key in ("NAME", "VERSION", "VERSION_ID", "IMAGE_NAME", "IMAGE_VERSION", "VARIANT_ID"):
            fields[key] = value.strip().strip('"')
    return fields


def deployments() -> list[dict] | str:
    # Every deployment carries its package diff: the document is megabytes, not kilobytes.
    code, out = host(["rpm-ostree", "status", "--json"], timeout=30, limit=64 * 1024 * 1024)
    if code:
        return f"rpm-ostree status failed ({code})"
    try:
        data = json.loads(out)
    except ValueError:
        return "rpm-ostree status returned no JSON"
    result = []
    for item in data.get("deployments", []):
        digest = item.get("container-image-reference-digest") or ""
        result.append({
            "version": item.get("version"),
            "booted": bool(item.get("booted")), "staged": bool(item.get("staged")),
            "pinned": bool(item.get("pinned")),
            "digest": digest.split(":")[-1][:12] if digest else None,
            "origin": (item.get("container-image-reference") or "").split("@")[0][:160],
        })
    return result


def outputs() -> list[dict] | str:
    code, out = host(["kscreen-doctor", "-j"], timeout=10)
    if code:
        return f"kscreen-doctor failed ({code})"
    try:
        data = json.loads(out)
    except ValueError:
        return "kscreen-doctor returned no JSON"
    result = []
    for output in data.get("outputs", []):
        mode = next((m for m in output.get("modes", []) if m.get("id") == output.get("currentModeId")), {})
        size = mode.get("size") or {}
        result.append({
            "name": output.get("name"), "connected": output.get("connected"), "enabled": output.get("enabled"),
            "mode": f"{size.get('width')}x{size.get('height')}@{round(mode.get('refreshRate') or 0, 2)}" if mode else None,
            "scale": output.get("scale"), "rotation": output.get("rotation"),
            "logical": output.get("pos") and {**output.get("pos"), **(output.get("size") or {})},
        })
    return result


def failed_units() -> dict:
    result = {}
    for scope, argv in (("system", ["systemctl", "--failed", "--no-legend", "--plain", "--no-pager"]),
                        ("user", ["systemctl", "--user", "--failed", "--no-legend", "--plain", "--no-pager"])):
        code, out = host(argv)
        result[scope] = ("unknown" if code else [line.split()[0] for line in out.splitlines() if line.strip()])
    return result


def station_overview() -> dict:
    code, kernel = host(["uname", "-r"])
    code_up, uptime = host(["cat", "/proc/uptime"])
    return {
        "os": os_release(),
        "kernel": kernel.strip() if not code else None,
        "uptime_hours": round(float(uptime.split()[0]) / 3600, 2) if not code_up and uptime.split() else None,
        "session": {key: os.environ.get(key) for key in ("XDG_SESSION_TYPE", "XDG_CURRENT_DESKTOP", "WAYLAND_DISPLAY", "LANG")},
        "deployments": deployments(),
        "outputs": outputs(),
        "failed_units": failed_units(),
        "note": "A staged deployment applies at the next reboot; source and live copies are not signed delivery.",
    }


def shadows(user_root: Path, system_root: Path, depth: int) -> list[dict]:
    found = []
    if not user_root.is_dir():
        return found
    for child in sorted(user_root.iterdir()):
        if child.name.startswith("."):
            continue
        twin = system_root / child.name
        if depth > 0 and child.is_dir() and not child.is_symlink():
            found += shadows(child, twin, depth - 1)
        elif twin.exists():
            same = None
            if child.is_file() and twin.is_file():
                same = child.read_bytes() == twin.read_bytes() if child.stat().st_size < 4_000_000 else None
            found.append({"user": str(child), "shadows": str(twin), "identical": same})
    return found


def live_copies() -> dict:
    data = HOME / ".local/share"
    root = image_root()
    copies, units, new_user_only = [], [], []
    if root is not None:
        share = root / "usr/share"
        for relative, depth in (("kwin/scripts", 0), ("kwin/effects", 0), ("plasma/plasmoids", 0),
                                ("plasma/look-and-feel", 0), ("plasma/desktoptheme", 0), ("aurorae/themes", 0),
                                ("icons/hicolor", 2), ("applications", 0), ("color-schemes", 0)):
            copies += shadows(data / relative, share / relative, depth)
        units = shadows(HOME / ".config/systemd/user", root / "usr/lib/systemd/user", 0)
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "systemd/user"
    dropins = sorted(str(p) for p in runtime.glob("*.d/*.conf")) if runtime.is_dir() else []
    records = []
    for readme in sorted((HOME / ".local/state/moos").glob("live-*/README")):
        records.append({"record": str(readme.parent), "first_lines": read_text(readme, 1200).splitlines()[:6]})
    if root is not None:
        for relative in ("kwin/scripts", "kwin/effects", "plasma/plasmoids"):
            folder = data / relative
            if folder.is_dir():
                new_user_only += [str(p) for p in sorted(folder.iterdir())
                                  if not (root / "usr/share" / relative / p.name).exists()]
    result = {"shadowing_image": copies, "shadowing_units": units, "user_only_packages": new_user_only,
              "runtime_dropins": dropins, "documented_live_copies": records,
              "rule": "Every live copy needs exact bytes and a retirement condition (AGENTS.md)."}
    if root is None:
        # Never compare against the sandbox's own /usr: that would call every live copy new.
        for key in ("shadowing_image", "shadowing_units", "user_only_packages"):
            result[key] = "unavailable: this sandbox cannot read the image's /usr (grant host-os)"
    else:
        result["image_root"] = str(root)
    return result


def kwin_state() -> dict:
    scripts, effects = {}, {}
    for name in SCRIPTS:
        code, out = host([QDBUS, "org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting.isScriptLoaded", name])
        scripts[name] = out.strip() if not code else "unknown"
    for name in EFFECTS:
        code, out = host([QDBUS, "org.kde.KWin", "/Effects", "org.kde.kwin.Effects.isEffectLoaded", name])
        effects[name] = out.strip() if not code else "unknown"
    plugins = {}
    current = None
    for line in read_text(HOME / ".config/kwinrc").splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            current = stripped
        elif current in ("[Plugins]",) or (current or "").startswith("[Script-moos"):
            if "=" in stripped:
                plugins[f"{current}{stripped.split('=', 1)[0]}"] = stripped.split("=", 1)[1]
    return {"scripts_loaded": scripts, "effects_loaded": effects, "user_kwinrc_overrides": plugins}


def store_state() -> dict:
    cache = HOME / ".cache/moos-store"
    result: dict = {"cache": str(cache)}
    head = read_text(cache / "index.json", 4096)
    try:
        index = json.loads((cache / "index.json").read_text(encoding="utf-8"))
        apps = index.get("apps", [])
        installed: dict[str, int] = {}
        for app in apps:
            if app.get("installed"):
                installed[app.get("kind", "?")] = installed.get(app.get("kind", "?"), 0) + 1
        result["index"] = {"generated_at": index.get("generation", {}).get("generated_at"), "apps": len(apps),
                           "installed_by_kind": installed,
                           "kept_files": [{"id": r.get("id"), "bytes": r.get("bytes")} for r in index.get("retained", [])]}
    except (OSError, ValueError):
        result["index"] = "unreadable" if head else "absent"
    for name in ("job.json", "updates.json"):
        try:
            document = json.loads((cache / name).read_text(encoding="utf-8"))
            result[name] = {key: document.get(key) for key in ("action", "state", "message", "count", "checked_at",
                                                                "updated_at", "auto_updates") if key in document}
            result[name]["items"] = [{k: i.get(k) for k in ("id", "state", "message", "version", "installed_version")
                                      if k in i} for i in document.get("items", [])][:20]
        except (OSError, ValueError):
            result[name] = "absent"
    return result


TOOLS = {
    "station_overview": (station_overview, "Host OS, kernel, booted/staged/rollback signed deployments, "
                         "session, display outputs with scale and rotation, and failed units. Read-only."),
    "live_copies": (live_copies, "User-local files and units that shadow the signed image, runtime drop-ins, "
                    "and the documented live-copy records with their retirement notes. Read-only."),
    "kwin_state": (kwin_state, "Which MoOS KWin scripts and effects the running compositor has loaded, "
                   "and the user's kwinrc plugin overrides. Read-only."),
    "store_state": (store_state, "Mo Store's cached index (apps, installed by kind, kept files), last job and "
                    "pending updates. Read-only."),
}


def reply(message_id, result=None, error=None) -> None:
    payload = {"jsonrpc": "2.0", "id": message_id}
    if error is not None:
        payload["error"] = error
    else:
        payload["result"] = result
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(message: dict) -> None:
    method = message.get("method")
    message_id = message.get("id")
    if message_id is None:
        return  # a notification (notifications/initialized, cancelled): nothing to answer
    if method == "initialize":
        # MCP: answer with the requested version only when this server implements it, otherwise
        # with the newest one it does; the client then decides whether to continue.
        requested = (message.get("params") or {}).get("protocolVersion")
        version = requested if requested in SUPPORTED else PROTOCOL
        reply(message_id, {"protocolVersion": version, "capabilities": {"tools": {}},
                           "serverInfo": {"name": "moos-station", "version": "1.0"}})
    elif method == "ping":
        reply(message_id, {})
    elif method == "tools/list":
        reply(message_id, {"tools": [{"name": name, "description": text,
                                      "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}}
                                     for name, (_, text) in TOOLS.items()]})
    elif method == "tools/call":
        name = (message.get("params") or {}).get("name")
        if name not in TOOLS:
            reply(message_id, error={"code": -32602, "message": f"unknown tool {name!r}"})
            return
        try:
            data = TOOLS[name][0]()
            reply(message_id, {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=1)}]})
        except Exception as error:  # noqa: BLE001 - reported to the agent, never fatal
            reply(message_id, {"content": [{"type": "text", "text": f"{name} failed: {error}"}], "isError": True})
    else:
        reply(message_id, error={"code": -32601, "message": f"method not found: {method}"})


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            reply(None, error={"code": -32700, "message": "parse error"})
            continue
        if isinstance(message, dict):
            handle(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
