# Mo Store — architecture and shared contracts

Mo Store is MoOS's one place to find, install, open, update, remove and permission apps:
Linux apps, web apps, Windows programs and Android apps. This file is the contract between
its parts. `docs/DEVELOPMENT_PLAN.md` (P4.x and the "Every app, one verb" table) owns what is
still open; `PROJECT_STATE.md` owns what is measured.

The [Arabic maintainer guide](README-MO-STORE.ar.md) records admitted application libraries, physical V3 workloads, declined packages and how to repeat the checks.

## The rules that do not move

- **Every change of state is a `moos-storectl` job.** The Store window is pure QML and acts only
  through the `StoreBridge` in `build_files/moos-qml-shell.cpp` (enabled for `org.moos.store`
  and `org.moos.welcome` only), which starts `/usr/bin/moos-storectl` with an argv list. A
  `moos:` link may open the Store or an app's page; it never installs, removes or changes a
  permission (`store/install` must never appear in `moos-open`).
- **The signed catalogue (`/usr/share/moos/store/catalog.json`) is the only authority** for
  anything that is not an ordinary Flathub app: web addresses, download URLs, SHA-256 pins,
  sizes, executables inside archives, desktop ids. Nothing a web page, a launcher or an
  argument supplies can name an address or a file to run.
- **Downloads come from the publisher, pinned.** MoOS never mirrors a third-party program.
  Every download names the publisher's own HTTPS URL, its exact size and its SHA-256; a
  mismatch, an oversize body or a non-HTTPS redirect hop fails the job. Downloads land on disk
  under `~/.cache/moos-store/downloads/`, never in the RAM-backed `/tmp`.
