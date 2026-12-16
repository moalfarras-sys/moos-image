#!/usr/bin/python3
"""moai-do is MoOS's ONLY privileged entry point. This is the test that says so.

Mo AI is a QML app with no process API; every system action it can take goes out as a
`moos://do/<action>` URL, which moos-open hands to `moai-do <action>`, which confirms and
escalates through Polkit. That makes moai-do the whole security surface of Mo AI — and it is
reachable from a web page, because `moos:` is a registered URL scheme. Anything a page can
name, moai-do must either recognise as one of its own actions or refuse outright.

So this asserts the two properties that make that safe, and it asserts them by RUNNING the
script, not by reading it:

  1. Coverage — every action moai-do dispatches has an implementation and is documented in
     its help, and every do/* route moos-open forwards is an action moai-do actually has. A
     route with no action is a Mo AI button that pops "unknown command" and does nothing;
     that shipped once already.
  2. Refusal — anything outside the list is rejected with exit 2 and executes nothing. That
     includes the shapes an attacker would try: shell metacharacters, path traversal in an
     app id, and a flag pretending to be an action.

Nothing here installs, removes, or escalates anything: the only arguments given to moai-do
are ones it must refuse before it reaches a confirmation prompt or pkexec.
"""
import importlib.machinery
import importlib.util
import os
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:          # Windows (Git Bash): the restart gate needs POSIX locks
    fcntl = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal_isolation  # noqa: E402

# Every moai-do run below writes its audit line with `logger`. `journalctl -t moai-do` is
# "everything the assistant has done" (moai-do's own words): a gate run must never add a
# refused "rm -rf /" or an approved update to it. They go to this process's recording logger.
journal_isolation.install()
LOGGER_STUB = journal_isolation.stub_dir()

ROOT = Path(__file__).resolve().parent.parent
MOAI_DO = ROOT / "system_files/usr/bin/moai-do"
MOOS_OPEN = ROOT / "system_files/usr/bin/moos-open"

errors = []


def bash_executable() -> str:
    """Use real Git Bash on Windows instead of the WSL app-execution alias."""
    override = os.environ.get("MOOS_TEST_BASH")
    if override:
        return override
    if os.name == "nt":
        candidate = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Git/bin/bash.exe"
        if candidate.is_file():
            return str(candidate)
    return shutil.which("bash") or "bash"


BASH = bash_executable()


def check(condition, message):
    if not condition:
        errors.append(message)


do_text = MOAI_DO.read_text(encoding="utf-8")
open_text = MOOS_OPEN.read_text(encoding="utf-8")

# ── 1. Coverage ──────────────────────────────────────────────────────────────
# The dispatch arms, i.e. the actions moai-do answers to. Grab the case block, then the
# labels in it — skipping the help/default arms, which are not actions.
dispatch = re.search(r'case "\$cmd" in(.*?)\n    esac', do_text, re.S)
check(dispatch is not None, "moai-do must dispatch on $cmd in a case block")
actions = []
if dispatch:
    for label in re.findall(r'^\s{8}([a-z][a-z|-]*)\)', dispatch.group(1), re.M):
        actions.extend(a for a in label.split("|") if a not in ("help", "-h", "--help"))
check(len(actions) >= 10, f"moai-do should dispatch the full action set, found {actions}")

for action in actions:
    func = "do_" + action.replace("-", "_")
    # hw-report is implemented inline (it execs the Mo AI device panel), so accept either.
    check(f"{func}()" in do_text or f"{action})" in do_text,
          f"moai-do dispatches '{action}' but has no implementation")

usage = re.search(r"usage\(\) \{(.*?)\n\}", do_text, re.S)
check(usage is not None, "moai-do must have a usage() block")
if usage:
    for action in actions:
        check(action in usage.group(1),
              f"moai-do's help must document '{action}' — an action nobody can discover is "
              f"an action nobody uses")

# The do/* routes moos-open FORWARDS to moai-do must be actions moai-do has — every arm that
# reaches moai-do, whether in a terminal (`term moai-do "$tgt"`) or confirmed in the
# background (`moai_do_detached <action>`). Arms that open a page instead (do/hw-report,
# do/setup-brain) are not moai-do's problem.
def case_arms(text: str):
    """(labels, body) for every case arm of moos-open's dispatch."""
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    for match in re.finditer(r"^\s{4}([a-z0-9/*|.-]+)\)(.*?);;", code, re.M | re.S):
        yield [label for label in match.group(1).split("|") if label != "*"], match.group(2)


forwarded_routes = []
for labels, body in case_arms(open_text):
    calls = re.findall(r"(?:moai-do|moai_do_detached)\s+(\"\$tgt\"|[a-z][a-z-]*)", body)
    for call in calls:
        if call == '"$tgt"':
            # The action IS the route's name: only do/<action> labels may forward like this.
            for route in labels:
                check(route.startswith("do/") and "*" not in route,
                      f"moos-open passes URL text of {route} to moai-do as the action")
                forwarded_routes.append(route.removeprefix("do/"))
        else:
            forwarded_routes.append(call)
            for route in labels:
                if route.startswith("do/"):
                    check(route == f"do/{call}",
                          f"{route} runs moai-do {call}, not the action its name promises")
check(len(forwarded_routes) >= 15, f"moos-open forwards too few routes to moai-do: {forwarded_routes}")
for action in forwarded_routes:
    check(action in actions,
          f"moos-open forwards {action} to moai-do, which has no '{action}' action — that "
          f"button pops 'unknown command' and does nothing")

# Every other program that CALLS moai-do must name a real action too. moos-privacy-stop called
# `moai-do remote-stop` for weeks; it did not exist, so the call was refused and swallowed by
# `|| true`, and the stop it promised never happened. Commands only, not comments.
for script in sorted([*(ROOT / "system_files/usr/bin").iterdir(),
                      *(ROOT / "system_files/usr/libexec").iterdir()]):
    if script.name == "moai-do" or not script.is_file():
        continue
    try:
        text = script.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    if text.startswith("#!") and "python" in text.split("\n", 1)[0]:
        # An argv list: ["moai-do", "update"] / ["moai-do", "--confirmed", "update"].
        called = re.findall(r"[\"']moai-do[\"']\s*,\s*(?:[\"']--confirmed[\"']\s*,\s*)?"
                            r"[\"']([a-z][a-z-]+)[\"']", code)
    else:
        # A shell command in command position (start of a line or after ; & | ( && || then do).
        called = re.findall(r"(?:^|[;&|(]|\bthen|\bdo|\belse)\s*(?:command\s+|exec\s+)?"
                            r"moai-do\s+(?:--confirmed\s+)?([a-z][a-z-]+)", code, re.M)
    for action in called:
        check(action in actions,
              f"{script.name} runs `moai-do {action}`, which moai-do does not implement")

# And every `moai-do <action>` the UI NAMES must be real — including the ones inside Mo AI's
# system prompt, which is the assistant telling the user what to type. This is not academic:
# the prompt taught the model to answer "how do I run games?" with `moai-do setup-gaming`, an
# action that did not exist, so the assistant confidently handed out a dead command.
#
# Scan the CODE, not the comments explaining it. This regex reads any "moai-do <word>" in the
# file, and a QML comment is prose: the sentence "each is implemented in moai-do and routed in
# moos-open" makes it demand an action called `and`. That is a gate failing on a file that is
# perfectly correct — the mirror image of the trap in verify_user_experience.py's code(), where
# a comment SATISFIES a gate the code no longer passes. Both come from reading English as code.
#
# The old defence was a denylist — `if named in ("action", "actions")` — which is a losing game:
# it only ever names the prose words someone already tripped over, and the next comment finds
# the next hole. Stripping // comments removes the whole class instead. The denylist stays for
# the words that can still legitimately appear in user-visible STRINGS (which are code, and are
# not stripped): "moai-do <action>" is real placeholder text the prompt shows the user.
def qml_code(text: str) -> str:
    """Drop // line comments so English prose cannot be read as a command."""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("//"))


for qml in sorted((ROOT / "system_files/usr/share/moos/apps").glob("*/main.qml")):
    source = qml_code(qml.read_text(encoding="utf-8"))
    for named in sorted(set(re.findall(r"moai-do ([a-z][a-z-]+)", source))):
        if named in ("action", "actions"):   # placeholder text in the prompt, not a command
            continue
        check(named in actions,
              f"{qml.parent.name}/main.qml tells the user to run `moai-do {named}`, but that "
              f"is not one of moai-do's actions")

    # The scan above only sees `moai-do <word>` with a real SPACE. But the whitelist that
    # actually decides which run-button appears is a different form — an authoritative regex
    # ALTERNATION whose members are what extractRuns matches:
    #     const re = /moai-do\s+(update|fix-audio|...|setup-brain)\b/g
    # After "moai-do" comes a backslash, not a space, so the space-form scan never matches this
    # line and a member that appears ONLY inside the alternation (fix-audio was exactly that) is
    # validated by nobody. Parse the alternation and assert every member is a real action, so a
    # renamed or typo'd action left stale in the whitelist fails the build instead of shipping a
    # run-button that pops 'unknown command'.
    for alt in re.findall(r"moai-do\\s\+\(([a-z0-9|_-]+)\)", source):
        for member in alt.split("|"):
            check(member in actions,
                  f"{qml.parent.name}/main.qml's run-button whitelist offers `moai-do {member}`, "
                  f"but that is not one of moai-do's actions — the button would pop 'unknown "
                  f"command'")

# ── 2. Refusal — run it ──────────────────────────────────────────────────────
def run(*args):
    """moai-do with no stdin: a prompt would read EOF and cancel, never hang."""
    return subprocess.run([BASH, str(MOAI_DO), *args],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=30,
                          stdin=subprocess.DEVNULL)


