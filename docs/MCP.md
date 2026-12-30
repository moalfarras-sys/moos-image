# MCP servers for MoOS

**What this is:** the five MCP servers every agent working on this repo gets, why each one
earns its place, and the one command that sets them up. Config lives in
[`.mcp.json`](../.mcp.json) (committed) and [`.claude/settings.json`](../.claude/settings.json)
(committed); machine-local values and secrets live in `.claude/settings.local.json`
(**gitignored, never committed**). Both committed files are guarded by
`tests/test_mcp_config.py`, which runs in `just check` and in CI's "Repo gates" step.

## Node, and why the three npx servers go through a shim

On the MoOS development station the agent runs inside the **VS Code Flatpak**,
whose `/usr` is the runtime's, not the machine's. Node is installed on the host,
so `npx` works in a terminal while every session reported
`sequential-thinking (ENOENT): Executable not found in $PATH: npx` — three servers
dead in every session. `scripts/mcp-node.sh` answers the only question that
differs between machines: it runs `npx` when it resolves, and the host's `npx`
through the Flatpak portal when it does not. Off the station (WSL, a plain
checkout, CI) the first branch is taken and nothing changes. No server's
credential path goes through it. For Chrome only, when the configured path is
the stock default, it prefers the executable stable browser created by
`just mcp-setup`. Explicit custom browser paths remain unchanged.

## TL;DR

```bash
just mcp-setup          # reuses or installs native Chromium, writes the local env
just check              # the gate that proves the config is still honest
```