- **The engine never says its name.** Store copy may name where an app comes from ("Windows
  programs", "Android apps", "Linux apps", "Web app"), its publisher and a file the person
  holds. It never names wine, bottles, waydroid, proton, lutris, qemu, bubblewrap, flatpak,
  appimage (as a mechanism), wayland, kwin, plasma, KDE, Chromium/QtWebEngine, or another OS.
- **Honest labels.** An app that is not sandboxed (App Drop, Windows, npm) says it can see the
  person's files. "Verified" means Flathub's verified flag, nothing else. A web entry that only
  opens a publisher page says "opened", never "installed".

The read-only engine resolver reports running-app permissions too. App Drop's
extractor is isolated, but its installed launcher has the user's file access.
Runtime `extensions` in `app-engines.json` restrict file resolution to the
appropriate adapter: `.AppImage` uses App Drop and `.flatpakref` uses Flatpak.
An installed adapter for the other format must not make a missing adapter ready.
The unscoped `list` command still reports the complete engine inventory.

## Kinds of app

| kind (index) | catalogue `install.kind` | installs to | runs with | removes |
|---|---|---|---|---|
| `flatpak` | — (`source:"flathub"`) | the user Flatpak installation | `flatpak run` | libflatpak; `--delete-data` also `~/.var/app/<id>`, overrides, portal permissions |
| `webapp` | `webapp` | `~/.local/share/applications/org.moos.webapp.<id>.desktop` + `~/.local/share/moos/webapps/<id>/` | `/usr/bin/moos-webapp <id>` | launcher; `--delete-data` also the profile |
| `appdrop` | `appdrop` (artifact `appimage` or `archive`) | `~/Applications/<id>/` + a MoOS-written launcher + record `~/.local/share/moos/appdrop/<id>.json` | the launcher | App Drop `remove` |
| `windows` | `windows-portable` | `~/.local/share/moos/windows-apps/<id>/` (own prefix) + launcher + record | `/usr/bin/moos-run-foreign --app <id>` | prefix, launcher, record |
| `android` | `android` | the Android container | `waydroid app launch` (via storectl `run`) | `waydroid app remove` |
| `vendor` | `vendor-rpm` | `~/Applications/<id>/` (the payload of a publisher-signed RPM, never layered, no scriptlets) + `org.moos.vendor.<id>.desktop` + record `~/.local/share/moos/vendor/<id>.json` | the launcher | files MoOS wrote |
| `npm` | `npm` | `~/.local` | its command | `npm uninstall` |
| `web` | `web` | nothing (opens the publisher page) | — | — |
| `dropped` | — | an App Drop install that is not in the catalogue | its launcher | App Drop `remove` |

## Runtime lifetime and application management

Every graphical Store launch uses the fixed `moai-open --app` boundary. Its
transient user unit uses `Type=exec` and `ExitType=cgroup`: a short-lived launcher
may exit while its real application stays open. `PartOf=graphical-session.target`
ends that group with the desktop. Manager rejection is an error, never an
Opened result or an unowned `setsid` fallback. This adds no idle launch daemon.

App Drop removal uses the same bounded process-reference check as updates before
its first deletion. Observed users or unavailable inspection leave its program
tree, launcher, receipt and menu unchanged. Catalogue, indexed dropped-app and
remove-file requests retain a failed job with the existing localized refusal;
normal application exit permits retry. This is a snapshot, not a launch/remove
lifetime lease; concurrent launch, hidden/open-only references and arbitrary
personal files inside a normally removed installation tree remain separate work.

Android starts only on an explicit Store operation or confirmed one-time setup.
The long-lived session belongs to `moos-android-session.service`, an on-demand
user unit with no enable/autostart wiring, `PartOf=graphical-session.target` and
normal owner Wayland environment. Store jobs wait for an unambiguous successful
RUNNING response; a setup/download error never becomes readiness. APK file
handling delegates to this same authority. A running session is reused.

A file APK is copied to a private disk snapshot, inspected and installed from
those exact bytes. Its package must appear before the install is reported as
complete; readable installed bytes are checked against the snapshot. Updating
an already present package updates its receipt, while a silent refusal keeps
the previous receipt. Android verifies package signatures at installation;
manifest/receipt inspection is not a substitute for that verification.

Owned receipts for APKs absent from the catalogue appear as unlisted installed
apps when the runtime package is actually present. Their public IDs use
`android-<package>` (a bounded hash for long names), so an identically named
Linux app cannot be accidentally removed. Source-file apps update from a new
file, not an invented catalogue pin. Malformed/unsafe receipts fail closed.

The Library opens the existing native application's Task Manager page through
the fixed `moos://app/task-manager` route. The stock launcher remains upstream's;
MoOS adds no duplicate desktop entry or background process monitor.

## Kept files, readable names and launcher pictures (2026-11-29)

- **Kept files.** An ordinary Windows remove keeps the program's portable files
  (`<id>/retained-app` with `<id>/.retained.json`, schema 1, naming the id). The index now
  publishes them as top-level `retained: [{id, kind:"windows", name_en, name_ar, listed,
  icon, bytes}]` (`bytes` null past 200 000 entries), read through
  `moos_windows_portable.retained_record()`: a foreign or malformed receipt, a linked folder
  or an installed receipt is not kept data. My apps lists them at the end with their size;
  "Delete" arms the row and a second tap within five seconds runs
  `moos-storectl remove --delete-data <id>`. A kept program the catalogue no longer offers
  is reachable only by that explicit delete; an ordinary remove never touches kept files.
  Measured on the V3: DOSBox Staging and Giada kept 1.06 GB and 1.00 GB with no Store surface.
- **Readable file-installed APK names.** `android_display_name()` turns
  `krita-x86_64-5.3.5-release-signed.apk` into "Krita": architecture, version and build
  words are dropped, and an empty result falls back to the package's last part.
- **Launcher pictures.** MoOS gives Files, Disks and Phone interface symbols
  (`moos-folder-symbolic`, …) that live among actions. `moos_store_desktop.launcher_icon()`
  tries the launcher's own application names first, then the symbol in the actions,
  places, devices and status contexts, so no row falls back to a letter tile.
- **Catalogue.** 64 curated Flathub entries (media, 3D printing and CAD, office and
  tasks, mail and chat, emulators and games) with Arabic names, descriptions and
  keywords, verified against Flathub's appstream and summary endpoints on 2026-11-29;
  eight are x86_64-only and say so. Two new collections: `retro-gaming` and
  `make-and-print`. Dolphin Emulator stays reachable through the Flathub index only: its
  id's domain part is not canonical for the catalogue gate. Transliterations were unified
  across platform variants (Joplin, Jellyfin, Xournal++, PeaZip, Upscayl) and imported APK
  labels were shortened (Tasks.org, AnkiDroid, OpenKeychain, OsmAnd, Etar).

## catalog.json (v2)

Top level: `_comment`, `categories[]`, `collections[]`, `featured[]`, `bundles[]`, `apps[]`.

- `categories[]`: `{id, en, ar, glyph}`. Ids: `ess`, `comm`, `work`, `art`, `media`, `fun`,
  `dev`, `ai`, `edu`, `util`, `droid`, `win`.
- `collections[]`: `{id (slug), en, ar, glyph, desc_en?, desc_ar?, apps:[4..24 app ids]}` — the
  Discover rows (editorial groups; an app may be in several).
- `featured[]`: 3..8 hero cards, in display order:
  `{app, title_en, title_ar, tagline_en, tagline_ar, accent?: "#rrggbb"}`.
- `bundles[]`: unchanged (Welcome's four directions must stay).
- Per app, new optional keys: `developer` (≤80), `keywords_en[]`, `keywords_ar[]` (≤12 short
  search words each, e.g. PhotoCraft: `photoshop`, `psd`; `فوتوشوب`), `accent` ("#rrggbb"),
  `icon_url` (https, allowlisted publisher hosts only — the index uses it when there is no local
  icon; the window loads it only when the person allows app pictures from the internet).
- A pinned Android or Windows entry may carry `v3_test` with the tested download’s
  `sha256` and an `ar` and `en` description of the observed task. Record the V3 workload
  in the development plan’s linked evidence. The detail page labels the version, host and
  scope of that run. Replace or remove its evidence when the archive changes. Machine
  requirements and installed state remain independent.
- `install` for `source:"moos"`:
  - `webapp`: `{kind, url (https), hosts[≤24, "*." prefix allowed], identity ⊆ {google,
    microsoft, apple, github}, permissions ⊆ {notifications, microphone, camera, location,
    clipboard, screen}, accent, risk:"web-app", requires_review:true}`; app id a slug
    `^(?=.{2,63}$)[a-z][a-z0-9]*(?:-[a-z0-9]+)*$`; must parse with
    `moos_webapp_policy.parse_entry`. The start page has no query or fragment, including
    empty delimiters. Wildcard hosts may not cover a public suffix; the catalogue gate
    uses the pinned list in `build_files/publicsuffix/`.
  - `appdrop`: `{kind, artifact:"appimage"|"archive", version, downloads:{<arch>:{url, sha256,
    size}}, desktop_id?, wm_class?, exec?, icon?, categories?, risk:"downloaded-executable",
    requires_review:true, external:true}`; top-level `arch` = sorted `downloads` keys.
    `exec`/`icon` are paths relative to the extracted tree (archives); `desktop_id` is the app's
    own reverse-DNS id (its Wayland app id) and becomes the launcher's file name when no other
    launcher already uses it.
  - `windows-portable`: `{kind, version, downloads:{"x86_64":{url, sha256, size}}, exe,
    wm_class?, risk:"downloaded-executable", requires_review:true, external:true}`; top-level
    `engine:"windows"`, `arch:["x86_64"]`, `cat:"win"`. `exe` is the program's path inside the
    zip, or the file name of a single `.exe` download. 64-bit (PE32+) programs only.
  - `android`: unchanged (`url`, `sha256`, `package` = id) plus optional `version`, `size` and
    `signer` (SHA-256 of the APK's signing certificate; Android refuses an update from another
    signer, so the pin records it).
  - `vendor-rpm`: `{kind, repo ("https://…/$basearch", exact allowlist), package, key_fingerprint
    (40 hex; the key must already be trusted by the image), install_root, exec, desktop, icon?,
    wm_class, risk:"downloaded-executable", requires_review:true, external:true}`. The newest
    build is resolved from the publisher's repository metadata, its SHA-256 and size come from
    that metadata, `rpmkeys --checksig` must prove the trusted key signed it, and only the files
    under `install_root` are unpacked into the person's home. Today: the official ChatGPT desktop
    app (OpenAI key `3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4`).
  - `npm`, `web`: unchanged. The old `appimage` kind (a bare file in `~/.local/bin`) is retired.

## Documents in `~/.cache/moos-store/`

All written atomically (temp file + rename), mode 0600, read by the QML with XHR.

- `index.json` — written by `moos-store-index`. A LIST: per app the existing keys plus
  `kind`, `name_en`, `search` (one folded string: both names, keywords, developer, id tail —
  lowercase, Arabic diacritics/tatweel removed, أإآٱ→ا, ى/ئ→ي, ؤ→و, ة→ه, Arabic digits→ASCII),
  `branding:{light, dark}|null`, `installed_version`, `update_available`, `eol`,
  `content_rating:"all"|"teen"|"mature"|null`, `compat:{verdict:"ok"|"warn"|"blocked",
  reasons:[keys]}`, `details:"details/<id>.json"|null`. Top level adds `collections`,
  `featured`. Not-apps (BaseApp, add-ons, runtimes, console-only tools) are excluded; installed
  apps that AppStream no longer lists and every App Drop record are included.
- `details/<id>.json` — written by `moos-store-index` with the index generation:
  `{schema:1, id, screenshots:[{thumb, full, caption?, width?, height?}], releases:[{version,
  date, notes}] (≤3), urls:{homepage?, help?, bugtracker?, donation?, source?}, keywords:[],
  languages:{ar?:pct}, requires:{memory?, display_length?, internet?, controls:[]},
  verification:{method?, website?}, license, developer}`.
- `machine.json` — `moos-store-index --print-machine`: `{arch, engines, memory_bytes,
  cpu_cores, gpu:{vendor, name, discrete}, session, free_bytes:{apps}, android:{ready,
  initialized, graphics:"hardware"|"software"}, windows:{ready, x86_32}, screen:{width, height,
  scale}}`. File reads only; free space from the filesystem under `~/.local/share` (never `/`).
- `facts.json` — `moos-storectl facts` (read-only, no lock; the launcher starts it in the
  background): from the cached Flathub summary, `{schema:1, generated_at, apps:{<id>:{download,
  installed, eol, permissions:[keys], x11_only, extra_data}}}`.
- `permissions/<id>.json` — `moos-storectl permissions <id>`: `{schema:1, id, kind, sandboxed,
  rows:[{key, state:"allow"|"deny", changeable}], note_key?}`. Flatpak keys: `network`,
  `files-home`, `files-all`, `downloads`, `devices`, `sound`, `bluetooth`, `background`. Web
  apps: their catalogue permission names. Unsandboxed kinds: `sandboxed:false`, no rows,
  `note_key:"full_access"`.
- `job.json` — unchanged schema. New message keys always arrive with their UI phrase in the same
  change (`tests/test_store_job_language.py` is two-way). A refusal before a job starts (bad id,
  busy) is still published as a terminal job document so the window can say why.
- `updates.json` — items may be `{id, kind:"pin", name, version, installed_version}` for catalogue
  pins newer than what is installed.

Compatibility reason keys: `arch`, `engine_missing`, `android_setup`,
`android_software_graphics`, `low_disk`, `low_memory`, `small_screen`, `needs_internet`,
`x11_only_scaled`, `eol`, `broad_permissions`, `vendor_download`, `not_verified`.

## StoreBridge

Existing invokables keep their names and argv. Added (ids through `validId`, keys and values
through fixed lists in C++ and again in `moos-storectl`):

| QML | argv |
|---|---|
| `removeAppData(id)` | `moos-storectl remove --delete-data <id>` |
| `updateApp(id)` | `moos-storectl update <id>` |
| `appPermissions(id)` | `moos-storectl permissions <id>` |
| `setPermission(id, key, value)` | `moos-storectl set-permission <id> <key> <allow\|deny\|reset>` |
| `setAutoUpdates(on)` | `moos-storectl auto-updates <on\|off>` |

`installApps`, `removeApp` and `runApp` accept every catalogue kind by id.

## Entry points

- `moos-store [--app=<id> | appstream://<id>]` → the window receives `--open-app=<id>` in its
  arguments at start, and through `activateRequested(arguments)` when it is already running,
  and opens that app's page. Mo Store is the `x-scheme-handler/appstream` handler, so Plasma's
  "Uninstall or Manage Add-ons…" opens the app's page here.
- MoOS Search: `/usr/libexec/moos-store-krunner` (D-Bus runner `org.moos.StoreRunner`) offers
  apps that are not installed yet and opens their page; it never installs.
- `moos-webapp <id>` draws a web app (`usr/lib/moos/moos_webapp_policy.py` holds every rule).

## As built (2026-10-14) — additions to the contracts above

These are measured facts from the implementation, recorded so the next change starts from what
exists rather than from the plan.

- **Records.** App Drop: `~/.local/share/moos/appdrop/<slug>.json` (`catalog_id`, `version`,
  `url`, `sha256`, `desktop_id`, `launcher`; no `catalog_id` = kind `dropped`, removed by its
  `slug`). Windows: `~/.local/share/moos/windows-apps/<id>.json` with the program under
  `<id>/app` and its own prefix under `<id>/prefix`. Android: `~/.local/share/moos/android/<package>.json`.
  Vendor: `~/.local/share/moos/vendor/<id>.json`. Web apps: the launcher's `X-MoOS-WebApp=<id>`.
  Store-owned pins are compared with the installed bytes for the running arch; a file adopted
  from another installer is never replaced by a catalogue pin. Android's shared
  `moos_android_apk` reader uses the APK Android keeps: a known version code must increase and
  a known signer must match. When those facts are unreadable, only the Store's own record can
  identify different pinned bytes; an unknown external installation is left alone. After
  installation, a readable APK must confirm the new pin before the Store records success.
- **Downloads** are named by their magic bytes, not the URL, and land in
  `~/.cache/moos-store/downloads/` only when that lies inside HOME (else `~/.cache/…`).
- **Windows programs** run headless while being prepared (`timeout … env -i`, no display, no
  bus, both graphics drivers disabled); 32-bit programs are refused (`windows_legacy_program`).
  Plain `remove` keeps the app's settings prefix; `--delete-data` also removes that owned
  prefix. Settings or sign-in data saved elsewhere in HOME remain outside that removal.
  `wm_class` defaults to the lowercase exe file name until measured per program.
- **Permission documents** add `generated_at` and `installed`; web-app rows add `ask`
  (an unanswered permission reads `state:"deny", ask:true`); note keys are `full_access`,
  `android_managed` (Android apps are sandboxed in their container) and `not_installed`.
- **facts.json** adds top-level `state`/`message` and per-app `eol_rebase`; its permission
  words include `host-commands`.
- **updates.json** adds top-level `auto_updates`; pin rows count in `count` and `app_count`.
  `auto-updates on|off` is not a job (no lock, no job.json): read the state back with
  `check-updates`. After the scheduled user Flatpak transaction, the same timer runs
  `scheduled-catalogue-update` under the Store job lock. It respects the account switch,
  defers to active jobs, and updates installed catalogue recipes. Numeric portable release
  versions newer than the image catalogue survive a system rollback.
- **Refusals** before a job starts are written to job.json with a message key, but never over
  another request's live job (starting/running, updated in the last 120 s); `busy` carries
  `message_key:"busy"`.
- **index.json** adds `listed` (false for installed apps no listing covers — hide them from
  browse pages, keep them in My apps), `slug`/`catalog_id` on dropped apps, `needs`
  (compatibility inputs), `cat` (one of the 12 Store categories; the old `category` keeps its 14
  values), stats counters and the `--machine`/`--facts` options. `details` is a symlink to the
  current generation directory `details-<token>-<rand>`; a generation is complete only with its
  `.complete` marker. machine.json adds `swap_bytes`; `screen` falls back to the compositor's
  saved output configuration.
- **The window** keeps its state, data loading, timers, bridge calls, palette and job phrases in
  `main.qml`; every view is a file beside it that takes the window only as
  `required property var win` and reaches it as `win.<member>` (a cross-file id becomes a root
  member). `X { win: win }` written inside a view file is silently undefined.
  `activateRequested(arguments)` handles `--open-app`/`--open-page`.
- **Windows template.** One template prefix, `~/.local/share/moos/windows-apps/.template`
  (record `.template.json`: schema, wine version, density, created_at), is built headless once
  and rebuilt when `wine --version` changes; each program's prefix is a
  `cp -a --reflink=auto` copy with its own registry. Measured on the station's btrfs: 917.6 MB
  and 12.4 s once, then ~0.17 s and ~1.3 MiB of metadata per program (a full copy elsewhere:
  0.9 GB). Removing the last program removes the template. machine.json `windows` adds
  `reflink` and `template`, and the index's low-disk estimate follows them. The Windows
  runtime never writes menu entries or file associations (`winemenubuilder.exe=d` on every start).
- **Vendor kind.** Installed means record + MoOS-marked folder + MoOS's launcher; versions read
  `version-release`; `check-updates` asks the publisher (at most 45 s, no row when offline);
  an app the catalogue later drops stays openable and removable by id. Every module failure
  maps to a message key through `VENDOR_FAILURE_KEYS` (two-way gated with the window's phrases).
- **Opening by id.** `moos-storectl run <id>` opens any kind the Store installed; Mo AI's
  `open_app`, `moai-do install`'s launch and the `moos://apps/run/<id>` route fall back to it for
  every id that is not a Flatpak.

## The window (Mo Store 2, 2026-10-15)

`main.qml` owns state, data loading, timers, bridge calls, the palette and the job phrases; 41
view files beside it draw. Pages, by the names `moos-store --page=<name>` passes as
`--open-page=<name>`:

| Page | What it is | Bridge calls |
|---|---|---|
| `discover` | Editorial hero carousel (featured), "where apps come from" (counts per family), collection rows, one-step sets, the 12 categories | `installApps` (hero Get, sets) |
| `apps` / `games` | One virtualised grid; category and kind strips; sort; `listed:false` apps hidden | `installApps`, `runApp` |
| `library` (My apps) | Every installed app of every kind, files added by hand included; version change, end of life | `runApp`, `updateApp`, `appPermissions`, `removeApp`, `removeAppData` |
| `updates` | Status card, Update all, Check now, per-app rows (catalogue pins too), the automatic switch, the MoOS updater and firmware cards | `checkUpdates`, `updateApps`, `updateApp`, `setAutoUpdates`, `openSystemUpdater` |
| `settings` | Automatic updates, internet pictures, Windows/Android readiness and setup, sources | `setAutoUpdates`, `openEngine`, `refreshIndex` |

An app's page (`--open-app=<id>`, `appstream://<id>`) replaces the old details popup: colour
band, one primary action whose progress fills it, fact tiles (compatibility, size, version,
age, licence, Arabic share, source), screenshots with a full-screen viewer, permissions and
safety, compatibility reasons in words, links (https only), more from the developer and
similar apps. Three sheets act on it: Review (what is installed, from where, and whether it is
outside the sandbox), Remove (keep data, or remove with data when the shell has
`removeAppData`) and Permissions (Linux switches, web-app Allow / Ask each time / Don't allow,
honest notes for full-access and Android apps).

- **Pictures from the internet** default to on and are a window preference (QtCore
  `Settings`, `remotePictures`): screenshots and catalogue `icon_url` icons load from their
  publishers' sites, and Settings says so; off keeps every page to words and local icons.
- **Curated data** (`icon_url`, `accent`, `developer`, keywords, `popular`) is merged from
  `catalog.json` into each index entry by `normalizeApp`, so the index need not repeat it.
- **Search** folds the query exactly as `moos-store-index` folds `search` and ranks name, prefix,
  word prefix, keyword, then combined names, keywords and summaries. Curated summaries in both
  languages participate. A final tier also matches an Arabic noun without its definite article
  at a word start. The Latin query token `AI` requires a word match or the AI category.
  Selecting a platform filters the full ranked list before resolving product variants.
  The virtual result list can reach matches beyond the former 400-row cut-off.
- **Tests.** `tests/test_mo_store_ui_pages.py` walks every page, sheet and shelf in four windows
  (Arabic dark at 2.5×, a fresh English light install, a bare machine with a live job and a
  building catalogue, the signed catalogue alone) on `tests/fixtures/mo-store/` and fails on
  any QML warning; a planted copy proves it finds a fault in each view file at its own line.
  `make_fixtures.py` regenerates the fixtures byte for byte.

## Craft catalogue extension (2026-10-15)

The catalogue now includes all 13 published Craft Linux desktop apps: PhotoCraft,
VectorCraft, FilmCraft, LightCraft, PdfCraft, EffectCraft, DesignCraft, FigCraft,
WordCraft, SoundCraft, DeckCraft, CADCraft and GridCraft. Twelve new entries use
publisher AppImages for x86_64 and aarch64, with exact size and SHA-256 and an
individual reviewed download/icon rule. All 24 cached files were rehashed during
integration. These are early development releases, as each description explains;
checksum verification and catalogue acceptance are not evidence of complete Adobe
feature parity or of runtime acceptance for all 13 apps. Collections distinguish
the Craft suite and Adobe alternatives. ArtCraft's AI studio has no Linux build
and is not represented as a native install. Total curated entries: 184.

### Useful apps and native games — 2026-10-15

The curated catalogue now contains 200 entries. Sixteen additions use the existing
trusted Linux lifecycle (install, launch, permissions, update and removal), including
Chess, OpenRA, Warzone 2100, Wesnoth, OpenTTD, FreeCol, SuperTux, KPatience,
KMahjongg, PeaZip, FileZilla, GnuCash, Scribus, LMMS, Ardour and Chromium.
Their IDs were checked against the station's current trusted remote. Availability
is not a completed gameplay or audio-hardware acceptance test.

OpenRA downloads original game assets at first use; it is not Generals. Valve lists
Counter-Strike 2 with native Linux requirements; EA's Generals listing requires
Windows. Steam manages those game downloads; neither is presented as a qualified
direct Mo Store installation. Sources: https://www.openra.net/download/ ,
https://store.steampowered.com/app/730/CounterStrike_2/ and
https://store.steampowered.com/app/2229870/Command__Conquer_Generals/ .
Popular-app discovery used https://flathub.org/en/apps/collection/popular/1 on
2026-10-15; most leading entries were already curated. No global search-volume
ranking is claimed.

Store Settings links to the existing MoOS theme and animation authorities. These
open system configuration; they do not install unreviewed theme scripts or change
upstream authentication components.

## Generated catalogue availability

`moos-compat-matrix` reads the same sanitized catalogue and installability policy as Mo Store. Use `--format human --language ar` or `--format json`, and optionally `--app <id>`. Its edition profiles describe shipped engines, not the current machine. Pinned recipe versions are catalogue versions, not a claim of newest upstream releases. Each row explicitly leaves application testing unassessed; an available recipe is not proof of a full install/run/update/remove journey. NVIDIA-only Android software graphics and the registry's unsupported-platform explanation remain visible. Missing inputs, rejected entries and unknown app IDs fail instead of silently publishing a partial or empty report.

When a publisher uses the identical reverse-DNS ID for Linux and Android, the untyped action cannot safely select both. Finamp and Shattered Pixel Dungeon therefore prefer their verified native Linux repository recipes on both architectures. Existing APK receipts remain unlisted Android applications under the existing namespaced inventory; they are not adopted as Linux apps. `test_platform_identity.py` executes the backend action and rejects the former wrong-platform success. Additional overlapping catalogue IDs require an explicit typed-identity design, not another implicit override.


### Windows games on Steam

`moos-storectl game-compatibility 3405690` returns a schema-1 JSON record for the exact Steam App ID. The offline `moos.status` field reports the reviewed local compatibility status. An unassessed title returns `not-assessed`. A known unsupported title includes a dated source and the reason in Arabic and English.

Pass `--with-valve` to request Valve’s current Steam Deck rating. The independent `steam_deck.rating` field can report `verified`, `playable`, `unsupported`, `unrated` or `unavailable`. A connection failure retains the offline MoOS result. The lookup requires no Steam sign-in.


On an x86 desktop, the Games page offers the Steam library when Steam is installed. The same button routes a first-time setup through MoOS. The Store launcher's Games action opens that page directly.

For a standalone Windows game, select **Play as a Windows game** in Dolphin’s file menu. Gaming setup creates the optional per-user gaming profile through its runtime and reads the result back. On launch the file manager asks before sharing the executable’s folder read-only for that session so the game can load its adjacent data. Catalogue programs keep their own Store profile and launcher.

A `tested` game result includes the Steam build ID, the device and interaction scope, a date and the evidence link. App ID `907740` covers the Arctic Attack demo.