for bad in ("rm -rf /",
            "update; rm -rf /",
            "$(reboot)",
            "../../bin/sh",
            "--exec",
            "setup_windows",        # underscore, not the real hyphenated action
            "INSTALL"):             # the list is case-sensitive on purpose
    result = run(bad)
    check(result.returncode == 2,
          f"moai-do must refuse {bad!r} with exit 2, got {result.returncode}")
    check("unknown command" in result.stdout + result.stderr,
          f"moai-do must say why it refused {bad!r}")

# An app id is the one free-form value that reaches moai-do (any web page can put one in a
# moos:// URL), so it is validated twice — here, and again in moos-open. These must all be
# refused BEFORE flatpak, a prompt, or pkexec is ever reached.
for bad_id in ("../../etc/passwd",
               "org.foo; rm -rf ~",
               "org.foo && reboot",
               "$(id)",
               "org foo"):
    result = run("install", bad_id)
    check(result.returncode == 2,
          f"moai-do install must refuse the id {bad_id!r} with exit 2, got {result.returncode}")
    check("invalid app id" in result.stdout + result.stderr,
          f"moai-do install must reject {bad_id!r} as an invalid id")
    check("flatpak install" not in result.stdout,
          f"moai-do must not reach flatpak with the id {bad_id!r}")

# And with no id at all it must ask for one rather than doing anything.
result = run("install")
check(result.returncode == 2, "moai-do install with no id must exit 2")

# Local packages have a stronger contract than a Flatpak id: only an existing,
# owned, non-symlink RPM in a common user folder may even reach signature
# inspection or Polkit. Public moos: URLs cannot turn an arbitrary path into a
# privileged package transaction.
for bad_rpm in ("",
                "../../etc/passwd",
                "/etc/passwd",
                "/tmp/not-a-package.rpm",
                "/var/home/moos/Downloads/pkg.rpm;reboot"):
    result = run("install-rpm", bad_rpm)
    check(result.returncode == 2,
          f"moai-do install-rpm must refuse {bad_rpm!r}, got {result.returncode}")
    check("Choose a regular RPM" in result.stdout + result.stderr,
          f"moai-do install-rpm must explain its safe path policy for {bad_rpm!r}")
    check("rpm-ostree install" not in result.stdout + result.stderr,
          f"moai-do install-rpm must not reach a transaction for {bad_rpm!r}")