Then add any API keys you want to `.claude/settings.local.json` (see [Credentials](#credentials)).
Everything except image generation works with **no key at all**.

---

## The four servers

| Server | Answers the question | Credential |
|---|---|---|
| `sequential-thinking` | *"I am about to change something load-bearing — have I actually thought it through?"* | none |
| `context7` | *"What is the CURRENT API for this, not the one I remember?"* | optional |
| `chrome-devtools` | *"What does this actually LOOK like, and what does it cost to draw?"* | none (needs a Chrome binary) |
| `image-gen` | *"Make me a wallpaper / boot plate / icon study."* | `GEMINI_API_KEY` |
| `moos-station` | *"What is this machine running right now, and what did someone leave shadowing the image?"* | none |

### `sequential-thinking` — thinking

`npx -y @modelcontextprotocol/server-sequential-thinking`, from Anthropic's reference set.
Structured multi-step reasoning where a later thought is allowed to *revise* an earlier one and
branch off it.

The reason it is here and not just "nice to have": this repo's documented failure mode is a
confident, plausible, wrong conclusion — six traps in `PROJECT_STATE.md` where **the gate was
green while the thing was broken**, most recently a visual tier probe that had never once fired
on the machine it was written for. Use it before touching `build.sh`'s scrub sections, the
initramfs path, the NVIDIA kmod, or anything a gate claims to already cover.

### `context7` — thinking like a programmer

Remote HTTP server at `https://mcp.context7.com/mcp`. Fetches version-current documentation and
real code samples for a named library, instead of the agent recalling an API from training.

This repo is a pile of fast-moving APIs an agent will confidently misremember: **Qt 6 / QML**,
**KDE Plasma 6** (Plasma Style, Aurorae, KWin effects, `plasma-login-manager`), **Flutter/Dart**
(MoPlayer), **React 19 + Vite 8** (the Mo Remote controller PWA), **bootc/OSTree**, **cosign**,
and **GitHub Actions**. A QML property that was renamed between Plasma releases is exactly the
kind of thing that builds clean and fails on the real desktop.

Works anonymously. A free key only raises the rate limit.

### `chrome-devtools` — design and system tuning

Google's official `chrome-devtools-mcp`: a real headless Chrome the agent can navigate,
screenshot, snapshot the accessibility tree of, emulate a phone with, trace, and run Lighthouse
against. 29 tools.

Two concrete jobs in MoOS:

1. **Mo Remote's controller** (`moremote/controller`) is a genuine React 19 + Vite PWA — the one
   MoOS surface a browser can actually render. The agent can now open it, drive it, read its
   console, emulate the phone viewport it is designed for, and take a performance trace instead
   of reasoning about H.264 decode and gesture latency from the source alone.
2. **Artwork review.** `artwork/` generates 2000+ SVGs. The agent can build an HTML contact sheet
   of what it just generated, screenshot it, and *look* — which is the specific discipline
   `artwork/MOOS_UI2_DESIGN.md` and the visual matrix in
   `docs/DEVELOPMENT_PLAN.md` define the required live verification.

It does **not** render QML, Plasma or the login screen. Those are still verified on the live
session per `skills/moos-engineering/SKILL.md`. A browser screenshot is not a desktop screenshot.

Usage statistics and CrUX URL reporting are **switched off** in `.mcp.json` — MoOS pages are not
public and their URLs are not Google's business.

### `image-gen` — image generation

`mcp-image@0.13.2`, exposing one `generate_image` tool. Its npx invocation explicitly
includes `ajv@8.17.1`: the standalone package failed during startup on the ARM host
because `ajv-formats` could not resolve `ajv`. Both versions are pinned together;
verify `initialize` and `tools/list` before updating them. Text-to-image and image-to-image editing, on
Gemini ("Nano Banana") by default, or OpenAI's `gpt-image` with `MOOS_IMAGE_PROVIDER=openai`.
Generates any aspect ratio up to 4K — which matters, because the reference session is 4K at 225%.

**Output goes to `/tmp/moos-generated-images`, deliberately outside the repo.** A generated image
is a draft. It reaches `system_files/usr/share/` only after a human has looked at it and
`artwork/verify_visuals.py` passes on it. Set `MOOS_IMAGE_OUT` to change the directory.

This does not replace `artwork/generate_*.py`. Those are deterministic, reproducible, and
gate-checked; the shipped identity is generated code, not a prompt. Use `image-gen` for
exploration, hero plates, wallpapers and texture studies — the things a script cannot invent.

### `moos-station` — the station, read-only

`python3 scripts/mcp-moos-station.py`, standard library only, added 2026-11-29. AGENTS.md
requires every agent to identify the physical host, the booted and staged signed
deployments, the session, output geometry and scale, the installed component and every
live development copy BEFORE editing. Agents re-derived that from a dozen commands and
kept missing one: a `~/.local` copy shadowing `/usr`, a staged deployment that changes on
the next reboot, a failed unit. Four tools answer it, each with no arguments:

| Tool | Answers |
|---|---|
| `station_overview` | OS, kernel, uptime, booted/staged/rollback/pinned deployments (digest prefixes), session, outputs with mode, scale and rotation, failed system and user units |
| `live_copies` | user-local KWin scripts/effects, plasmoids, looks, themes, icons, launchers and user units that shadow the image (and whether their bytes differ), user-only packages, runtime drop-ins, and the `~/.local/state/moos/live-*/README` records with their retirement notes |
| `kwin_state` | which MoOS scripts and effects the running KWin has loaded, and the user's `[Plugins]`/`[Script-moos*]` overrides |
| `store_state` | Mo Store's cached index (apps, installed by kind, kept files), the last job and pending updates |

It runs only read-only commands (`rpm-ostree status --json`, `kscreen-doctor -j`,
`systemctl --failed`, KWin's `isScriptLoaded`/`isEffectLoaded`), each with a timeout, through
`flatpak-spawn --host` inside a Flatpak editor. `tests/test_mcp_moos_station.py` drives it over
stdio with a private HOME and refuses a planted state-changing command. On the V3 its first
run reported the staged 1209 deployment, the eDP-1 panel disabled beside DP-11 at 2.5, the
Nasaq live copy and failed transient check units left in the user manager.

---

## Credentials

Nothing here is required to start working. Only image generation needs a key.

| Variable | Needed for | Where to get it | Cost |
|---|---|---|---|
| `GEMINI_API_KEY` | `image-gen` (default provider) | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) | model/account dependent; no free image-generation guarantee |
| `OPENAI_API_KEY` | `image-gen` only if you set `MOOS_IMAGE_PROVIDER=openai` | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) | paid |
| `CONTEXT7_API_KEY` | `context7` — **optional**, raises the rate limit | [context7.com/dashboard](https://context7.com/dashboard) | free tier |
| `MOOS_CHROME` | `chrome-devtools`, if Chrome is not at `/opt/google/chrome/chrome` | written for you by `just mcp-setup` | — |

**Never put a key in `.mcp.json` or `.claude/settings.json`.** Both are committed, and
`tests/test_mcp_config.py` fails the build if a value in either one looks like a live credential.
Keys go in `.claude/settings.local.json`, which `.gitignore` keeps out of every commit:

```json
{
  "env": {
    "GEMINI_API_KEY": "AIza...",
    "MOOS_CHROME": "/var/home/YOU/.cache/moos-mcp/chrome"
  }
}
```

A missing variable is **not** fatal: Claude Code warns, the server still starts, and only the
call that needs the key fails.

### Browser selection in terminals and VS Code

**`settings.local.json` alone does not work for it, and this was measured.** With `MOOS_CHROME`
set in that file *and* visible to every command Claude Code ran, `chrome-devtools` still died on
the first navigate with:

```
Browser was not found at the configured executablePath (/opt/google/chrome/chrome)
```

— the unsubstituted default. `.mcp.json` expands `${VAR}` from the environment the CLI was
**launched with**, and the settings `env` block is applied after that, so a variable that lives
only in settings never reaches the server's argv.

`just mcp-setup` writes **both**: the settings entry (for anything that reads it later)
and an `export` in `~/.bashrc` (the half that actually works). It is idempotent — running it twice
rewrites the line rather than appending a second one. **Open a new terminal before restarting
Claude Code**, or the export is not in the environment yet.

The shim now also resolves `~/.cache/moos-mcp/chrome` when the default path reaches
it. A desktop-launched editor therefore does not need to inherit `.bashrc` for
the setup browser to work. This fallback does **not** source shell profiles or
load credentials, and does not change explicit browser choices. Credential
environment expansion still needs checking in the client that launches the MCP.

---

## Setup

### `just mcp-setup`

Run once per machine. It:

1. reuses a runnable browser from `MOOS_CHROME`, the system, or existing Playwright/Puppeteer
   caches; if none exists, downloads native Chromium with Playwright (including Linux ARM64),
2. symlinks it to the stable path `~/.cache/moos-mcp/chrome` so a Chrome version bump does not
   break the config,
3. writes `MOOS_CHROME` into `.claude/settings.local.json`, merging rather than overwriting any
   keys already there.

Then open a new terminal and restart your Claude Code session so it re-reads the config.
Run `/mcp` to inspect each connection. A connected browser server is not enough: use
`list_pages` to prove its browser actually launches.

### Verified development environment (2026-09-06)

On the Oracle ARM host, credential-free JSON-RPC `initialize` and `tools/list`
passed for sequential-thinking (1 tool), Context7 (2 tools, anonymous HTTP),
Chrome DevTools (29 tools), and the corrected image server (1 tool). The old
image invocation failed with `Cannot find module 'ajv'`; the pinned pair above
passed both protocol requests. No image-generation request or paid API call was made.

The configured default `/opt/google/chrome/chrome` was absent. The existing native
Playwright browser at `~/.cache/ms-playwright/chromium-1243/chrome-linux-arm64/chrome`
successfully launched through Chrome DevTools and returned an isolated `about:blank`
page. Setup now discovers that browser rather than downloading a duplicate.
These probes verify the configured server processes, not automatic registration
in every editor or coding-agent client.

The persistent .NET SDK is `~/.local/share/dotnet` (10.0.400, ARM64 runtime
10.0.11). A temporary `net10.0` console project compiled and ran on both host
and VS Code Flatpak using the explicit SDK path. Repository projects target
`net10.0`, with the Windows agent targeting `net10.0-windows`/`win-x64`;
this smoke test does not prove Windows execution or every project build.
VS Code's local settings already select this SDK and add it to new terminals.
An older inherited agent shell may still lack `dotnet` on PATH; use
`~/.local/share/dotnet/dotnet` without reloading the owner's editor.

### Approval

**MoOS station diagnosis (2026-09-19):** the VS Code Flatpak already exposes the
host filesystem, devices, Wayland and the host execution portal; host `npx`
executes successfully. The installed Claude extension is present. A real
sequential-thinking `initialize` and `tools/list` round trip returned one tool.
The default Chrome binary and setup symlink were absent, although browser caches
exist: run `flatpak-spawn --host just mcp-setup`, then reconnect the server and
exercise `list_pages`. A model's name does not determine those capabilities.

Project permissions now explicitly allow host `just check`, workstation/MCP
setup and read-only screen/session health checks. They are exact commands or
narrow prefixes, not an unrestricted host shell. Root installation, signing,
force-push and reboot protections remain unchanged. MCP approval, shell command
approval, workspace trust and the operating system's permissions are distinct;
fixing one does not prove the others. Use `/permissions` and `/mcp` in the actual
Claude session to see its effective rules and connections. See the official
[permission reference](https://code.claude.com/docs/en/permissions) and
[VS Code guide](https://code.claude.com/docs/en/vs-code).

`.claude/settings.json` lists all four in `enabledMcpjsonServers`, so no agent has to approve
them one by one. One caveat from Claude Code's own docs: in a **freshly cloned** repo those
committed approvals are ignored until you have trusted the folder — run `claude` in the repo once
and accept the workspace trust dialog. After that the approvals apply.

### In GitHub Actions

`.github/workflows/claude.yml` runs `claude-code-action` on `@claude` mentions. There is no Chrome
in that runner, so `chrome-devtools` reports a connection failure there and the other three work
normally. That is expected and harmless — it is a warning to the agent, not a failed job. Do not
"fix" it by deleting the server.

---

## Adding another server

Think hard first. Every server's tool definitions are spent from the agent's context budget, and
every credential is one more thing this project has to trust. The set above is deliberately small.

If you do add one:

1. **Prove it runs here before you commit it.** Drive it over stdio and confirm `initialize` and
   `tools/list` return. A server that fails to connect is worse than no server: it burns a
   startup probe on every session and tells the agent a story about tools it does not have.
2. Add it to `.mcp.json` with `${VAR}` for every credential.
3. Add it to `enabledMcpjsonServers` **and** `permissions.allow` as `mcp__<name>` in
   `.claude/settings.json` — `tests/test_mcp_config.py` fails if you forget either.
4. Document it here: what question it answers, and what it costs.

### Considered and rejected

- **GitHub MCP** — `gh` is already installed and already allowed without a prompt. The MCP server
  would add ~30 tool definitions to do what `gh pr view`, `gh run view --log-failed` and
  `gh issue` already do from Bash.
- **Playwright MCP** — real overlap with `chrome-devtools`, which additionally gives performance
  traces and Lighthouse. Two browser servers is two browser downloads and double the tools.
- **Filesystem / Git / Memory reference servers** — Read, Write, Edit, Grep and Bash `git` already
  cover these natively, and Claude Code has its own memory.
- **Figma** — MoOS has no Figma file. The design system is generated by
  `artwork/*.py`; the source of truth is code and
  `artwork/MOOS_UI2_DESIGN.md` is the visual contract.

### Optional desktop control on MoOS

The bundled `moos-desktop-mcp` runs over local stdio in the signed-in desktop.
Keep the default `moos-station` diagnostics read-only. To opt in on an image
that ships the desktop tool, run `codex mcp add moos-desktop -- /usr/bin/moos-desktop-mcp`.
Start a fresh client session. Remove it with `codex mcp remove moos-desktop`.

Clients with a minimal environment resolve the current user’s session bus and display through the user manager. The state tool reads screen geometry. By default, for each action, including listing window
titles, the owner selects Allow once in the desktop dialog. Deny is selected
initially. A locked or unavailable session refuses access. The server delegates
fixed operations to installed moos-control with user privileges. It accepts no
shell command or input text. The live display profiles also need the updated
moos-control and moos-cloud-desktop in the installed image. For local review
register a versioned copy under ~/.local/lib/moos-review and remove that copy
when switching to the shipped executable. No system service is installed.

#### Owner permissions

Open **Desktop Agent Permissions** (صلاحيات وكيل سطح المكتب) from the app
launcher, or run `moos-desktop-mcp --permissions` locally. Choose **Allow all desktop
tools** or **Don’t allow** and save. Allow persists for all three permissions.
Don’t allow stops every desktop MCP tool, including state. Cancel preserves
the previous choice. Legacy partial grants stay partial until an explicit
selection. The setting applies to **all local clients of this server under
your account**, including future sessions.
For a single managed virtual display, the `portrait` desktop action selects
960×1600 for an upright phone. The existing `phone` action selects 1280×720
landscape and `desk` selects 1920×1080. Each live action resets scale to 100%
and may move windows. It checks the resulting mode and leaves the launch
configuration untouched. Request another screen view after resizing. A
physical display or multiple outputs must be refused. The stream may use
fewer pixels than the desktop. Read the decoded dimensions in Mawj.

Saving permissions again invalidates pending frames and cached portal sessions,
even when the selected permissions match the previous ones. Request a fresh view.
While waiting for input, a pending view or an open device channel triggers
a lock and permission check every two seconds. An observed lock or an unavailable
lock service discards the frame. The server checks permission changes again
before sending each press, motion or scroll. It can still release keys and
buttons already sent. Saving in another dialog invalidates an older dialog.
The local settings editor records only desktop_permissions enabled or disabled
when saving a choice. The server records completed and failed calls for desktop actions, screen sharing
and input in the system journal under `moos-desktop-mcp`. Read your entries with
`journalctl --user -t moos-desktop-mcp`. These entries omit keys, coordinates,
images, targets, titles and error text. Completion means the request returned
successfully. Verify the effect in a new view.

Only give ongoing access on a trusted account. A client may send screenshots
to a remote model. The three permissions cover distinct operations.

* Desktop actions include launching installed apps, listing window titles,
  changing the virtual display profile and managing windows.
* Sharing sends the entire screen, including other windows and notifications.
* Input allows supported keyboard and pointer events after a fresh view.
  The system portal still controls device and monitor grants.

The local editor saves a private per-user file at
`~/.config/moos/desktop-agent.json`. A missing file restores the original
ask-each-time behavior. Invalid permissions or malformed data block access.
There is no permission-writing MCP method. Restart old clients after upgrading
the executable. Separate browser tools and other desktop services have their
own access settings.

#### Optional visual input for MCP clients

Use a trusted local stdio client that supports image results. For an installed
image containing this change the server definition is:

```json
{"command":"/usr/bin/moos-desktop-mcp","args":["--input"]}
```

Omit the flag for the original two tools. Keep this server out of unattended
allow lists. Each approved `desktop_view` sends the **whole screen** to the
client, potentially including notifications and other windows. Hide private
content before approving. The server keeps a fingerprint of the foreground
window and a single-use token for up to 120 seconds. Use the returned frame
immediately with `desktop_input`, for example with `key` set to `Tab` or with
integer `x` and `y` in original image pixels. With coordinates, `pointer`
accepts `left` (default), `right`, `move`, `scroll_up`, `scroll_down`,
`scroll_left` and `scroll_right`. Use `move` to hover without clicking.
The wheel moves one step per request. Another tool call invalidates the frame.
Use the returned `width` and `height` to map a resized preview back to
original image pixels. The server handles display scaling.

The `key` field accepts individual physical keys named by their lowercase US
positions, including letters, digits and punctuation. Use `Shift+a` for the
shifted position. The desktop keyboard layout still determines the character.
Editing shortcuts include `Ctrl+A`, `Ctrl+S`, `Ctrl+Z` and Shift with Left or Right.
The `key` field also accepts one fixed shortcut per request. Use
`Shift+Tab` for reverse focus, `Ctrl+Tab` for cycling tabs, `Ctrl+F` for
find, `Ctrl+L` for the address bar and `Alt+Left` or `Alt+Right` for history.
These are physical keys. The active application and keyboard layout determine
their effect. Check the target before approving. The server checks focus
again after pressing the modifier and attempts release even on failure.

Review the app and event locally and respond to the desktop portal. A changed
window, moving content, multiple windows for one app, unsupported monitor
geometry or missing portal metadata can cause refusal. Input requires one
upright output and the MoOS keyboard policy service. Desktop events are global.
Keep the target still until the call completes. Inspect the result again before
continuing. The portal connection closes after each action by default.
With all permissions selected, saving opens one system request for keyboard,
pointer and monitor access. Choose whether KDE should remember the decision.
The local settings flow sends no input. To reconnect later, run
`moos-desktop-mcp --connect` in the unlocked session. It requires the existing
full permission. If the system issues a restore token, only the private file
`~/.config/moos/desktop-agent.restore` holds it. The next agent presents it
to the portal, which may require renewed consent. Disable access to discard
the token and close idle grants. Disconnecting or locking closes live sessions.
Partial permissions keep the separate device requests without persistence.
Each event still requires fresh pixels, matching foreground geometry and an
unused frame. Only the owner may answer a system consent dialog.
There is no arbitrary command, clipboard, typing or password API here.

For browser forms and Arabic text use the separate isolated Chrome DevTools
server documented above. A client expecting an existing debugging port needs
that browser running. The repository's isolated launch avoids a persistent
listener and does not inherit personal cookies.

#### Local editor profiles

Run the following from the source checkout on a signed-in MoOS workstation
with the installed desktop tool. Choose only the clients you use. The first
command previews changes. Review the profile names before adding `--apply`.

```sh
python3 scripts/register-desktop-agent.py copilot vscode cursor roo gemini antigravity
```

Copilot uses its native user configuration and VS Code uses its editor-managed
profile. The script keeps unrelated keys, refuses conflicting definitions,
links, duplicate keys and JSON with comments, and leaves client trust decisions
to the owner. Reload the client to discover new tools. The desktop launcher
lets you change access at any time.

For a separate **visible** browser install the reviewed launcher at a stable
user path and add `--browser "$HOME/.local/bin/moos-browser-mcp"` to the preview
and apply commands. This requires Node/npm, native Wayland and a working
Chromium from `just mcp-setup` or `MOOS_CHROME`.

```sh
install -Dm700 scripts/moos-browser-mcp "$HOME/.local/bin/moos-browser-mcp"
python3 scripts/register-desktop-agent.py copilot vscode --browser "$HOME/.local/bin/moos-browser-mcp" --apply
```

The optional `moos-browser` server launches Chrome DevTools MCP 1.17.0
in a fresh profile. It does not attach to personal tabs. Its browser tools
are controlled by the requesting client's MCP settings, independently of
desktop grants. Remove the corresponding server entries there to disconnect.

#### Live account check

After installing the browser launcher above, run `scripts/moos-agent-check`
from a signed-in account. For a personal shortcut, run
`install -Dm700 scripts/moos-agent-check "$HOME/.local/bin/moos-agent-check"`.
The desktop probe reads the unlocked state and display dimensions. The
browser probe opens a visible temporary page, fills Arabic text, presses
Backspace and clicks a button. It verifies both the resulting text and the
browser events. Either probe failing produces a nonzero exit status.

This check never requests a desktop frame or sends global input. Verify the
separate desktop portal grants interactively on a disposable window.
