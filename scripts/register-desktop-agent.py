#!/usr/bin/python3 -I
"""Register the installed desktop and optional isolated Chromium MCP servers per user."""
import argparse
import json
import os
from pathlib import Path
import stat
import tempfile

CLIENTS = {
    "copilot": ".copilot/mcp-config.json",
    "vscode": ".config/Code/User/mcp.json",
    "cursor": ".cursor/mcp.json",
    "gemini": ".gemini/settings.json",
    "antigravity": ".gemini/config/mcp_config.json",
    "roo": ".config/Code/User/globalStorage/rooveterinaryinc.roo-cline/settings/mcp_settings.json",
}


def unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON keys")
    return result


def definition(client, command, args):
    entry = {"command": str(command), "args": args}
    if client in ("copilot", "vscode"):
        entry["type"] = "stdio"
    if client == "copilot":
        entry["tools"] = ["*"]
    return entry


def merge(client, data, desktop, browser):
    key = "servers" if client == "vscode" else "mcpServers"
    if not isinstance(data, dict) or not isinstance(data.setdefault(key, {}), dict):
        raise ValueError("unsupported configuration")
    entries = data[key]
    wanted = {"moos-desktop": definition(client, desktop, ["--input"])}
    if browser:
        wanted["moos-browser"] = definition(client, browser, [])
    for name, entry in wanted.items():
        if name in entries and entries[name] != entry:
            raise ValueError(f"{name} already configured differently")
    if all(name in entries for name in wanted):
        return False
    entries.update(wanted)
    return True


def register(home, client, desktop, browser, apply):
    path = home / CLIENTS[client]
    if client == "copilot" and os.environ.get("COPILOT_HOME"):
        path = Path(os.environ["COPILOT_HOME"]) / "mcp-config.json"
    if not path.is_absolute() or path.parent.resolve() != path.parent:
        raise ValueError("expected an absolute, non-linked profile directory")
    old = None
    if path.is_symlink():
        raise ValueError("linked configuration")
    if path.exists():
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("expected one user-owned regular file")
        old = path.read_bytes()
    data = json.loads(old, object_pairs_hook=unique) if old is not None else {}
    if not merge(client, data, desktop, browser):
        return "unchanged"
    if not apply:
        return "would register"
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    if path.parent.stat().st_uid != os.getuid():
        raise ValueError("profile belongs to another user")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        out.write((json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())
    try:
        if old is None:
            os.link(temp, path)
        else:
            if path.is_symlink() or path.read_bytes() != old:
                raise ValueError("configuration changed")
            os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return "registered"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clients", nargs="+", choices=CLIENTS)
    parser.add_argument("--desktop", type=Path, default=Path("/usr/bin/moos-desktop-mcp"))
    parser.add_argument("--browser", type=Path, help="absolute path to an isolated browser MCP launcher")
    parser.add_argument("--apply", action="store_true", help="write changes after reviewing the dry run")
    args = parser.parse_args()
    for executable in (args.desktop, args.browser):
        if executable and not (executable.is_absolute() and executable.is_file() and os.access(executable, os.X_OK)):
            parser.error("expected an absolute path to an installed executable")
    failed = False
    for client in args.clients:
        try:
            print(client, register(Path.home().resolve(), client, args.desktop, args.browser, args.apply))
        except (ValueError, OSError) as exc:
            print(client, "unchanged", exc)
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