# The owner's own folder names. An Arabic session's desktop is «سطح المكتب» (XDG_DESKTOP_DIR in
# ~/.config/user-dirs.dirs), so a package saved there was refused while the tool promised
# "Desktop". The XDG download/desktop/documents folders count as well as the English names —
# read only in xdg-user-dirs' own "$HOME/<one folder>" shape, from the user's own regular file.
# getent answers with a fixture home; rpmkeys is a recorder that fails, so a path that passes
# goes no further than the signature check and nothing is ever installed.
with tempfile.TemporaryDirectory() as tmp:
    fake = Path(tmp)
    home = fake / "home"
    bindir = fake / "bin"
    bindir.mkdir()
    checked = fake / "rpmkeys.log"
    (bindir / "getent").write_text(
        '#!/bin/sh\necho "owner:x:$(id -u):$(id -g)::$MOOS_TEST_HOME:/bin/bash"\n', encoding="utf-8")
    (bindir / "rpmkeys").write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$MOOS_TEST_RPMKEYS_LOG"\n'
        'echo "package.rpm: NOKEY"\nexit 1\n', encoding="utf-8")
    (bindir / "rpm").write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    for name in ("getent", "rpmkeys", "rpm"):
        (bindir / name).chmod(0o755)
    folders = ("Downloads", "سطح المكتب", "المستندات", "Pictures", ".ssh", "Desktop")
    for folder in folders:
        (home / folder).mkdir(parents=True)
        (home / folder / "app.rpm").write_bytes(b"not really a package")
    (home / "app.rpm").write_bytes(b"not really a package")
    (home / ".config").mkdir()
    dirs = home / ".config" / "user-dirs.dirs"
    rpm_env = os.environ.copy()
    rpm_env.update(PATH=f"{bindir}{os.pathsep}{rpm_env.get('PATH', '')}",
                   MOOS_TEST_HOME=str(home), MOOS_TEST_RPMKEYS_LOG=str(checked))

    def install_rpm(folder):
        checked.unlink(missing_ok=True)
        target = home / folder / "app.rpm" if folder else home / "app.rpm"
        done = subprocess.run([BASH, str(MOAI_DO), "install-rpm", str(target)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=30, env=rpm_env, stdin=subprocess.DEVNULL)
        reached = checked.exists() and str(target) in checked.read_text(encoding="utf-8")
        return done, reached

    def accepts(folder, why):
        done, reached = install_rpm(folder)
        check(reached and "Publisher signature verification failed" in done.stderr
              and done.returncode == 2,
              f"install-rpm must accept a package in {folder!r} ({why}) and go on to its "
              f"signature: exit {done.returncode}, {done.stderr!r}")

    def refuses(folder, why):
        done, reached = install_rpm(folder)
        check(not reached and done.returncode == 2 and "Choose a regular RPM" in done.stderr,
              f"install-rpm must refuse a package in {folder!r} ({why}) before its signature: "
              f"exit {done.returncode}, {done.stderr!r}")

    accepts("Downloads", "the English name, with no user-dirs file at all")
    accepts("Desktop", "the English name")
    refuses("سطح المكتب", "no user-dirs file names it")
    dirs.write_text('# written by xdg-user-dirs-update\n'
                    'XDG_DESKTOP_DIR="$HOME/سطح المكتب"\n'
                    'XDG_DOWNLOAD_DIR="$HOME/Downloads"\n'
                    'XDG_DOCUMENTS_DIR="$HOME/المستندات"\n'
                    'XDG_PICTURES_DIR="$HOME/Pictures"\n', encoding="utf-8")
    accepts("سطح المكتب", "the session's own desktop")
    accepts("المستندات", "the session's own documents")
    refuses("Pictures", "an XDG folder, but not one a package comes from")
    refuses("", "the home itself")
    # A value outside the one shape xdg-user-dirs writes names nothing.
    for value in ('"$HOME/.ssh"', '"$HOME"', '"/etc"', '"$HOME/../x"', '$HOME/.ssh',
                  '"$HOME/Pictures/.."'):
        dirs.write_text(f"XDG_DESKTOP_DIR={value}\nXDG_DOCUMENTS_DIR={value}\n", encoding="utf-8")
        refuses(".ssh", f"user-dirs says {value}")
        refuses("", f"user-dirs says {value}")
    # The file must be the user's own regular file: a link to one naming a folder is ignored.
    real = fake / "elsewhere.dirs"
    real.write_text('XDG_DESKTOP_DIR="$HOME/سطح المكتب"\n', encoding="utf-8")
    dirs.unlink()
    dirs.symlink_to(real)
    refuses("سطح المكتب", "user-dirs.dirs is a symlink")

# The assistant is a UX client, not a second update implementation. Its unprivileged
# resolver can be doubled, but the path handed to Polkit is fixed to the root-owned
# backend and carries only the digest the user confirmed.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    log = bindir / "pkexec.log"
    digest = "sha256:" + "d" * 64
    current = "sha256:" + "b" * 64
    doubles = {
        "moos-image-update": (
            "#!/bin/sh\n"
            f"printf '%s\\n' 'available|moos-nvidia|{current}|{digest}'\n"
        ),
        "pkexec": '#!/bin/sh\nprintf "%s\\n" "$@" > "$MOOS_TEST_PKEXEC_LOG"\n',
    }
    for name, body in doubles.items():
        path = bindir / name
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
    env = os.environ.copy()
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    env["MOOS_TEST_PKEXEC_LOG"] = str(log)
    env["MOOS_IMAGE_UPDATE_BACKEND"] = str(bindir / "moos-image-update")
    result = subprocess.run(
        [BASH, str(MOAI_DO), "update"],
        input="y\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        env=env,
    )
    check(result.returncode == 0, f"exact-digest update simulation failed: {result.stderr}")
    expected = (
        "/usr/libexec/moos-image-update\nstage\n--expected-digest\n"
        f"{digest}\n"
    )
    actual = log.read_text(encoding="utf-8") if log.exists() else ""
    check(actual == expected,
          "update must escalate only the fixed backend plus the confirmed exact digest; "
          f"got {actual!r}")

    # A stale production tag is reported by the resolver as a blocked downgrade.
    # The UI must not prompt and must never cross the privilege boundary.
    (bindir / "moos-image-update").write_text(
        "#!/bin/sh\nprintf '%s\\n' 'blocked-downgrade|moos-nvidia|old|older'\n",
        encoding="utf-8",
    )
    log.unlink(missing_ok=True)
    result = subprocess.run(
        [BASH, str(MOAI_DO), "update"],
        input="y\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        env=env,
    )
    check(result.returncode == 0 and "refused an older" in result.stdout,
          "a blocked downgrade must be a clear, clean no-op")
    check(not log.exists(), "a blocked downgrade must never invoke pkexec")

    # A staged image is not a terminal state when production has a newer
    # correction. The assistant must confirm and hand the replacement digest
    # to the same fixed privileged authority.
    (bindir / "moos-image-update").write_text(
        "#!/bin/sh\nprintf '%s\\n' "
        f"'replace-staged|moos-nvidia|{current}|{digest}'\n",
        encoding="utf-8",
    )
    log.unlink(missing_ok=True)
    result = subprocess.run(
        [BASH, str(MOAI_DO), "update"],
        input="y\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        env=env,
    )
    check(result.returncode == 0 and "replace the staged update" in result.stdout,
          "a newer correction must be offered as a staged-update replacement")
    actual = log.read_text(encoding="utf-8") if log.exists() else ""
    check(actual == expected,
          "a staged replacement must use the same exact-digest privileged boundary")

# ── 3. App lifecycle has ONE authority: Mo Store's backend ───────────────────
# uninstall carries the same free-form id as install, so it gets the same refusals.
for bad_id in ("../../etc/passwd", "org.foo; rm -rf ~", "org.foo && reboot", "$(id)", "org foo"):
    result = run("uninstall", bad_id)
    check(result.returncode == 2,
          f"moai-do uninstall must refuse the id {bad_id!r} with exit 2, got {result.returncode}")
    check("invalid app id" in result.stdout + result.stderr,
          f"moai-do uninstall must reject {bad_id!r} as an invalid id")
result = run("uninstall")
check(result.returncode == 2, "moai-do uninstall with no id must exit 2")

# Install, remove and update must reach moos-storectl with exactly the confirmed
# arguments, and a declined prompt must never reach it at all. Flatpak itself is
# doubled to fail, which proves moai-do no longer performs transactions directly.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    store_log = bindir / "storectl.log"
    success = ('#!/bin/sh\nprintf "%s\\n" "$@" >> "$MOOS_TEST_STORE_LOG"\n'
               "printf '%s\\n' '{\"schema\":1,\"state\":\"success\",\"message\":\"Done\"}'\n")
    for name, body in {"moos-storectl": success,
                       "flatpak": "#!/bin/sh\nexit 1\n",
                       "gtk-launch": "#!/bin/sh\nexit 0\n",
                       "moos-gpu-headroom": "#!/bin/sh\nexit 0\n"}.items():
        (bindir / name).write_text(body, encoding="utf-8")
        (bindir / name).chmod(0o755)
    store_env = os.environ.copy()
    store_env["PATH"] = f"{bindir}{os.pathsep}{store_env.get('PATH', '')}"
    store_env["MOOS_TEST_STORE_LOG"] = str(store_log)

    def store_run(args, answer):
        store_log.unlink(missing_ok=True)
        completed = subprocess.run([BASH, str(MOAI_DO), *args], input=answer,
                                   capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=60, env=store_env)
        logged = store_log.read_text(encoding="utf-8") if store_log.exists() else ""
        return completed, logged

    # `flatpak info` fails here, so the installed app is opened through Mo Store's own run verb.
    for args, expected in ((["uninstall", "org.example.App"], "remove\norg.example.App\n"),
                           (["update-apps"], "update\n"),
                           (["install", "org.example.App"],
                            "install\norg.example.App\nrun\norg.example.App\n")):
        label = " ".join(args)
        completed, logged = store_run(args, "y\n")
        check(logged == expected,
              f"moai-do {label} must delegate exactly to moos-storectl; got {logged!r}")
        check(completed.returncode == 0,
              f"a successful Store job must make moai-do {label} succeed: {completed.stdout}")
        completed, logged = store_run(args, "n\n")
        check(logged == "", f"a declined moai-do {label} must never reach moos-storectl")
        check(completed.returncode == 0, f"declining moai-do {label} must be a clean no-op")

    (bindir / "moos-storectl").write_text(
        "#!/bin/sh\nprintf '%s\\n' '{\"schema\":1,\"state\":\"failed\",\"message\":"
        "\"This app is installed system-wide; Mo Store only removes user installations\"}'\n"
        "exit 1\n", encoding="utf-8")
    completed, _ = store_run(["uninstall", "org.example.App"], "y\n")
    check(completed.returncode != 0 and "system-wide" in completed.stdout,
          "a failed Store job must fail the action and show the backend's own reason")

    # Update all puts its count in the job message and the actionable reasons on the items.
    items = [
        {"id": "chatgpt", "state": "failed", "message_key": "vendor_app_in_use",
         "message": "The app or its previous version is in use"},
        {"id": "org.example.Reader", "state": "failed", "message": "Download failed"},
        {"id": "org.example.Updated", "state": "done", "message": "Updated"},
    ]
    (bindir / "moos-storectl").write_text(
        '#!/bin/sh\nprintf "%s\\n" "$MOOS_TEST_JOB"\nexit 1\n', encoding="utf-8")
    for state, rows in (("failed", items[:1]), ("partial", items)):
        store_env["MOOS_TEST_JOB"] = json.dumps(
            {"state": state, "message": "Update incomplete", "items": rows})
        completed, _ = store_run(["update-apps"], "y\n")
        check(completed.returncode == 1 and "Update incomplete" in completed.stdout,
              "the action must retain the failed or partial Store result")
        check("chatgpt" in completed.stdout and "قيد الاستخدام" in completed.stdout
              and "in use" in completed.stdout,
              "the owner must see which app is in use and why the update cannot finish")
        if state == "partial":
            check("org.example.Reader" in completed.stdout and "Download failed" in completed.stdout
                  and "org.example.Updated" not in completed.stdout,
                  "only failed items should add their own reason to the update result")

# ── 3b. After an install the app OPENS, whatever kind Mo Store installed ─────
# launch_app used to try `flatpak run <id>` and then `gtk-launch <id>`. A web app's launcher is
# org.moos.webapp.<id>, a Windows program's org.moos.windows.<id>, a publisher's app's
# org.moos.vendor.<id>, and App Drop and Android apps have their own: no desktop file is named
# after a Mo Store id, so every one of those installs ended "could not be opened". A Flatpak still
# runs as itself; everything else goes through `moos-storectl run <id>`, which opens each kind
# the way its launcher does. An app with no window (a command-line tool, a publisher page) is
# ready, not a failure.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    store_log = bindir / "storectl.log"
    launches = bindir / "launches.log"
    doubles = {
        "moos-storectl": ('#!/bin/sh\nprintf "%s\\n" "$@" >> "$MOOS_TEST_STORE_LOG"\n'
                          'if [ "$1" = run ]; then\n'
                          '    printf "%s\\n" "$MOOS_TEST_RUN_DOC"\n'
                          '    exit "${MOOS_TEST_RUN_CODE:-0}"\n'
                          'fi\n'
                          "printf '%s\\n' '{\"schema\":1,\"state\":\"success\",\"message\":\"Done\"}'\n"),
        "flatpak": ('#!/bin/sh\nif [ "$1" = info ]; then exit "${MOOS_TEST_FLATPAK_INFO:-1}"; fi\n'
                    'printf "flatpak %s\\n" "$*" >> "$MOOS_TEST_LAUNCH_LOG"\nexit 0\n'),
        "gtk-launch": '#!/bin/sh\nprintf "gtk-launch %s\\n" "$*" >> "$MOOS_TEST_LAUNCH_LOG"\nexit 0\n',
        "moai-open": '#!/bin/sh\n[ "$1" = --app ] || exit 9\nshift\nexec "$@"\n',
        "moos-gpu-headroom": "#!/bin/sh\nexit 0\n",
        # The catalogue offers its Windows programs on x86 PCs only, and moai-do now reads it
        # before asking: pin the processor so the same apps are installed on an ARM host too.
        "uname": '#!/bin/sh\n[ "$1" = -m ] && { echo x86_64; exit 0; }\nexec /usr/bin/uname "$@"\n',
    }
    for name, body in doubles.items():
        (bindir / name).write_text(body, encoding="utf-8")
        (bindir / name).chmod(0o755)
    opened = '{"schema":1,"state":"success","message":"App opened","message_key":"app_opened"}'
    windowless = ('{"schema":1,"state":"failed","message":"Mo Store cannot open claude-code",'
                  '"message_key":"unsupported_kind"}')
    missing = '{"schema":1,"state":"failed","message":"App is not installed","message_key":"not_installed"}'

    def install_and_open(app_id, *, flatpak, run_doc, run_code):
        for path in (store_log, launches):
            path.unlink(missing_ok=True)
        env = os.environ.copy()
        (bindir / "home").mkdir(exist_ok=True)       # never the person's own home
        env.update(HOME=str(bindir / "home"), XDG_CONFIG_HOME=str(bindir / "home/.config"),
                   XDG_DATA_HOME=str(bindir / "home/.local/share"),
                   XDG_STATE_HOME=str(bindir / "home/.local/state"),
                   PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}", MOOS_TEST_STORE_LOG=str(store_log),
                   MOOS_TEST_LAUNCH_LOG=str(launches), MOOS_TEST_FLATPAK_INFO="0" if flatpak else "1",
                   MOOS_TEST_RUN_DOC=run_doc, MOOS_TEST_RUN_CODE=str(run_code))
        completed = subprocess.run([BASH, str(MOAI_DO), "install", app_id], input="y\n",
                                   capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=60, env=env)
        time.sleep(0.3)                      # a detached launcher writes its line after we return
        stored = store_log.read_text(encoding="utf-8") if store_log.exists() else ""
        started = launches.read_text(encoding="utf-8") if launches.exists() else ""
        return completed, stored, started

    completed, stored, started = install_and_open("org.example.App", flatpak=True, run_doc=opened,
                                                  run_code=0)
    check(completed.returncode == 0 and stored == "install\norg.example.App\n"
          and started == "flatpak run org.example.App\n",
          f"an installed Flatpak must open as itself: {stored!r} {started!r} {completed.stderr}")
    # A publisher's own package, an App Drop app and a Windows program ("putty"; this list once
    # said "putty-win", an id no catalogue holds, which only a recorder in the backend's place
    # would ever have installed).
    for app_id in ("chatgpt", "photocraft", "putty"):
        completed, stored, started = install_and_open(app_id, flatpak=False, run_doc=opened, run_code=0)
        check(completed.returncode == 0 and stored == f"install\n{app_id}\nrun\n{app_id}\n",
              f"a Mo Store app that is not a Flatpak ({app_id}) must open through `moos-storectl run`: "
              f"{stored!r} {completed.stdout} {completed.stderr}")
        check("gtk-launch" not in started and "flatpak" not in started,
              f"{app_id} must not be guessed at by desktop file or Flatpak id: {started!r}")
    completed, stored, started = install_and_open("claude-code", flatpak=False, run_doc=windowless,
                                                  run_code=2)
    check(completed.returncode == 0 and "no window to open" in completed.stdout,
          "an app with no window is installed and ready, never 'could not be opened': "
          f"{completed.returncode} {completed.stdout} {completed.stderr}")
    completed, stored, started = install_and_open("chatgpt", flatpak=False, run_doc=missing, run_code=1)
    check(completed.returncode == 1 and "could not be opened" in completed.stderr,
          "an app that would not open must say so and fail the action: "
          f"{completed.returncode} {completed.stdout} {completed.stderr}")
    check("gtk-launch" not in started, f"no desktop-file guess after a refused open: {started!r}")

# ── 3c. The y/N names where the app really comes from ────────────────────────
# do_install printed "From : Mo Store (Flathub) — for this user" before its y/N for EVERY id, and
# that y/N is the whole consent `moos://apps/install/<id>` asks for: ChatGPT (the publisher's own
# download), PhotoCraft (an AppImage from GitHub), the Windows programs and the web apps were all
# announced as a sandboxed Flathub app, and none said it could see the person's files
# (docs/MO_STORE.md, "Honest labels"). The line is now decided by the signed catalogue the backend
# installs from, with the backend's own rules; an id the backend would refuse is refused before the
# question. Every install here is declined or refused and the backend is a recorder: nothing is
# installed, and nothing may reach the backend at all.
ORIGIN_SAYS = {
    "flathub": ("Flathub عبر متجر MoOS — معزول، لهذا المستخدم",
                "Flathub through Mo Store — sandboxed, for this user"),
    "publisher": ("تنزيل الناشر نفسه عبر متجر MoOS، لهذا المستخدم",
                  "the publisher's own download through Mo Store, for this user"),
    "windows": ("برنامج ويندوز من ناشره عبر متجر MoOS، لهذا المستخدم",
                "a Windows program from its publisher through Mo Store, for this user"),
    "webapp": ("تطبيق ويب في نافذة خاصة به — لا يُنزَّل أي برنامج",
               "a web app in its own window — no program is downloaded"),
    "android": ("تطبيق أندرويد عبر متجر MoOS — معزول، وأذوناته في إعدادات أندرويد",
                "an Android app through Mo Store — sandboxed; its permissions are in "
                "Android's own settings"),
    "web": ("صفحة الناشر الرسمية تُفتح فقط — لا يُثبَّت شيء",
            "only the publisher's official page opens — nothing is installed"),
}
NOT_SANDBOXED = ("غير معزول: يستطيع رؤية ملفاتك وتغييرها",
                 "not sandboxed: it can see and change your files")
# "Verified" means Flathub's verified flag, nothing else (docs/MO_STORE.md, "Honest labels"), and
# the y/N reads no such flag: nothing it says before the question calls an app verified or
# trusted, in either language. Its Android line once called every F-Droid download «موثّق» /
# "verified", while the app's own Store page, which does read the flag, showed no such badge.
CALLED_VERIFIED = re.compile(r"(?i)\bverified\b|موثق|موثوق")
ARABIC_MARKS = re.compile("[ً-ْٰ]")     # «موثّق» is «موثق» with a shadda
# What each catalogue `install.kind` is to the person, and what moos-storectl's own permission
# document calls the same app (`_permission_subject`): the two must never disagree.
KIND_SAYS = {"npm": "publisher", "appdrop": "publisher", "vendor-rpm": "publisher",
             "windows-portable": "windows", "webapp": "webapp", "android": "android", "web": "web"}
BACKEND_CALLS = {"flathub": "flatpak", "publisher": "unsandboxed", "windows": "unsandboxed",
                 "webapp": "webapp", "android": "android"}
SOURCE_CATALOG = ROOT / "system_files/usr/share/moos/store/catalog.json"


def install_answered(script, app_id, answer, machine):
    """moai-do install <app_id> answered with `answer`, on a pinned processor, in a private home."""
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        bindir = base / "bin"
        bindir.mkdir()
        log = base / "storectl.log"
        doubles = {
            "moos-storectl": (f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{log}"\n'
                              "printf '%s\\n' '{\"schema\":1,\"state\":\"success\"}'\n"),
            "flatpak": "#!/bin/sh\nexit 1\n",
            "moos-gpu-headroom": "#!/bin/sh\nexit 0\n",
            "uname": f'#!/bin/sh\n[ "$1" = -m ] && {{ echo {machine}; exit 0; }}\n'
                     'exec /usr/bin/uname "$@"\n',
        }
        for name, body in doubles.items():
            (bindir / name).write_text(body, encoding="utf-8")
            (bindir / name).chmod(0o755)
        env = os.environ.copy()
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
        env.update(HOME=str(base / "home"), XDG_CONFIG_HOME=str(base / "home/.config"),
                   XDG_DATA_HOME=str(base / "home/.local/share"),
                   XDG_STATE_HOME=str(base / "home/.local/state"),
                   XDG_CACHE_HOME=str(base / "home/.cache"),
                   PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}")
        done = subprocess.run([BASH, str(script), "install", app_id], input=answer,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=60, env=env)
        reached = log.read_text(encoding="utf-8") if log.exists() else ""
    return done, reached


def check_origin(script, app_id, machine, said):
    """Declined: the From line is `said`'s, in both languages; nothing reaches the backend."""
    done, reached = install_answered(script, app_id, "n\n", machine)
    where = f"moai-do install {app_id} on {machine}"
    lines = done.stdout.splitlines()
    source = [line for line in lines if line.startswith("المصدر | From : ")]
    check(done.returncode == 0 and "Continue?" in done.stdout and reached == "",
          f"{where} must ask, take No for an answer and reach nothing: {done.returncode} "
          f"{reached!r} {done.stdout} {done.stderr}")
    check(len(source) == 1 and source[0] == "المصدر | From : " + " | ".join(ORIGIN_SAYS[said]),
          f"{where} must name its real origin ({said}): {source}")
    warned = any(" | ".join(NOT_SANDBOXED) in line for line in lines)
    check(warned == (said in ("publisher", "windows")),
          f"{where}: an app that is not sandboxed says it can see the person's files, and only "
          f"such an app does ({said}): {lines}")
    check(said == "flathub" or "Flathub" not in done.stdout,
          f"{where} is not a Flathub app and must not be announced as one: {done.stdout}")
    asked = done.stdout.split("Continue?")[0]
    check(not CALLED_VERIFIED.search(ARABIC_MARKS.sub("", asked)),
          f"{where} reads no verified flag, so it must not call the app verified: {asked}")


def check_refused(script, app_id, machine, why):
    done, reached = install_answered(script, app_id, "y\n", machine)
    check(done.returncode == 2 and "Continue?" not in done.stdout and reached == ""
          and "Mo Store does not offer this app on this computer" in done.stdout
          and "لا يعرض متجر MoOS هذا التطبيق على هذا الجهاز" in done.stdout,
          f"moai-do install {app_id} on {machine} ({why}) must be refused before the question, "
          f"as the backend would refuse it: {done.returncode} {reached!r} {done.stdout}")


# The shipped catalogue: one app of every kind each processor is offered, and the apps named in
# the review. A kind this list cannot describe fails here before it reaches anybody's screen.
shipped = json.loads(SOURCE_CATALOG.read_text(encoding="utf-8"))["apps"]
examples = {}
for machine in ("x86_64", "aarch64"):
    for app in shipped:
        if app.get("arch") and machine not in app["arch"]:
            continue
        kind = "flathub" if app.get("source") == "flathub" else (app.get("install") or {}).get("kind")
        said = "flathub" if kind == "flathub" else KIND_SAYS.get(kind)
        check(said is not None, f"moai-do install cannot say where a {kind!r} app comes from")
        if said is not None:
            examples.setdefault((machine, said), app["id"])
check({said for machine, said in examples} >= set(BACKEND_CALLS),
      f"the catalogue no longer offers every kind this test reads: {sorted(examples)}")
for (machine, said), app_id in sorted(examples.items()):
    check_origin(MOAI_DO, app_id, machine, said)
for app_id, said in (("chatgpt", "publisher"), ("photocraft", "publisher"), ("claude", "webapp"),
                     ("claude-code", "publisher"), ("notepad-plus-plus", "windows"),
                     ("org.schabi.newpipe", "android"), ("org.mozilla.firefox", "flathub")):
    check_origin(MOAI_DO, app_id, "x86_64", said)
# Built for x86 PCs only, so on ARM the backend has no such app: refused, never a Windows label.
check_refused(MOAI_DO, "notepad-plus-plus", "aarch64", "an x86-only Windows program")

# The backend calls each of those apps what the y/N called it. Read-only: the permission subject
# reads the catalogue and the person's (here private) records, and runs nothing.
backend_loader = importlib.machinery.SourceFileLoader(
    "moos_storectl_for_moai_do", str(ROOT / "system_files/usr/bin/moos-storectl"))
backend = importlib.util.module_from_spec(
    importlib.util.spec_from_loader(backend_loader.name, backend_loader))
sys.modules[backend_loader.name] = backend          # its dataclasses look their module up
backend_loader.exec_module(backend)
saved_environment = dict(os.environ)
try:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(HOME=tmp, XDG_DATA_HOME=f"{tmp}/.local/share",
                          XDG_STATE_HOME=f"{tmp}/.local/state", XDG_CACHE_HOME=f"{tmp}/.cache")
        controller = backend.Controller(backend.JobStore(Path(tmp) / ".cache/moos-store"),
                                        catalog_path=SOURCE_CATALOG)
        for (machine, said), app_id in sorted(examples.items()):
            if said not in BACKEND_CALLS:
                continue
            backend.running_arch = lambda machine=machine: machine
            subject = controller._permission_subject(app_id)[0]
            check(subject == BACKEND_CALLS[said],
                  f"on {machine} the y/N calls {app_id} '{said}', but Mo Store's own permission "
                  f"page calls it {subject!r}")
finally:
    os.environ.clear()
    os.environ.update(saved_environment)

# Every rule of the backend's, on a catalogue written for the purpose: the program is copied
# beside it (moai-do reads the catalogue shipped next to itself, /usr/share/moos/store/ in the image).
with tempfile.TemporaryDirectory() as tmp:
    tree = Path(tmp)
    (tree / "usr/bin").mkdir(parents=True)
    shutil.copy2(MOAI_DO, tree / "usr/bin/moai-do")
    fixture = tree / "usr/share/moos/store/catalog.json"
    fixture.parent.mkdir(parents=True)
    copy = tree / "usr/bin/moai-do"
    fixture.write_text(json.dumps({"apps": [
        {"id": "org.example.Listed", "source": "flathub"},
        {"id": "org.example.Elsewhere", "source": "flathub", "arch": ["aarch64"]},
        {"id": "tool-one", "source": "moos", "install": {"kind": "npm"}},
        {"id": "drop-one", "source": "moos", "install": {"kind": "appdrop"}},
        {"id": "vendor-one", "source": "moos", "install": {"kind": "vendor-rpm"}},
        {"id": "prog-here", "source": "moos", "arch": ["x86_64"],
         "install": {"kind": "windows-portable"}},
        {"id": "prog-there", "source": "moos", "arch": ["aarch64"],
         "install": {"kind": "windows-portable"}},
        {"id": "site-one", "source": "moos", "install": {"kind": "webapp"}},
        {"id": "page-one", "source": "moos", "install": {"kind": "web"}},
        {"id": "org.example.droid", "source": "moos",
         "install": {"kind": "android", "package": "org.example.droid"}},
        {"id": "org.example.mismatch", "source": "moos",
         "install": {"kind": "android", "package": "org.example.other"}},
        {"id": "odd-one", "source": "moos", "install": {"kind": "teleport"}},
        {"id": "Upper-Slug", "source": "moos", "install": {"kind": "npm"}},
        {"id": "nowhere-one", "source": "elsewhere", "install": {"kind": "npm"}},
    ]}), encoding="utf-8")
    for app_id, said in (("org.example.Listed", "flathub"), ("tool-one", "publisher"),
                         ("drop-one", "publisher"), ("vendor-one", "publisher"),
                         ("prog-here", "windows"), ("site-one", "webapp"), ("page-one", "web"),
                         ("org.example.droid", "android"),
                         # Not offered here, or not in the catalogue: the backend tries Flathub.
                         ("org.example.Elsewhere", "flathub"), ("org.example.Unlisted", "flathub")):
        check_origin(copy, app_id, "x86_64", said)
    for app_id, why in (("prog-there", "built for another processor"),
                        ("org.example.mismatch", "an Android id that is not its package"),
                        ("odd-one", "a kind the backend cannot install"),
                        ("Upper-Slug", "not a Mo Store id"),
                        ("nowhere-one", "a source the backend does not install from"),
                        ("no-such-app", "in no catalogue and not a Flathub id"),
                        ("org.example", "two parts are not a Flathub id")):
        check_refused(copy, app_id, "x86_64", why)
    # A catalogue the backend cannot read installs nothing, Flathub ids included.
    for broken in ("{", json.dumps({"apps": {"id": "x"}}),
                   json.dumps({"apps": [{"id": "org.example.Listed", "source": "flathub"},
                                        {"id": "org.example.Listed", "source": "flathub"}]})):
        fixture.write_text(broken, encoding="utf-8")
        check_refused(copy, "org.example.Listed", "x86_64", f"an unreadable catalogue {broken[:20]!r}")

# ── 3d. In Arabic the Store is «متجر MoOS» on every screen moai-do prints ─────
# The Store's launcher (its Name[ar]), MoOS Search, its notifications, What's new and Mo AI's
# cards call it «متجر MoOS»; English says "Mo Store". moai-do's own screens kept the Latin
# "Mo Store" inside Arabic sentences: the install and removal headers, a failed install, the busy
# line, updates, smart setup, the restart refusal and the help. Once the From line above said
# «عبر متجر MoOS», one consent screen named the Store two ways in one language. Each screen is
# read as printed, one language half at a time; then the whole file is read, for the line no run
# here reaches (the restart refusal waits for a Store job that holds its lock). Every answer is
# No or a failed backend: nothing is installed, removed, updated or opened.
ARABIC_LETTER = re.compile(r"[ء-ي]")
OTHER_STORE_NAMES = re.compile(r"Mo Store|متجر Mo(?!OS)")


def arabic_halves(text):
    """The Arabic halves of a bilingual line ("عربي | English"), as a person reads them."""
    return [part for part in text.split(" | ") if ARABIC_LETTER.search(part)]


def store_screen(args, answer, storectl):
    """What `moai-do <args>` prints answered `answer`, beside a backend that runs `storectl`."""
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        bindir = base / "bin"
        bindir.mkdir()
        reached = base / "reached.log"
        doubles = {
            "moos-storectl": storectl,
            "flatpak": "#!/bin/sh\nexit 1\n",
            "moos-gpu-headroom": "#!/bin/sh\nexit 0\n",
            "moos-setup": f'#!/bin/sh\necho "moos-setup $*" >> "{reached}"\n',
            "gtk-launch": f'#!/bin/sh\necho "gtk-launch $*" >> "{reached}"\n',
            "uname": '#!/bin/sh\n[ "$1" = -m ] && { echo x86_64; exit 0; }\nexec /usr/bin/uname "$@"\n',
        }
        for name, body in doubles.items():
            (bindir / name).write_text(body, encoding="utf-8")
            (bindir / name).chmod(0o755)
        env = os.environ.copy()
        env.pop("DBUS_SESSION_BUS_ADDRESS", None)
        env.pop("MOAI_DO_CONFIRMED", None)
        env.update(HOME=str(base / "home"), XDG_CONFIG_HOME=str(base / "home/.config"),
                   XDG_DATA_HOME=str(base / "home/.local/share"),
                   XDG_STATE_HOME=str(base / "home/.local/state"),
                   XDG_CACHE_HOME=str(base / "home/.cache"),
                   PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}")
        done = subprocess.run([BASH, str(MOAI_DO), *args], input=answer, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60, env=env)
        ran = reached.read_text(encoding="utf-8") if reached.exists() else ""
    return done, ran


FAILED_JOB = ("#!/bin/sh\nprintf '%s\\n' '{\"schema\":1,\"state\":\"failed\","
              "\"message\":\"Download failed\"}'\nexit 1\n")
BUSY_JOB = "#!/bin/sh\nexit 75\n"
for label, (done, ran) in {
        "install chatgpt, answered yes, failing": store_screen(["install", "chatgpt"], "y\n", FAILED_JOB),
        "install while the Store is busy": store_screen(["install", "org.example.App"], "y\n", BUSY_JOB),
        "uninstall": store_screen(["uninstall", "org.example.App"], "n\n", FAILED_JOB),
        "update-apps": store_screen(["update-apps"], "n\n", FAILED_JOB),
        "smart-setup": store_screen(["smart-setup"], "n\n", FAILED_JOB),
        "help": store_screen(["help"], "", FAILED_JOB)}.items():
    shown = done.stdout.splitlines() + done.stderr.splitlines()
    arabic = [half for line in shown for half in arabic_halves(line)]
    english = [part for line in shown for part in line.split(" | ")
               if not ARABIC_LETTER.search(part)]
    check(ran == "", f"moai-do {label} must start nothing: {ran!r}")
    check([half for half in arabic if OTHER_STORE_NAMES.search(half)] == [],
          f"moai-do {label} names the Store another way in Arabic; it is «متجر MoOS»: "
          f"{[half.strip() for half in arabic if OTHER_STORE_NAMES.search(half)]}")
    # The rule must not pass by dropping the name: each of these screens is about the Store.
    check(any("متجر MoOS" in half for half in arabic),
          f"moai-do {label} must name the Store «متجر MoOS» in Arabic: {arabic}")
    check(any("Mo Store" in part for part in english),
          f"moai-do {label} must still name it Mo Store in English: {english}")
for number, line in enumerate(do_text.splitlines(), 1):
    if line.lstrip().startswith("#"):
        continue
    for piece in line.split('"'):
        for half in arabic_halves(piece):
            check(not OTHER_STORE_NAMES.search(half),
                  f"moai-do:{number} names the Store another way in Arabic; it is «متجر MoOS»: "
                  f"{half.strip()!r}")

# ── 4. A dismissed administrator prompt is a failure, never a success line ────
# `main` runs inside `if main "$@"; then`, which suspends `set -e` for every do_* function. An
# unchecked `run_priv …` is therefore followed by its own "✓" whatever happened. Until
# 2026-09-17 install-rpm printed "Package staged. Restart…", update-firmware printed "Done" and
# install-nvidia printed "Staged — reboot to activate" after the person DISMISSED the password
# prompt, and the audit trail recorded `ok`. Mo AI's tool harness reads that output back to the
# model as the result of the action, so the assistant then reported a success that never was.
#
# Structural half: no escalation anywhere in the file may go unchecked.
joined = re.sub(r"\\\n\s*", " ", MOAI_DO.read_text(encoding="utf-8"))
for number, statement in enumerate(joined.splitlines(), 1):
    stripped = statement.strip()
    if stripped.startswith("#") or stripped.startswith("run_priv()") or "run_priv " not in stripped:
        continue
    guarded = re.match(r"(if|elif|while|until)\b", stripped) or "||" in stripped \
        or "&&" in stripped or stripped.startswith("!")
    check(bool(guarded),
          "moai-do escalates without reading the result, so its success line prints even when "
          f"the administrator prompt is dismissed: `{stripped[:90]}`")

# Behavioural half: pkexec exits 126 (dismissed), exactly as polkit reports it.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    doubles = {
        "pkexec": "#!/bin/sh\nexit 126\n",
        "fwupdmgr": ("#!/bin/sh\n"
                     'case "$1" in get-updates) echo "Device firmware 1.0 -> 1.1"; exit 0 ;; esac\n'
                     "exit 0\n"),
    }
    for name, body in doubles.items():
        (bindir / name).write_text(body, encoding="utf-8")
        (bindir / name).chmod(0o755)
    env = os.environ.copy()
    env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    env["XDG_STATE_HOME"] = str(bindir / 'state')
    result = subprocess.run([BASH, str(MOAI_DO), "update-firmware"], input="y\n",
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=30, env=env)
    check(result.returncode != 0,
          "update-firmware must FAIL when the administrator prompt is dismissed; "
          f"it exited {result.returncode}")
    check("✓" not in result.stdout,
          f"update-firmware printed a success mark after a dismissed prompt: {result.stdout!r}")
    check("did not complete" in result.stderr,
          "update-firmware must report a failed operation, not assume all devices are unchanged")
    firmware = json.loads((bindir / 'state/moos/firmware-updates.json').read_text())
    check(firmware['state'] == 'cancelled' and firmware['reason'] == 'permission',
          'dismissed privilege must be recorded as cancelled, never updated')

# Firmware inspection must distinguish "no action" (2) from failure (1/3).
for refresh_code, updates_code in ((0, 1), (0, 3), (1, 2), (0, 2), (2, 2)):
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp)
        (bindir / 'fwupdmgr').write_text(
            '#!/bin/sh\ncase "$1" in\n'
            f'refresh) exit {refresh_code} ;;\nget-updates) exit {updates_code} ;;\n'
            '*) echo "UNEXPECTED UPDATE"; exit 99 ;;\nesac\n')
        (bindir / 'fwupdmgr').chmod(0o755)
        result = subprocess.run([BASH, str(MOAI_DO), 'update-firmware'], input='n\n',
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'XDG_STATE_HOME': str(bindir / 'state'),
                 'PATH': f'{bindir}{os.pathsep}{os.environ.get("PATH", "")}'})
        no_updates = refresh_code in (0, 2) and updates_code == 2
        check((result.returncode == 0) == no_updates, 'firmware query failure must fail the action')
        check(('No firmware updates available' in result.stdout) == no_updates,
              'firmware query failure must never be described as no updates')
        check('UNEXPECTED UPDATE' not in result.stdout, 'failed/empty inspection must never update firmware')
        firmware = json.loads((bindir / 'state/moos/firmware-updates.json').read_text())
        check(firmware['state'] == ('none' if no_updates else 'failed'),
              'the recorded firmware state must be the real inspection result')

# A real action flow, with only fwupd/privilege/logger replaced; no device is changed.
for answer, privilege, state, reason, success in (
        ('n\n', 0, 'cancelled', '', True), ('y\n', 0, 'updated', '', True),
        ('y\n', 1, 'failed', 'install', False), ('y\n', 2, 'none', '', True),
        ('y\n', 126, 'cancelled', 'permission', False)):
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp)
        (bindir / 'fwupdmgr').write_text('#!/bin/sh\necho "Device update offer"\nexit 0\n')
        (bindir / 'pkexec').write_text(f'#!/bin/sh\ntouch "{bindir}/privilege-called"\nexit {privilege}\n')
        for name in ('fwupdmgr', 'pkexec'):
            (bindir / name).chmod(0o755)
        result = subprocess.run([BASH, str(MOAI_DO), 'update-firmware'], input=answer,
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'XDG_STATE_HOME': str(bindir / 'state'),
                 'PATH': f'{bindir}{os.pathsep}{os.environ.get("PATH", "")}'})
        firmware = json.loads((bindir / 'state/moos/firmware-updates.json').read_text())
        check((result.returncode == 0) == success, 'firmware action must return the real result')
        check((firmware['state'], firmware['reason']) == (state, reason),
              'firmware history must distinguish cancel, partial failure, success and no action')
        check((bindir / 'privilege-called').exists() == (answer == 'y\n'),
              'declining firmware must never invoke privilege escalation')
        if privilege == 1:
            check('NOT updated' not in result.stderr and 'did not complete' in result.stderr,
                  'a failed multi-device firmware transaction may have updated some devices')

# ── 5. rollback is a TOGGLE: a queued rescue is never cancelled by asking again ─────────
# `bootc rollback` makes the running system the default again when a return is already
# queued. moai-do used to run it anyway and print "next boot will use the previous version".
# The same deployment reading moos-rollback and moos-boot-assess make now decides first.
def rollback_run(deployments, answer="y\n", status_ok=True):
    with tempfile.TemporaryDirectory() as tmp:
        bindir = Path(tmp)
        log = bindir / "pkexec.log"
        import json as _json
        status = _json.dumps({"deployments": deployments})
        (bindir / "rpm-ostree").write_text(
            "#!/bin/sh\n"
            + ('case "$*" in *--json*) cat "$MOOS_TEST_STATUS";; *) echo deployments;; esac\n'
               if status_ok else "exit 1\n"), encoding="utf-8")
        (bindir / "status.json").write_text(status, encoding="utf-8")
        (bindir / "pkexec").write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$MOOS_TEST_PKEXEC_LOG"\n',
                                       encoding="utf-8")
        for name in ("rpm-ostree", "pkexec"):
            (bindir / name).chmod(0o755)
        env = os.environ.copy()
        env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
        env["MOOS_TEST_PKEXEC_LOG"] = str(log)
        env["MOOS_TEST_STATUS"] = str(bindir / "status.json")
        done = subprocess.run([BASH, str(MOAI_DO), "rollback"], input=answer,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=30, env=env)
        return done, (log.read_text(encoding="utf-8") if log.exists() else "")


booted = {"booted": True, "version": "44.3"}
older = {"version": "44.2"}
staged = {"staged": True, "version": "44.4"}
for label, deployments in (("queued", [older, booted]), ("queued behind a staged update",
                                                            [staged, older, booted])):
    done, escalated = rollback_run(deployments)
    check(done.returncode == 0 and escalated == "",
          f"with a rollback already {label}, moai-do rollback must not run bootc rollback "
          f"(it would CANCEL the rescue); ran {escalated!r}, exit {done.returncode}")
    check("nothing was changed" in done.stdout and "44.2" in done.stdout,
          f"a refused rollback ({label}) must say the return is already queued and name it: "
          f"{done.stdout!r}")
done, escalated = rollback_run([booted, older])
check(escalated == "bootc\nrollback\n",
      f"a ready rollback must still escalate exactly `bootc rollback`; got {escalated!r}")
check("44.2" in done.stdout, "moai-do rollback must name the version the next boot returns to")
done, escalated = rollback_run([staged, booted, older])
check(escalated == "bootc\nrollback\n" and "rolling back discards it" in done.stdout,
      "with only a staged update ahead, rollback still queues and warns about the discard")
done, escalated = rollback_run([booted])
check(done.returncode != 0 and escalated == "",
      "with no previous version, rollback must refuse instead of pressing a toggle")
done, escalated = rollback_run([booted, older], status_ok=False)
check(done.returncode != 0 and escalated == "",
      "an unreadable deployment list must never lead to a blind `bootc rollback`")

# ── 6. The Update page's two actions ──────────────────────────────────────────────────────
# do/update-apps no longer opens a held Konsole: moos-open asks once (kdialog, fail closed),
# then runs `moai-do update-apps` with MOAI_DO_CONFIRMED=1 in the background, and the
# confirmed path records the decision as approved. do/update-firmware keeps the window:
# flashing cannot be rolled back, so the list of offered updates must be on screen before
# moai-do's own y/N — it must NOT run pre-confirmed.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    log = bindir / "moai-do.log"
    audit_log = bindir / "logger.log"
    (bindir / "kdialog").write_text(
        '#!/bin/sh\ncase "$*" in *warningyesno*) exit "${KDIALOG_ANSWER:-1}";; esac\nexit 0\n',
        encoding="utf-8")
    (bindir / "moai-do").write_text(
        '#!/bin/sh\nprintf "%s %s\\n" "${MOAI_DO_CONFIRMED:-0}" "$*" >> "$MOOS_TEST_LOG"\n'
        'echo "Done"\n', encoding="utf-8")
    (bindir / "konsole").write_text('#!/bin/sh\necho konsole >> "$MOOS_TEST_LOG"\n',
                                    encoding="utf-8")
    # moos-open says how the run ended in a notification: never on the owner's desktop.
    (bindir / "notify-send").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    for name in ("kdialog", "moai-do", "konsole", "notify-send"):
        (bindir / name).chmod(0o755)
    env = os.environ.copy()
    env.update(PATH=f"{bindir}:{LOGGER_STUB}:/usr/bin:/bin", MOOS_TEST_LOG=str(log),
               LANG="C.UTF-8")
    import time as _time

    def route(url, answer):
        log.unlink(missing_ok=True)
        subprocess.run([BASH, str(MOOS_OPEN), url], env={**env, "KDIALOG_ANSWER": answer},
                       capture_output=True, text=True, timeout=30)
        deadline = _time.monotonic() + 5
        while not log.exists() and _time.monotonic() < deadline and answer == "0":
            _time.sleep(0.05)
        _time.sleep(0.2)
        return log.read_text(encoding="utf-8") if log.exists() else ""

    ran = route("moos://do/update-apps", "0")
    check(ran == "1 update-apps\n",
          "moos://do/update-apps must run `MOAI_DO_CONFIRMED=1 moai-do update-apps` with no "
          f"terminal after the Yes; ran {ran!r}")
    check(route("moos://do/update-apps", "1") == "",
          "moos://do/update-apps must run nothing when the question is answered No")
    firmware_arm = re.search(r"(?ms)^\s{4}do/update-firmware\)(.*?);;", MOOS_OPEN.read_text(encoding="utf-8"))
    check(firmware_arm is not None and "term moai-do update-firmware" in firmware_arm.group(1)
          and "MOAI_DO_CONFIRMED" not in firmware_arm.group(1)
          and "moai_do_detached" not in firmware_arm.group(1),
          "moos://do/update-firmware must open moai-do's own window (the offered updates, then "
          "y/N), never a pre-confirmed background flash")

# The popup that says how it ended speaks ONE language. A label pair inside a status pair once
# reached kdialog as "Firmware | البرامج الثابتة: لم يكتمل | did not finish", reordered by bidi.
# The message is the notification's body: the last argument moos-open hands notify-send.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    popups = bindir / "popups.log"
    (bindir / "kdialog").write_text(
        '#!/bin/sh\ncase "$*" in *warningyesno*) exit 0;; esac\nexit 0\n', encoding="utf-8")
    (bindir / "notify-send").write_text(
        '#!/bin/sh\nfor last in "$@"; do :; done\nprintf "%s\\n" "$last" >> "$MOOS_TEST_POPUPS"\n',
        encoding="utf-8")
    (bindir / "moai-do").write_text('#!/bin/sh\necho "step one"\necho "firmware said boom"\n'
                                    'exit "${MOAI_FAKE_RC:-0}"\n', encoding="utf-8")
    for name in ("kdialog", "moai-do", "notify-send"):
        (bindir / name).chmod(0o755)
    import time as _time

    def popup(url, locale, rc):
        popups.unlink(missing_ok=True)
        environment = {"PATH": f"{bindir}:{LOGGER_STUB}:/usr/bin:/bin", "HOME": tmp,
                       "LC_ALL": locale, "LANG": locale, "MOOS_TEST_POPUPS": str(popups),
                       "MOAI_FAKE_RC": rc}
        subprocess.run([BASH, str(MOOS_OPEN), url], env=environment, capture_output=True,
                       text=True, timeout=30)
        deadline = _time.monotonic() + 5
        while not popups.exists() and _time.monotonic() < deadline:
            _time.sleep(0.05)
        return popups.read_text(encoding="utf-8").strip() if popups.exists() else ""

    arabic = re.compile(r"[\u0600-\u06ff]")
    # The Store's Arabic name is its launcher's Name[ar], «متجر MoOS», never a Latin «Mo Store».
    for url, rc, english, arabic_words in (
            ("moos://do/update-apps", "1", "Mo Store: did not finish — firmware said boom",
             "متجر MoOS: لم يكتمل"),
            ("moos://do/update-apps", "0", "Mo Store ✓ — firmware said boom", "متجر MoOS ✓")):
        shown = popup(url, "C.UTF-8", rc)
        check(shown == english, f"{url} (exit {rc}) in English showed {shown!r}")
        shown = popup(url, "ar_SA.UTF-8", rc)
        check(shown.startswith(arabic_words) and " | " not in shown
              and "did not finish" not in shown and "Firmware" not in shown,
              f"{url} (exit {rc}) in Arabic showed {shown!r}")
    check(not arabic.search(popup("moos://do/update-apps", "C.UTF-8", "1")),
          "an English popup must carry no Arabic half")

# The confirmed path records an approval, not a silent `ok` with no decision.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    (bindir / "logger").write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$MOOS_TEST_AUDIT"\n',
                                   encoding="utf-8")
    # The approval covers this one action: the child it starts must not inherit it.
    (bindir / "moos-storectl").write_text(
        "#!/bin/sh\nprintf '%s\\n' \"${MOAI_DO_CONFIRMED:-unset}\" >> \"$MOOS_TEST_AUDIT.child\"\n"
        "printf '%s\\n' '{\"schema\":1,\"state\":\"success\",\"message\":\"Done\"}'\n",
        encoding="utf-8")
    for name in ("logger", "moos-storectl"):
        (bindir / name).chmod(0o755)
    audit = bindir / "audit.log"
    env = os.environ.copy()
    env.update(PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}", MOOS_TEST_AUDIT=str(audit),
               MOAI_DO_CONFIRMED="1")
    done = subprocess.run([BASH, str(MOAI_DO), "update-apps"], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=30, env=env)
    trail = audit.read_text(encoding="utf-8") if audit.exists() else ""
    check(done.returncode == 0 and "action=update-apps verdict=ok" in trail,
          f"MOAI_DO_CONFIRMED=1 moai-do update-apps must run and audit ok; got {trail!r}")
    child = Path(f"{audit}.child")
    seen = child.read_text(encoding="utf-8").split() if child.exists() else []
    check(seen and all(value == "unset" for value in seen),
          f"the owner's approval must not reach the programs moai-do starts; they saw {seen!r}")

# ── 7. setup-brain is a hand-off to the one brain settings page, never a privilege ─────────
setup_brain = re.search(r"^do_setup_brain\(\) \{(.*?)^\}", do_text, re.S | re.M)
check(setup_brain is not None, "moai-do must define do_setup_brain")
if setup_brain:
    live = setup_brain.group(1).split("return $?", 1)[0]
    check("open_assistant_settings" in live and "run_priv" not in live and "pkexec" not in live,
          "moai-do setup-brain must open the Mo AI settings page without escalating")
check("moos-settings --section=assistant" in do_text,
      "the brain settings hand-off must open moos-settings --section=assistant")

# ── 8. check-update reads the one update authority and changes nothing ──────────────────────
# "Is there an update?" is a READ. The resolver is doubled through the same variable `update`'s
# tests use; pkexec is a trap that records any call. Each backend answer must become words and a
# machine line, and none of them may escalate, prompt or stage.
with tempfile.TemporaryDirectory() as tmp:
    bindir = Path(tmp)
    trap = bindir / "pkexec.log"
    calls = bindir / "backend.log"
    (bindir / "pkexec").write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$MOOS_TEST_PKEXEC_LOG"\n',
                                   encoding="utf-8")
    (bindir / "pkexec").chmod(0o755)
    backend = bindir / "moos-image-update"
    env = os.environ.copy()
    env.update(PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}", MOOS_TEST_PKEXEC_LOG=str(trap),
               MOOS_IMAGE_UPDATE_BACKEND=str(backend), MOOS_TEST_BACKEND_LOG=str(calls))

    def check_update(document=None, code=0, stderr=""):
        import json as _json
        body = _json.dumps(document) if document is not None else ""
        backend.write_text(
            "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$MOOS_TEST_BACKEND_LOG\"\n"
            f"printf '%s' '{body}'\n"
            + (f"printf '%s\\n' 'moos-image-update: {stderr}' >&2\n" if stderr else "")
            + f"exit {code}\n", encoding="utf-8")
        backend.chmod(0o755)
        calls.unlink(missing_ok=True)
        # No stdin at all: a read that prompted would read EOF, never hang.
        return subprocess.run([BASH, str(MOAI_DO), "check-update"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=60, env=env,
                              stdin=subprocess.DEVNULL)

    record = {"schema": 1, "state": "available", "edition": "moos-nvidia",
              "booted_version": "44.20260928", "latest_version": "44.20260929",
              "staged_version": "", "current_digest": "sha256:" + "b" * 64,
              "latest_digest": "sha256:" + "d" * 64}
    done = check_update(record)
    asked = calls.read_text(encoding="utf-8") if calls.exists() else ""
    check(asked == "state --format json\n",
          f"check-update must ask the backend for its state and nothing else; asked {asked!r}")
    check(done.returncode == 0 and "A newer version is available: MoOS 44.20260929" in done.stdout
          and "نسخة أحدث متاحة" in done.stdout,
          f"an available update must be said in both languages: {done.stdout!r}")
    check("MOOS_UPDATE state=available edition=moos-nvidia current=44.20260928 "
          "latest=44.20260929 staged=-" in done.stdout,
          f"check-update must end with its machine line: {done.stdout!r}")
    check("Continue?" not in done.stdout, "a read must never ask to continue")
    for state, words in (("current", "MoOS is on the latest signed version"),
                         ("staged", "An update is ready — restart to apply it: MoOS 44.20260929"),
                         ("replace-staged", "will replace the staged update 44.20260929"),
                         ("blocked-downgrade", "is not newer than this computer's"),
                         ("busy", "An update is being prepared right now")):
        done = check_update({**record, "state": state, "staged_version": "44.20260929",
                             "latest_version": "44.20260930" if state != "blocked-downgrade"
                             else "44.20260901"})
        check(done.returncode == 0 and words in done.stdout
              and f"MOOS_UPDATE state={state} " in done.stdout,
              f"check-update must explain the {state} state: {done.stdout!r} {done.stderr!r}")
    done = check_update(None, code=2, stderr="the booted deployment is not a signed official "
                                             "MoOS origin")
    check(done.returncode == 0 and "MOOS_UPDATE state=unsigned" in done.stdout
          and "does not run a signed official MoOS image" in done.stdout,
          f"an unsigned origin is an answer, said plainly: {done.stdout!r} {done.stderr!r}")
    done = check_update(None, code=4, stderr="registry lookup failed: timeout")
    check(done.returncode == 1 and "registry lookup failed" in done.stderr
          and "MOOS_UPDATE state=unknown" in done.stdout,
          f"a failed lookup must fail with the backend's reason: {done.stdout!r} {done.stderr!r}")
    done = check_update(None, code=2, stderr="usage: argument command: invalid choice")
    check(done.returncode == 1, "an unrelated exit 2 (a usage error) is a failure, not 'unsigned'")
    done = check_update({"schema": 1, "state": "exploded"})
    check(done.returncode == 1 and "Unknown update state" in done.stderr,
          "a state the check does not know is a failure, never a guess")
    backend.write_text("#!/bin/sh\necho not-json\n", encoding="utf-8")
    done = subprocess.run([BASH, str(MOAI_DO), "check-update"], capture_output=True, text=True,
                          timeout=60, env=env, stdin=subprocess.DEVNULL)
    check(done.returncode == 1 and "unreadable" in done.stderr,
          "an unreadable backend answer must fail the check")
    check(not trap.exists(), "check-update must never reach pkexec")

# ── 9. restart asks logind, and never while something is being written ─────────────────────
# systemctl is a recorder; rpm-ostree answers from a file the test writes. A Mo AI job token,
# a held Mo Store lock, a held deployment lock or an rpm-ostree transaction must each refuse
# BEFORE the question; the restart's own job token and a leftover older than a job can live
# must not. Nothing here restarts anything.
# `systemctl reboot` checks inhibitors itself only on a terminal, and a Mo AI job has none: a
# block held by this user was ignored and a root-held one became a password prompt. Every path
# asks for the check.
REBOOT = "--check-inhibitors=yes reboot\n"


def restart_gate():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        bindir = root / "bin"
        bindir.mkdir()
        runtime = root / "run"
        (runtime / "moai-jobs").mkdir(parents=True)
        cache = root / "cache"
        (cache / "moos-store").mkdir(parents=True)
        deploy_lock = root / "moos-image-update.lock"
        deploy_lock.touch()
        # The processes the check can see: no process folders by default, so a real update
        # timer running on this machine during the test cannot decide the result. The lock
        # table and this process's mounts stay the kernel's own, so a lock the test really
        # holds is really seen.
        proc = root / "proc"
        proc.mkdir()
        (proc / "locks").symlink_to("/proc/locks")
        (proc / "self").symlink_to("/proc/self")
        status = root / "status.json"
        reboots = root / "systemctl.log"
        (bindir / "systemctl").write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$MOOS_TEST_SYSTEMCTL_LOG"\n'
            'exit "${MOOS_TEST_REBOOT_RC:-0}"\n', encoding="utf-8")
        (bindir / "rpm-ostree").write_text(
            '#!/bin/sh\n[ -f "$MOOS_TEST_STATUS" ] || exit 1\ncat "$MOOS_TEST_STATUS"\n',
            encoding="utf-8")
        (bindir / "pkexec").write_text('#!/bin/sh\necho "$*" >> "$MOOS_TEST_SYSTEMCTL_LOG.pkexec"\n',
                                       encoding="utf-8")
        for name in ("systemctl", "rpm-ostree", "pkexec"):
            (bindir / name).chmod(0o755)
        import json as _json
        idle = {"deployments": [{"booted": True, "version": "44.20260928"}], "transaction": None}

        def restart(answer="y\n", deployments=idle, args=("restart",), **extra):
            reboots.unlink(missing_ok=True)
            if deployments is None:
                status.unlink(missing_ok=True)
            else:
                status.write_text(_json.dumps(deployments), encoding="utf-8")
            env = os.environ.copy()
            env.update(PATH=f"{bindir}{os.pathsep}{env.get('PATH', '')}", HOME=str(root),
                       XDG_RUNTIME_DIR=str(runtime), XDG_CACHE_HOME=str(cache),
                       MOOS_IMAGE_UPDATE_LOCK=str(deploy_lock), MOOS_PROC_ROOT=str(proc),
                       MOOS_TEST_STATUS=str(status),
                       MOOS_TEST_SYSTEMCTL_LOG=str(reboots), **extra)
            env.pop("MOAI_DO_CONFIRMED", None)
            done = subprocess.run([BASH, str(MOAI_DO), *args], input=answer, capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=60, env=env)
            return done, (reboots.read_text(encoding="utf-8") if reboots.exists() else "")

        done, ran = restart()
        check(done.returncode == 0 and ran == REBOOT,
              f"a confirmed restart must ask for exactly `systemctl --check-inhibitors=yes "
              f"reboot`; ran {ran!r}, exit {done.returncode}, {done.stderr!r}")
        check("unsaved work is lost" in done.stdout and "✓" in done.stdout,
              "the restart must warn about unsaved work before asking, and say it is restarting")
        done, ran = restart("n\n")
        check(done.returncode == 0 and ran == "", "a declined restart must restart nothing")
        done, ran = restart("", args=("--confirmed", "restart"))
        check(done.returncode == 0 and ran == REBOOT,
              "the confirmed tool path (moai-do --confirmed restart) must not prompt a second time")
        done, ran = restart("y\n", MOOS_TEST_REBOOT_RC="1")
        check(done.returncode != 0 and "✓" not in done.stdout and "Nothing changed" in done.stderr,
              "a restart logind refuses (an inhibitor, a second user) must fail, never claim success")
        staged = {"deployments": [{"staged": True, "version": "44.20260929"},
                                  {"booted": True, "version": "44.20260928"}], "transaction": None}
        done, ran = restart(deployments=staged)
        check(ran == REBOOT and "44.20260929" in done.stdout and "staged update" in done.stdout,
              "a staged update is not a reason to refuse; the owner is told it will be applied")

        refusals = []
        token = runtime / "moai-jobs" / "job-0a1b2c3d-running-install_app"
        token.touch()
        refusals.append(("a running Mo AI job", restart(), "install_app"))
        old = time.time() - 3 * 3600
        os.utime(token, (old, old))
        done, ran = restart()
        check(ran == REBOOT, "a running token older than any job can live is a leftover")
        token.unlink()
        own = runtime / "moai-jobs" / "job-0a1b2c3e-running-restart_computer"
        own.touch()
        done, ran = restart()
        check(ran == REBOOT, "the restart's own job token must not refuse the restart")
        own.unlink()
        (runtime / "moai-jobs" / "job-0a1b2c3f-done-install_app").touch()
        done, ran = restart()
        check(ran == REBOOT, "an ENDED job is not a reason to refuse")
        for path, label in ((cache / "moos-store" / "job.lock", "a Mo Store job"),
                            (deploy_lock, "an image being staged")):
            path.touch()
            with open(path, "r", encoding="utf-8") as held:
                fcntl.flock(held.fileno(), fcntl.LOCK_EX)
                refusals.append((label, restart(), "Nothing changed"))
                fcntl.flock(held.fileno(), fcntl.LOCK_UN)
        # A deployment writer whose lock the user cannot read is still seen by its command line.
        for pid, argv in (("4242", [b"bootc", b"switch", b"--enforce-container-sigpolicy",
                                    b"ghcr.io/moalfarras-sys/moos-nvidia:latest"]),
                          ("4243", [b"/usr/bin/python3", b"/usr/libexec/moos-image-update",
                                    b"auto"])):
            (proc / pid).mkdir()
            (proc / pid / "cmdline").write_bytes(b"\0".join(argv) + b"\0")
            refusals.append((f"a running {argv[0].decode()} {argv[-1].decode()}", restart(),
                             "being written"))
            shutil.rmtree(proc / pid)
        (proc / "4244").mkdir()
        (proc / "4244" / "cmdline").write_bytes(b"/usr/libexec/moos-image-update\0state\0")
        done, ran = restart()
        check(ran == REBOOT, "a read-only `moos-image-update state` is not a deployment writer")
        shutil.rmtree(proc / "4244")
        # btrfs, the home folder's filesystem here: stat reports the SUBVOLUME's device while
        # the lock table prints the filesystem's — the one mountinfo gives the mount holding
        # the path. A key built from stat alone never matched, so a real Mo Store job on the
        # station did not refuse the restart (tmpfs /tmp hid it from this gate). The kernel's
        # table is replaced by the shape it has there: this inode, the mount's device.
        store_lock = cache / "moos-store" / "job.lock"
        store_lock.touch()
        inode, real_dev = store_lock.stat().st_ino, store_lock.stat().st_dev
        mount_dev = (254, 7)
        check((os.major(real_dev), os.minor(real_dev)) != mount_dev,
              "the fixture's mount device must differ from stat's, or it proves nothing")
        (proc / "locks").unlink()
        (proc / "self").unlink()
        (proc / "self").mkdir()
        point = os.path.realpath(root).replace(" ", "\\040")
        (proc / "self" / "mountinfo").write_text(
            "1 0 0:1 / / rw - tmpfs tmpfs rw\n"
            f"36 1 {mount_dev[0]}:{mount_dev[1]} /home {point} rw,relatime - btrfs /dev/sda3 rw\n",
            encoding="utf-8")

        def lock_row(device, pid="999999"):
            (proc / "locks").write_text(
                f"1: FLOCK  ADVISORY  WRITE {pid} {device}:{inode} 0 EOF\n", encoding="utf-8")

        lock_row(f"{mount_dev[0]:02x}:{mount_dev[1]:02x}")
        refusals.append(("a Mo Store lock on btrfs (the mount's device)", restart(),
                         "Nothing changed"))
        # Same inode on an unrelated filesystem: not this file, so not a reason.
        lock_row("fd:01")
        done, ran = restart()
        check(ran == REBOOT, "a lock row that only shares the inode must not refuse the restart")
        # …unless its holder has this very file open (a mount the table cannot place).
        (proc / "4245" / "fd").mkdir(parents=True)
        (proc / "4245" / "fd" / "7").symlink_to(store_lock)
        lock_row("fd:01", pid="4245")
        refusals.append(("a Mo Store lock whose holder has the file open", restart(),
                         "Nothing changed"))
        shutil.rmtree(proc / "4245")
        (proc / "locks").unlink()
        busy = {**idle, "transaction": ["Rebase", ":1.42", "/org/projectatomic/rpmostree1/x"]}
        refusals.append(("an rpm-ostree transaction", restart(deployments=busy), "being written"))
        refusals.append(("an unreadable deployment state", restart(deployments=None),
                         "could not be read"))
        for label, (done, ran), words in refusals:
            check(done.returncode != 0 and ran == "",
                  f"with {label}, moai-do restart must refuse before asking; ran {ran!r}, "
                  f"exit {done.returncode}")
            check(words in done.stderr, f"the refusal for {label} must say why: {done.stderr!r}")
            check("Continue?" not in done.stdout, f"with {label} the question must not be asked")
        check(not (root / "systemctl.log.pkexec").exists(), "a restart never goes through pkexec")
        live_lock = Path("/run/lock/moos-image-update.lock")
        # The journal-isolation meta-gate runs this suite in a one-id user namespace. A real
        # root-owned host lock is then deliberately unmapped and reads as uid 65534, not 0.
        # What this test owns is the invariant that the caller did not create it as itself.
        check(not live_lock.exists() or live_lock.stat().st_uid != os.getuid(),
              "the check must never create the deployment lock as a user")


if fcntl is not None:
    restart_gate()

if errors:
    print("MoOS moai-do test failed:", file=sys.stderr)
    for error in errors:
        print(f" - {error}", file=sys.stderr)
    raise SystemExit(1)

print(f"MoOS moai-do test passed ({len(actions)} actions covered)")
