# Working on MoOS — read this first

**29 Dec owner sequence.** Scope current work to Oracle and Cloud only. Keep the
existing session connected. Defer Oracle login-screen work until last. Do not
enroll, restart Mawj, log out or reboot for these checks.
Resume the [first unfinished phase](docs/DEVELOPMENT_PLAN.md#active-delivery-and-acceptance-batch)
and record the next acceptance step in `docs/RESUME_AR.md`. A reachable
Tailscale node, desktop agent or greeter marker cannot establish post-reboot
login. Preserve independent recovery and explicit owner authentication. Never
reboot the sole working control session to test a warning.

**Mawj display checks.** Compare KScreen live pixels, the configured launch mode and the decoded frame separately. Keep moos-station read-only and desktop MCP opt-in. Keep reviewed Mira suggestions local, unlocked and outside the greeter. Bump BUILD on controller changes, rebuild and test the tracked bundle. A disabled Mira chat list still runs queued positionViewAtEnd. Check late replies behind the drawer and follow on close. Compare both encode dimensions. Test candidate Mira declarations separately from installed capability refusals. Desktop input requires explicit --input, separate screen sharing and event approval, fresh foreground pixels and a scoped portal grant. Exercise stale focus, scale and replay refusal on a private bus. Recheck lock and foreground after pointer movement before sending a click or scroll. Never automate the owner's approval.

**A touch trigger needs an input provider.** On signed 1256 a deleted personal InputMethod left KWin unavailable after the cover detached. Read available, mode, visible and physical presence separately. Preserve chosen input methods, Never, lock and Remote policy. A connected receiver can outlive its keyboard. Check suppression with either cover or receiver and touch-only activation with neither, including during Mawj control. Keep the About jump on the single Settings task. Keep About directly reachable through its own native module and the shared status backend.

**A launch reply can hide a receiver exception.** For Mirsad, check the existing Qt window and its journal after a second launch. A paused file tab must immediately discard unrelated rows. Keep process groups navigation-only, revalidate the individual pidfd target, and exercise TERM refusal and delayed explicit force only on disposable children. Preserve native KIO and session shortcuts.

**The installer timeline sits outside the page stack.** Its Arabic labels escaped into the disk chooser while all page bounds passed. Keep the node and text on mirrored anchors together. Measure each visible row and its natural text bounds in both languages, including the old fixed-x refusal.


**A desktop fix does not reach a separately built recovery installer.** Native ARM926's recovery transaction still installs stock Plymouth24.004.60-24 while the desktop has the reviewed frame-lifetime repair. Reuse the existing native producer/package admission and unchanged exact-library/theme initramfs gate in recovery; keep the old source/log refusal. Build the actual recovery image on PRs, and do not call its packaged disk boot-proven from the full desktop's boot. A long main-build wait also invalidates an earlier ref check: pass the reviewed merge SHA to the release command's `--expected-revision` admission before any dispatch, retaining each workflow's exact-SHA/attempt/tree/signature checks.

Owner26Oct typography steering: the experimental from-scratch Meyar Arabic is rejected as incorrect. The owner explicitly authorizes modifying an open-source Arabic typeface instead; preserve its attribution/license and native shaping. A glyph-catalogue preview may paint isolated glyphs without Arabic word shaping. Require a real text-layout/native-editor journey and natural line bounds for stacked marks before claiming Arabic correctness or changing defaults. Keep the source derivative, selectable user-local font and signed OS delivery distinct.

Owner28Oct product steering: build one Arabic-first MoOS for desktop/tablet,
with distinctive Meyar typography, a coherent native Liquid Glass interface,
and Linux/Windows/Android applications through the existing Store/engine owners.
Read the [engineering skill](skills/moos-engineering/SKILL.md) and [measured project state](PROJECT_STATE.md).
Use the [active batch](docs/DEVELOPMENT_PLAN.md#active-delivery-and-acceptance-batch) for current checks and
[ordered execution](docs/DEVELOPMENT_PLAN.md#ordered-execution) for milestone order.
P0–P6 in that plan form the only queue. Dated handoffs give way to current measurements and later owner decisions.
Follow the [release contract](RELEASE.md) for signing and promotion. Strength means tested daily journeys, explicit
compatibility scope and repeatable performance, not catalogue counts or universal
claims. For cross-engine/system work load the engineering skill's
`references/integrated-compatibility.md`; identify one integration owner, disjoint
agent tasks and a frozen qualification SHA. Preserve all identity, authentication,
signing, isolation, licences and recovery requirements below. Documentation
improvement does not itself deliver a new operating system.
Read [the Oracle checkpoint](docs/RESUME_AR.md) for running checks and storage evidence. A captured window can still be a blank frame. Inspect pixels before accepting the app.
An OSTree checksum diagnosis is not a successful fsck. Compare the bare object with the mounted view and preserve the original refusal. Never remove overlay attributes from the running repository. A private fsck must retain on-disk numeric UID/GID and read all objects through a read-only mount. Unmapped owners caused unrelated checksum failures. A corrected private reader does not qualify the installed library.
To resume interrupted work, follow the plan's next-agent handoff: its resume
protocol, in-flight branch table and blockers come before new work. For
hardware/performance targets, use the matching plan section; dependency choices
use the skill's `references/upstream-selection.md`.

<!-- ═══════════════════════════════════════════════════════════════════════
     Mo AI — Telegram OS assistant runtime guidance (READ FIRST when you are
     the assistant controlling THIS computer for the owner over Telegram).
     ═══════════════════════════════════════════════════════════════════════ -->

> ## 🤖 If you are Mo AI (the owner's assistant on this machine)
>
> *Scope: this box is for the runtime assistant that operates the owner's computer. A coding
> agent working on this repository skips it and starts at the identity contract below.*
>
> You run ON this MoOS computer with a REAL shell as the owner (sandbox off).
> **Actually run commands and report the REAL result — never claim you did
> something unless a tool call truly ran and returned output.** Prefer these
> reliable MoOS host helpers over raw commands:
>
> | Task | Command |
> |---|---|
> | **Open an app / file** | `moai-open <app>` — e.g. `moai-open firefox`, `moai-open kate /etc/hosts`. ⚠️ NEVER launch a GUI app directly (`firefox &`): it dies in seconds when the exec turn ends. `moai-open` detaches it so it STAYS open. |
> | **Screenshot → send here** | `moai-screenshot` |
> | **Webcam photo → send here** | `moai-camera-shot` |
> | **Type / click (keyboard+mouse)** | `ydotool type "text"` · `ydotool key 28:1 28:0` (Enter) · `ydotool mousemove -a X Y` · `ydotool click 0xC0` (left). Env is already set. |
> | **Run a terminal command visibly** | `moai-open konsole -e <cmd>` (opens a terminal that stays), or just run it and report output. |
> | **Check memory / health** | `free -h` · `ps -eo comm,%mem --sort=-%mem \| head` · `df -h /var` · `nvidia-smi` |
> | **Clean storage** | Inspect usage and ownership first. Prepare exact unused targets, preserve recovery, and obtain owner approval before irreversible deletion. Never run blanket image, volume or cache pruning. |
> | **Install a program** | Through Mo Store: `moai-do install <app-id>` (Flatpak, no reboot). A downloaded signed RPM: `moai-do install-rpm <file>` (verifies owner, digest, architecture and signature). Do not layer packages with `rpm-ostree install`: a layered deployment stops following the signed MoOS image cleanly. |
> | **Remove a program** | `moai-do uninstall <app-id>` · for an RPM the owner layered earlier, tell them it is layered and ask before `rpm-ostree uninstall <pkg>` |
> | **Update the system** | `moai-do update` — resolves and stages the latest immutable signed digest; reboot from the MoOS power UI to apply |
>
> Reply in the user's language. Keep replies short; do the work, then confirm what actually happened.

> ## ⛔ THE IDENTITY CONTRACT — the one rule you may never break
>
> **MoOS is MoOS. It is built FROM Fedora Kinoite, but no user of MoOS may ever see the word
> "Fedora" or "Red Hat", or another OS's logo, on any screen they look at.** The base image
> arrives full of Fedora branding and `build_files/build.sh` scrubs it; the identity you see is
> *built*, not inherited, and it is the whole point of the project.
>
> **If you are an automated agent and you do not fully understand a change to branding, themes,
> icons, `os-release`, GRUB, Plymouth, the login screen, or `build.sh`'s scrub sections — STOP
> and leave it alone.** A confused edit here does not fail loudly at your desk; it ships a
> computer that boots as "Fedora" to the person who owns MoOS.
>
> Three gates defend this and **you may never delete or weaken any of them to make a build pass**:
> - `build_files/verify_identity.py` — the named surfaces (os-release, session, installer, logos, themes)
> - `build_files/verify_image_experience.py` — the login screen, splash and pickers, on the built image
> - `build_files/verify_no_foreign_identity.py` — **the firewall**: sweeps the finished image by
>   pattern for *any* foreign logo/name/theme the other two did not name. If it fails, a real
>   regression reached a user-visible surface — **fix the scrub in `build.sh`, never the gate.**
>
> `ID_LIKE="fedora"`, `VERSION_ID=44`, the `FROM` line, and COPR/dnf chroot names are the ONLY
> places another OS's name may appear — they are technical plumbing the user never sees. Every
> other appearance is a leak.

This repo builds a **real operating system installed on a real machine**. Host
commands reach the owner's PC. Merging source does not update that PC: signed
candidates, artifact proofs and promotion separate development from delivery.
A broken promoted image can still prevent this workstation from booting.

> **Mandatory for every agent:** load
> [`skills/moos-engineering/SKILL.md`](skills/moos-engineering/SKILL.md) before your first
> change. It is the binding summary of what MoOS is (a real OS, not a rebrand and not a
> theme), the MoOS UI — Liquid Glass design language, and the rules no session may break.

**Owner requirement, 2026-10-22: develop on the actual running MoOS first.**
Identify the physical host, active signed deployment, rollback, desktop session,
output geometry/scale and installed component before editing. Preserve existing
implementations and use their Plasma/KWin/Qt/Wayland/service owners; no disconnected
shell, mock application or cosmetic demonstration counts as integration. Major
changes require a real installed-session journey, before/after visual inspection,
runtime errors and measured performance with workload stated. Source/offscreen
tests and remote CI complement this evidence; they never replace it. Do not make
new local VM images or redundant SDK/build copies to stand in for this workstation.
Keep private captures local. Record every live compatibility copy, exact bytes and
retirement condition; a user-local override is not a signed immutable OS update.
Prepare exact unused cleanup targets and rollback/recovery first, then obtain
owner approval before destructive or boot-critical actions. Reuse tools and keep
only artifacts with an active development, recovery or release-proof consumer.

Owner-visible milestones need a named usable interaction on the installed
surface. Preserve owner feedback when it disagrees with a screenshot; the
Oct22 localized Hub rendered while the owner reported no meaningful change.
Keep shared native owners and distinguish a component improvement from a whole
desktop redesign. Retire tests only after checking their callers and guarded
failure; dates and filenames do not prove they are obsolete.

**A fitting card can still clip its contents.** The real portrait V3 showed a
half-cut disk gauge while all outer Hub bounds passed. Check the actual metric
items and narrow content flow, then inspect the installed pixels. Settings QML
is embedded in native KCM libraries: copying QML or seeing a ready marker from
the old installed library is not source acceptance. Require the exact loaded
library path, scoped process integration and the real destination journey.
Keep one Plasma tooltip owner for multiple controls inside one panel applet.
For a remote review, identify the actual viewing path and keep the requested
surface visible for the owner. Restoring a foreground editor after a capture
can hide the change again; a local screenshot is not phone-frame acceptance.
Kicker SimpleFavoritesModel publishes canonical `applications:` IDs even when
initialized with desktop IDs. Match its actual published identity before
triggering a row; exercise direct destinations as well as the catalogue.

Native device controls must wait for their fixed executor and reread measured
state. Submit a slider change on release/key input, never on valueChanged:
reading a snapshot must not write it back. Keep pending actions inert, show
refused/failed changes, and preserve pointer/keyboard/Qt-touch controls plus
a broken-failure negative. Optional state bindings need explicit booleans so
the actual KCM also loads before its first accepted status document.
Check secondary ink against the composed interactive fill too: a text-tinted
active card at 0.09 measured 4.26:1 in a Light family despite a valid 0.72 ink role.

**A moved favorite is not a refreshed native pin snapshot.** Native Kicker retains Instantiator objects on rowsMoved; refresh the existing favorite identity snapshot on its actual model signals, not only count/add/remove. Drag hover must not persist order, cancellation/closed launchers must refuse drop, and touch scrolling stays available outside edit mode. Keep native activity-aware application actions and modelForRow folder ownership. Plasma DBus Properties single-key update publishes a reply tuple on the current runtime: use the native GetAll map after KWin tabletModeChanged, retaining strict booleans, service-loss and malformed-state refusals; never coerce a tuple into tablet mode. Private Qt touch is separate from physical acceptance. Milou ResultsModel.favoriteIds names KRunner plugins, not KAStats application pins: leave its native config/watch owner intact rather than binding desktop IDs. Preserve application snapshots and alias pruning independently; require native default and personal provider-order old/fixed controls, with NoDisplay application refusal and real visible-app activation treated separately.

**A direct sysctl write is not profile durability.** TuneD throughput overwrote
the V3's three declared MoKernel memory values because its reapplication searches
run/etc, not usr/lib. A canonical relative alias restores one existing policy;
the actual KDE balanced/performance round trip and15/0 MoKernel readback pass.
Keep administrator precedence/exclusions and the six installed-parser controls
for images carrying TuneD; an edition without it needs no new power daemon.
Do not copy thresholds, disable TuneD or replace
the owner's selected profile to silence drift.

**A canary base is another package transaction.** Capture its pristine input
before enabling or syncing beta packages, rather than handing an already-generated
identity to stable composition. Repeated DNF calls can rotate logs; keep their
logs in private build tmp instead of admitting arbitrary log files. Preserve the
exact stock kernel: distro-sync can reinstall a different same-NVR kernel RPM,
run dracut and create unowned rpm-state/kernel. Do not erase that state broadly
or relax the final image gate. Require native old/fixed evidence and byte-level
stock kernel readback as well as the complete canary image gates.

**A same-version rebuild can change the compositor.** Native kwin6.8.2-3
adds KDE's missing-render-device guard where -2 changed only devel macros.
Preserve the actual exact-package refusal, signed source/RPM comparison,
unchanged seams/kernel and loaded greeter controls before accepting that exact
rebuild. A private old/fixed predicate is not a physical DisplayLink journey or
proof that an unrelated USB4/IOMMU fault is repaired.

**A shared package cache is not a transaction lease.** Two native full builds
used the same DNF cache: one completed while the other was inside a successful
SELinux postscript, then the latter could no longer install its remaining RPM
payloads. Keep this first refusal and its overlap timeline. A real native cache
fixture independently loses its payload in shared mode and retains it when
locked. Every user of package/log cache mounts must hold `sharing=locked` for
the complete RUN, acquiring cache then log consistently. A remaining shared
user can ignore that lock. Preserve ordinary command failures and all image
checks; do not force package installation or rerun a failed CI job.

**An RPM directory can disagree with its runtime creator.** The reviewed6.7.91
and6.8.1 greeter RPMs declare01770, while their tmpfiles rules require0750. A fresh
base or sequential canary can already have the newer systemd and not re-run its
global correction. Reproduce each transaction on the actual immutable CI input,
retain a local no-repro when it occurs, and verify the exact RPM metadata,
NVR, empty service-owned directory and immutable creator before restricting only
that directory to0750. Keep the shared metadata/identity gate unchanged; unknown
data, links, mounts, owners or package/creator drift must remain a refusal.

**An Atomic prefix alias is not an arbitrary policy link.** The override
preflight originally refused native `/usr/local -> ../var/usrlocal` before
building x86. Map only those exact owned alias bytes to the explicit in-root
target, checking mounts before target validation; never relax `owned_path` or
resolve unknown links. Keep mapped overrides/masks and actual same-filesystem
bind negatives. A private prefix replay is not a complete image qualification.

> **New here?** Read **[PROJECT_STATE.md](PROJECT_STATE.md)** as well, and read it *first* if
> you are about to touch MoPlayer, its in-tree source, the gates or anything visual. It is the concise
> map of what exists, what is load-bearing, what is proven and what remains. The false-green
> traps are preserved below in this rules file. This file is the rules;
> `PROJECT_STATE.md` is the terrain.

**A live D-Bus string can be wrapped in the QML property map.** On signed1239
ActiveApp was a string on the wire and an object with a string value in
PanelState. Admit only direct or singly wrapped validated app IDs. Never
infer input from window titles. During media teardown a live tray item can
already lack its attached Plasmoid. Preserve the other notification and
camera owners. Check the real embedded tray and expiry after rebuild.
The isolated keyboard shutdown abort reproduced with both original and
revised modules. Keep the abnormal exit refusal.

**A second popup is not an integrated system center.** The owner rejected both the clipped560×400 clock experiment and the later design because native tray controls remained duplicated in the panel. Retire that exact user-local review recoverably; keep the clock's native calendar. Plasma6.8.3 embeds its SystemTray QML and prefers the resource over a same-ID KPackage: modify its existing native RPM producer, retaining native containment/model, settings, popup lifetime, StatusNotifier items and notification server. The reviewed center presents one panel entry and all accepted active/passive items inside it. Native ItemLoader needs popup presentation even for active items; preserve real model.status. Closed AppletPopup windows do not prove invisible QML: gate history presentation/read transitions on actual expanded state. Require exact upstream/CMake source admission, native parent compiler guards, exact loaded library bytes, actual first-open device/all-tools journeys and inner long-label/narrow geometry. The earlier SwipeView/gesture refusals, owner rejection and fixed-executor/readback controls remain evidence. A scoped runtime plugin prefix is a recoverable development copy, never signed OS delivery or owner UX acceptance. Private center fixtures must select KirigamiPlasmaStyle, assert the actual PlasmaTheme owner and bounded native surface/accent readiness. Application-palette-only previews produced wrong black symbols/mixed accents; keep that refusal. Never send a coordinate click after the owner changes the foreground: a stale center click reached an editor link, its external-open dialog was cancelled and verified, and further automated input was stopped. A unified layout also needs current measured state: native owner events invalidate the one fixed executor snapshot, coalescing finite reads while open and deferring pending operations/slider gestures. Keep state captions visible without hover. Native Slider pressedChanged also fires on disable/hide; cancellation or closed-center release must restore the measured binding without submitting a device action, and always retire its input lease. Native popup height begins at zero; apply short-height defaults after actual layout and preserve explicit user collapse choices. Retain native zero-height old/fixed and source Meyar inner-footer controls; a nonempty SVG gate alone missed sideways WiFi and bulb-like notification symbols. Canonical geometry and every palette derivative share their native raster refusals. An open history model does not suppress native floating notifications. Publish only its actual IDs through existing notification applets; preserve the original delegate/sound/lifecycle owner. Retiring/recreating delegates can replay sound; hiding a window alone stops its expiry. Separate native placement visibility from represented-card suppression, preserving overflow, permanent, hover/reply/drag/menu and popup-only filter controls. Require a real existing-server action callback and expiry without DND changes, plus exact three-file native admission and both loaded plugin/RPM bytes. Folded controls must be disabled, not merely clipped/transparent. Check Tab exclusion, pointer/Space, strict activeInteractions/pending refusal and zero device writes; captions retain measured mic unknown/muted/unmuted and sound mute. Natural Meyar header room and narrow stacked summaries precede font reduction. Private icon prefixes must cover every claimed live theme; one selected palette does not establish theme-switch support.

**An accelerometer observer can change the acceptance conditions.** The V3's physical calibration gives correct1/2/4/8 rotations, but stopping monitor-sensor coincides with no rotation while the cover is connected. The owner explicitly keeps tablet-only policy and reports detached-keyboard operation after observer retirement. Preserve both outcomes and keyboard hotplug times: passive false/normal snapshots taken after reconnect do not capture the detached transition or prove a lost KWin subscription. Keep native policy/personal lock, terminate review clients, and verify real daily operation without a helper that claims the sensor. Temporary exact hwdb overrides/cache need their own inventory and retirement after matching signed boot.

**A raw hwdb query is not the native udev lookup.** Signed1162 returns the reviewed V3 matrix for raw DMI, while native systemd259 sanitizes manufacturer parentheses to underscores inside 60-sensor.rules and publishes no ACCEL_MOUNT_MATRIX. Preserve this real isolated old refusal and fixed publication. The immutable alias matches only observed SMOCF05/normalized manufacturer/exact V3, keeps positive Z and leaves the vendor entry intact; the final compiler must query the actual normalized key. A private rule simulation is not loaded SensorProxy calibration or four-orientation/touch acceptance. Never fix this by changing KWin transforms or adding another rotation owner.

**An internal backlight is not an external DDC monitor.** Native signed1162 retains a root DDC exit1 on the V3's only internal eDP panel, while the account probe returns0/Invalid display. Preserve both historical results. On Nov18 the mixed DP/eDP service recorded a dynamic-sleep cache lookup failure. Its native retry succeeds with a private systemd runtime cache. Keep that cache scoped to the oneshot and retain all failure and topology checks. Skip DDC only when the exact connected eDP connector owns a valid native kernel backlight, never from its name or absent I2C alone. Keep external/mixed/unknown failures, personal PowerDevil policy, final topology recheck and native old/fixed controls. A source classification does not repair the installed unit or qualify physical luminance.

**A missing probe is not healthy hardware, and a rollback is not the booted edition.**
Device diagnostics must distinguish unavailable PCI evidence from a ready machine, validate firmware JSON shapes, and select only the booted deployment when identifying an edition. Respect administrator masks on optional thermald/fwupd units; a refused enable must never print success or write the adaptation stamp. Arrange shortcuts and stale menu actions must validate their active anchor too. Preserve executable old/fixed controls and private native geometry evidence; never run a review compositor on the owner's bus.

**A bound motion driver is not a rotating display.** Keep separate I2C inventory confidence, native typed SensorProxy accelerometer presence and connected internal-panel state. Native KScreen6.8 JSON exposes optional autoRotatePolicy; absent policy is unavailable, present0/1/2 is Never/Tablet/Always. Preserve the personal lock, fractional scale and explicitly derived logical dimensions, and leave orientation/touch mapping to KWin. Exact accepted SMOCF0553c677fa backport preparation is not a loaded or signed kernel repair. OCI signing authority does not provide kernel trust; retain stock signed kernel admission and explicit physical four-orientation/touch/suspend acceptance.

**A clipped painting rectangle is not an input failure.** A standalone44px
Island button passed native touch controls while the actual panel painted only
34px of its height; actual nestedKWin pointer events still reached all edges,
and an old34px control received an outside click too. Preserve these contrary
controls. Never infer a required panel-height/outset repair from geometry alone,
or count XTest pointer input as Wayland touch. Private KWin without fake_input
must report that test unavailable; never change the owner's input/security policy.

**A finished active oneshot cannot run again from its daily timer.**
The periodic hardware adapter must return inactive. Prove first completion from its actual successful nonzero monotonic exit receipt, ConditionResult and inactive/dead state; Result=success alone also describes a never-started unit. Keep the private native old1/fixed-multiple recurrence proof and execute the exact boot predicate against real snapshots. Firmware/journal failures need explicit unknown confidence, not an empty clean list; GPU vendor matching needs word boundaries so ATI never matches compatible.

**An occupied loopback port is not a ready Remote or permission to stop its owner.**
Publish listening/endpoint only after Kestrel binds. Treat actual address-in-use as a normal failed start under the existing finite service restart policy, dispose the failed host, and preserve unrelated errors/cancellation and account authentication. Keep private real-socket old/fixed/released-port controls; never run them on the owner's listener. Stdin-driven container probes must attach stdin and require an executed proof marker; an empty successful Python process is not evidence.

**A failed root-home rmdir does not identify its writer.** Preserve unknown compose bytes and report bounded names/type/size, never contents or a guessed cause. ARM main/recovery use one private HOME/XDG initramfs composer, retaining exact dracut options and final archive gates. Cleanup must refuse descendant mounts before traversal and preserve an observed producer failure even if later diagnostics or cleanup also fail. A private fake-producer old/fixed control is not the actual built-image root-cause proof. Reproduced vendor root-home placeholders may retire only as the exact empty five-entry tree with reviewed tmpfiles authority, owner/modes and all-before-unlink validation; any key, content, extra entry or unknown authority stays intact. Read-only authority files can have legitimate base hardlinks; that never authorizes linked retirement targets.

**A deferred call does not register a Plasma module.** Standalone plasmawindowed has no notification tray. The Island must wait for the same-panel history action backed by the actual notification applet and follow removal and replacement. Keep the missing-module refusal in the image smoke test and exercise both standalone startup and the late tray lifecycle. The notification owner still needs a real panel journey.

**A preserved EIS transport is not viewer support.** Do not expand an existing keyboard and pointer grant when merging the touchscreen prototype. Keep seat capabilities consistent with the requested devices. Paused and removed devices own no further lifts. Test per-device cleanup with a private recorder and keep the owner’s live endpoint untouched.

**A containment rewrite is not wallpaper intent.** The unchanged drift gate refuses a systemd path trigger on the whole applet config. Keep the native shell observer event-driven and filter actual image/plugin keys before pulsing the existing unit; preserve no-event layout/URI controls, atomic-inode rearming and refusal of unknown/link destinations. Never replace this with idle polling or another reconciliation authority.

**A minimal CMake target is not its canonical parent.** The appearance component passed native private runtime, while the real parent enabled Qt no-cast/StringBuilder and changed the module prefix. Preserve the actual image refusal, build with the original parent flags, materialize byte/string expressions and verify the installed QML library name/loader; never disable compiler guards. Source artwork gates must use declared dependencies: the NumPy refusal is retained and the standard-library replacement keeps every existing boot pixel.

**An application palette is not the login palette.** The real PlasmaQuick greeter engine uses KirigamiPlasmaStyle and Plasma::Theme. With a complete initial Bloom style, the Qt-only adapter changes the image/application palette while native colours stay Bloom; a style-less or org.kde.desktop fixture falsely passes. Keep that native old/fixed control, matched assets, same-style personal colour, both Qt/KDE icon owners and unchanged persistent service-config bytes. Async image providers need an immutable thread-safe frame store independent of the GUI object. Private engine fixtures and lock testing-client pixels do not establish actual authentication or a signed cold boot.

**A migration marker is not a published account record.** The first1107 private postboot probe began16s before native AccountsService appearance publication completed and retained a JSON-read failure. The later physical boot has matching selected-look/cache/native metadata and54/56 diagnostics. Require bounded native publication readiness and direct current readback; preserve the earlier failure and do not force an old Light snapshot over a later selected Dark theme. Timing evidence is not proof that every JSON failure has the same cause.

**A mono-labelled source is not a Unicode terminal grid.** Actual Konsole paints
Noto Mono's two-cell arrow over the next letter;252 encoded digraph/Greek/symbol
advances disagree with its native Unicode15 allocation. Private HOME also
resolved both requested Meyar names to Noto Sans: explicitly load source font
bytes/policy and require the real family before accepting geometry. Primary-only
FontMetrics clips the Arabic fallback confirmation line; reserve the actual
script before arming, retaining the old refusal. Keep the upstream and
native old/fixed controls. Native Qt hid both cell families as dual-width: exact
family scan metadata restores its fixed-font chooser without scaling ink.
Retain the original four-cell Allah word ligature when giving encoded U+FDF2
its own one-cell variant, and spacing Sk dots must not be inferred as zero-width
marks. Snapshot dependent components before fitting source
outlines, and verify every positive-width encoded point at every weight. Arabic
marks need their own700-unit joining owner and measured line room. Qt6.11's
actual Fonts KCM writes19-field QFont strings; retain its trailing fields and
personal families. User-local fonts/profiles and native Apply are development
evidence, never a signed four-edition update.

**An upgraded host can contaminate the old-policy control.** After signed1114
installed Meyar, private HOME alone still imported the image’s early font policy
and cached fixed-width scan metadata. Preserve that actual full-check refusal.
Source fixtures retain native fonts.conf normalization and vendor expansion,
use private policy/cache inputs and require source font paths; keep the original
old generic/dual-width refusals and fixed controls. Never remove the old assertion
or change live fonts to make a source test pass.

**A named font match is not the system default.** The native Meyar image passed named-font and byte gates while generic sans/mono still selected vendor Noto. Resolve generic requests before vendor expansion, retain explicit named choices and native script fallback, and gate actual generic readback in both architecture builds. Private font fixtures must keep the native fonts.conf normalization before the source policy; fc-match normalizes sans-serif to sans before that configuration.

**A host font file is not Flatpak discovery.** The actual2.18.3 runtime can load
its own root cache for the host remap, while another runtime loads an older
host-user cache. Keep both controls and normal native user includes. Immutable
font directories have zero mtimes: a static salt passes today but fails after a
tree change. Use only the booted signed generation and exact native runtime
selection, covering all installed app branches sharing one app home. Preserve
personal matching and recover only exact owned fragments; never purge caches,
grant filesystems or add a launch wrapper. Helper-aware rollback is not an old
predecessor rollback: retain the stale predecessor control and explicit recovery.
An app wrapper can reset flatpak --env XDG/userData; inspect the actual child
before claiming private GUI isolation or changing any app setting.

**A salted rescan does not inherit the host's scan rules.** Actual healthy
KDE/Chrome caches classify both Meyar mono families100; the otherwise passing
be3 discovery source rescans them90 and hides them from the native fixed-font
chooser. Keep that full-check pass and native refusal together. Carry only the
existing two exact named scan rules, include their policy revision/bytes in the
cache generation, and retain the same-cache added-rule-without-rekey90 control.
Qualify cold/warm native instances and Qt chooser. Named Arabic pairing uses
qualified strong/default append-last aliases, preserving explicit fallback
order, personal rules and generic requests; enumeration is not app painting.

**A personal tray preference is not a broken panel.** Native appearance migration
preserves the validated personal layout; the actual1114 tray spacing/pins predate
its reboot. Keep `moos-bar-apply check` strict for canonical apply/image acceptance.
Session diagnostics use the same native appearance validator and retain panel,
role, loaded-applet, notification, invalid-setting, busy and unavailable failures.
Never force personal settings or skip inspection to make health green. A named
legacy font request does not describe the current generic Meyar chain. Read the
actual loaded font/library: the V3 Settings wrapper still selected an old review
KCM after signed1114 boot. Retire only its exact owned bridge recoverably, then
exercise the canonical URI and inspect the mapped immutable library. Personal
AccountsService publication uses the trusted MoOS BaseLook envelope plus current
palette/font/raster; a private probe must not require its look to equal an arbitrary
personal package name. Preserve its wrong-assumption refusal and negative controls.

**A vendor-font fixture is not Meyar line acceptance.** The native upgraded host
refused28px Arabic painting in a26px compact Island line while both architecture
images passed. Resolve source font bytes/family in the actual Qt caption fixture,
keep the original17px and shipped142 inset negatives, and reserve the shell's
full line room before reducing readable text. Preserve stable panel geometry,
shared action owners and real native pointer readback. A popup captured just
after provider retirement can still show an empty transition; retain it and
verify settled content, rather than accepting only the window rectangle.

**A successful unrelated command is not a completed task.** The actual task
runtime inferred completion from an exit0 command and Git diff despite a later
exit7 and pending required steps. Finished model turns pause for review until an
explicit required-step/evidence contract exists; preserve real results and
concurrent cancellation/failure. A per-app Flatpak font refusal is likewise not
permission to block native KDE appearance or rewrite another app's choices.
Native KConfig failures remain fatal; ancillary discovery stays failed/retryable
after native resume, and completed package receipts retain their own outcome.

**A live browser link is not a declared geometry fixture.** Native Chromium
reported4g/1.45Mbps and correctly opened Balanced68 while a wide-laptop test
expectedSharp80. Keep that refusal; declare capable fast-link inputs and retain
the independent constrained-link68 control without changing production policy.
Node26 removed the transform-types flag: execute every original TypeScript test
with a supported pinned compiler, keeping separate typechecking. A requested
stricter npm audit level must inspect that level; unknown counts stay refused.
Zero metadata cannot clear an explicit npm error, an unexplained command failure
or a contradictory advisory map. Preserve the actual old/fixed refusals, bounded
retry and the default high-severity policy.

**An unchanged tool version is not an unchanged dependency tree.** Native
REA6.7.0 correctly refuses a newer reviewed transitive lock in its old prefix.
Use complete lock-SHA generations, verify before publishing the canonical
launcher, and preserve active old bytes and exact private recovery. Installer
and read-only check share the owned bounded exclusive/shared lease through final
receipt readback; checks create no missing lease or receipts. Unknown/writable
generations, links and backup collisions remain refusals. Reuse Node/JDK/Ghidra;
a normal client restart selects new code, never kill the engineering session or
remove an active generation to manufacture an update.

**A passing PR test is not a clean release runner.** The signed x86 cycle
failed before images because the new pinned tsx runner was installed only after
npm test. Keep one locked install before every controller test and retain
all original tests, typecheck, audit and compiled-bundle byte checks. Preserve
the real missing-module old control and invalid-lock refusal; use a fresh
first-attempt candidate after fixing source, never rerun the failed proof.

**A transient TLS reset is not a package regression.** Canonical43569340198 stops atcurl35 while fetching the exact pinned greeter source; ordinary retries omit35. Keep bounded retry-all-errors and the original digest/signer/archive/package gates. Native curl can also return0 when Retry-After exceeds its budget, leaving an earlier exact archive: require the final HTTP200 before integrity admission. Retain trusted private TLS old35/fixed0, exhausted35/22, wrongSHA/signer and stale-exact-file503 controls. A loopback fixture is not the actual signed package transaction; qualify a new candidate rather than rerunning the failed proof.

**A free model name is not a free request contract.** Actual selected Zen remaps openrouter/free to a billed model. Mira free turns need the existing gateway’s explicit free endpoint and transaction guard before provider remap or agent delegation; an older gateway must404 rather than silently ignore a new header. Preserve zero-price request bodies, same-socket reset, model retry/default fallback and the manual probe’s cost boundary. Unknown provider pricing stays unknown and existing paid choices remain explicit; do not transfer service keys or rewrite another app’s provider. Project-agent policy is not standingroot; fixed administrator operations keep owner cards and Polkit. Companion Talk uses computer/Echo input, not the phone microphone. Preserve HTTPauth/origin/Tailscale boundaries, hidden pairing and actual phone acceptance. Failed token persistence cannot change the live session; QR modules remain black on white under every native palette.

**A printable key is not accepted provider authentication.** Preserve opaque API-key punctuation and distinguish format, text inference and Live setup; direct REST401 and Live auth refusals must stay visible without credential bytes. A first key can lack a voice-model field, while an explicit personal model must survive. Bind both reuse and resumption to the actual saved key/model. PC voice must use its selected/default microphone when Echo is offline; stale Echo events cannot finish that turn. Keep source/mute leases through recorder cleanup and reject ordinary nonzero exits even after all PCM bytes arrive. Native pw-cat1.6.11 finite capture returns1; the existing native parec owner uses an exact byte budget plus intentional stop/reaped0 instead of whitelisting1. Headerless replies require raw playback; received bytes do not prove delivery. Native PCM96k/3s and silent playback do not prove intelligible owner speech or an audible reply. Keep asynchronous audio-device events, explicit-source preservation, muted-output readback and private/signed delivery separate.

**A living gateway is not a configured answering brain.** Native Mira showed
free cloud as answering while both current routes lacked setup. Read the existing
merged configuration owner, distinguish configuration/liveness/latest outcome,
and describe the actual next TextBrain attempt. A saved rejected Gemini key is
tried again; a past cloud answer never changes that executor policy. Keep the
old actual-owner refusal, strict status shapes and existing setup destination.
Source/native review pixels do not establish inference or signed delivery.

**A bus name is not an active clipboard object.** Station pointer review must
verify its actual interface before touching the clipboard, correlate fresh
cursor replies and preserve plain text in a private0600 recovery file. Never
put clipboard text in exception argv or treat an unconfirmed restore as success.
A failed restore keeps its recovery file. Preserve the native missing-object
refusal and the earlier clipboard incident; an unavailable bridge is no input
acceptance. Cache retirement must also protect every nonselected tagged
ancestor independently, not just nodes outside a selected ancestry. Preserve
the retired native-base digest exception; do not call a new tag the old input.

**Writing codec metadata first does not order another socket.** Main42526063620
refuses a restarted H264 frame before NVIDIA composition. A quiet original
native run passes; sending ten packets before stdout metadata reproduces the
loss. Bind the actual codec to each pipeline callback and its packet header,
not mutable requested/global state or a separate stdout announcement. Keep the
32MiB ceiling, per-helper generation, full refusal/backoff and viewer ownership.
Retain native old-routing and withheld/stale H264/JPEG/H264 controls plus real
private encode/transport/decode evidence. The CI run lacks an internal frame
trace; this proves an ordering class, not every earlier loss. Never restart the
owner's live capture/input services to exercise the repair.

**A fixed alpha is not the owner's glass preference.** The actual Launcher
background stayed translucent under Solid. Keep its dense reading floor while
using the shared live material owner; retain native old/fixed Solid/no-blur
controls. A finite entrance must also settle when cancelled while visible.
Scoped source QML in an installed KCM is development integration, not signed
whole-desktop acceptance; preserve native input and original preference owners.

**A configured colour file is not the native popup palette.** Quiet Glass
qualification reads actual Kirigami colours inside Plasma's real popup engine;
the wrong-style control must fail even with the intended Qt colour file. Keep
existing theme IDs, all input negatives, the user's font/motion choices and exact
live-copy recovery. Private native pixels are not signed installation or login.

**A zero exit without a destruction marker is not Qt acceptance.** The actual vendor6.11.2-2 official QTBUG-150769 fixture crashes in removeItemChangeListener/ItemView/ListView teardown. A private Quick-only upstream backport returns0 while QML markers remain absent; retain those refusals. A native QQuickView property read and stdio marker establish old139/fixed0 with exact loaded Quick and unchanged vendor Core/Qml. Keep the vendor payload/DSO matches and normalized-timestamp-only rpm-V refusal separate. Private target compilation is not a complete RPM, signed repair, or proof of every physical screen-removal trigger; preserve authentication and canonical package/image/boot gates.

**A zero-size sysfs EDID is not an empty display identity.** Native V3 reads
256 bytes from each connected display despite stat size0. Read bounded bytes;
retain missing/empty versus failed/changed read confidence. A failed or timed-out
DDC probe must preserve current policy and remain retryable without a success
stamp. Retire only the exact owned drop-in; personal contents, links and untrusted
destinations remain intact. Preserve native old/fixed signatures and false-success
controls. The existing post-login/daily timer is not immediate hotplug acceptance,
and a valid unsupported result is not proof of a universal driver limitation.
A virtual connector still has an EDID: prove every connected output's native
virtual GPU owner before skipping a physical DDC bus. Mixed or unknown drivers
must keep the probe. Native ddcutil can return0 plus no displays and bus errors;
retain bounded stderr as unknown and reap the private process group on refusal.

**A newer vendor Qt release can preserve an older crash.** Signed6.11.2-3 adds
QuickPixmapReader teardown repair while native itemview teardown still SIGSEGVs.
Keep both independent upstream fixes, exact signed source/spec/archive readback,
consistent native transaction inputs and the original crash/executed-marker
controls. A multilib SDK conflict is not permission to force DNF or loosen RPM
admission; qualify the actual composed base and architecture-specific packages.

**A native Light palette cannot recolour a fixed dark canvas.** Mira's original
Theme, shader, rail, page overlays and code blocks own separate fills. Bridge
reading surfaces to QApplication/KDE and the existing material/motion owner;
keep expressive face colours and explicit syntax-code ink paired with their own
background. Bare offscreen Qt can report a generic palette/font: require the
actual KDE style/loaded source and retain that wrong-owner control. A private
app copy and source route test are not signed delivery or answering AI.
Basic controls can cache the font and keep Kirigami Units at200: select the
existing native engine theme and listen to QApplication fontChanged, then test
the actual Main with global off/on/off. A fixed64px page header can overlap its
body after a personal font change; retain that native old/fixed geometry control.
A published material marker skips the startup Settings reader: preserve the
actual no-publisher image warning, use QtCore.Settings URL location, and test
encoded native paths plus unchanged config bytes without relaxing smoke logs.

**A void brightness setter is not measured success.** Re-read every targeted
native display within one shared deadline, keeping stale/removed/malformed/range
failures and native quantization. PowerDevil can publish before asynchronous
hardware completion; provider confirmation is not a physical luminance ACK.
Keep local image builds bounded and ordinary command failures intact; a build
envelope does not prove the cause of an earlier mixed-workload OOM.

**A Latin prompt does not reserve Arabic line room.** Current native Plymouth
paints Arabic unlock text into password bullets at360/480px heights despite a
clean English control. Position the password row after the actual text image's
height, bound both rows by the screen and retain native old/fixed ink masks.
Preserve normal artwork bytes, prompt redraw, masking and finite handoff. A
private renderer with exact libraries/fonts is not an encrypted cold boot.

**A loaded dictionary is not a shown suggestion.** plasma-keyboard 6.8.3 always
sets ImhNoPredictiveText, so Qt Virtual Keyboard's Hunspell list never appears;
the MoOS Touch Bar replaces typed letters with InputContext.commit ranges instead
of re-enabling pre-edit. A key event carrying text is committed once per keysym
there: send emoji as one commit (a key-click ❤️ arrived twice). Qt VKB searches
styles over import paths in reverse, so QML_IMPORT_PATH cannot override the
Breeze style; a live copy binds the seam files in its own namespace, and KWin
applies an InputMethod change only with `kwriteconfig6 --notify`. A grid laid
out before its sheet has a height can create every delegate: load the emoji grid
only while shown. The build's offscreen seam probe never creates the keyboard
background, so `test_moos_keyboard_touchbar.py` is the bar's own native gate.
KWin's tablet mode follows the cover switch, which cannot see a USB or Bluetooth
keyboard, and VirtualKeyboardMode can change at runtime without a kwinrc key:
read both live before blaming the panel. The owner wants no panel at all beside a
physical keyboard (moos-keyboard-policy), not a desktop-posture strip.

**A local image build reads the working tree while it runs.** Buildah copies
each `COPY` source when that step executes: editing the module after the build
started gave one image a newer TouchBar and an older test, and its native gate
failed on a mutant anchor that no longer existed. Build a qualification image
from a detached `git worktree` at the commit being qualified, keep editing
elsewhere, and name the image by that commit.

**A signed review module is not trusted kernel delivery.** Native7.3.3 old/fixed
SMOCF05 transports compile from exact publisher-signed SRPM/devel inputs; the
fixed module adds only its ACPI match. Preserve RPM signatures, source/header
hashes, native alias/ABI/dependency readback and actual changed-content/wrong-key
PKCS#7 refusals. A bounded altered signature length can parse successfully;
cryptographic content verification must still refuse it. Review-only keys are
never enrolled or shipped. Keep stock signed kernel/recovery and require actual
production module trust/package/image/probe/rotation acceptance. The owner's
later sensor-repair condition holds the host stage/reboot waiter independently
of ongoing release builds; no generic successful image clears that condition.

**A packaged module is not an enrolled module key.** Exact7.3.3 SMOCF05 RPM admission preserves vendor vmlinuz/core/transport bytes and checks the actual packaged PKCS#7 content, RPM metadata/dependencies, full license, depmod resolution, native tamper refusal and private vendor recovery. Strip before signing/compression. The RPM header is unsigned; complete pinned RPM bytes, dedicated pinned module signature and final OS cosign are distinct authorities. Native MOK/keyring/probe and real rotation remain required; never disable enforcement or publish a private key.

**A maximized Electron frame is not a painted client.** Native Oracle Code1.145.2 at75% paints only part of its full frame; forced device scale1 retains the failure. Preserve that control and the100%/X11/native fractional-feature-disabled positives. Owner phone feedback rejected extra UI enlargement despite full painting: fix buffer bounds separately from UI density, and do not increase zoom/fonts merely because the viewer is a phone. Carry a qualified per-app workaround through its existing CLI and Store launchers, preserving the owner's output scale and exact recovery; a local launch flag is not a signed OS repair. Retire it only after the current vendor app passes the same native scale, bounds and input journey. Match actual app identity before accepting a capture: a newly appearing GIMP unresponsive dialog was wrongly labelled Krita, and a foreground Krita obscured LibreOffice. Keep those refusals, settled exact-app retakes and native first-run consent separate from functional and phone acceptance. Run display probes on the actual session, retain a sandboxed Qt abort as a diagnostic failure, and never erase it to make a postcheck green.

**A KWin script window is a pointer surface, not a keyboard one.** KWin 6.8's
InternalWindow::acceptsFocus() and wantsInput() return false, so key handlers in a
declarative script never fire; use global shortcuts (ShortcutHandler) for the keyboard
path. The declarative wrapper has no `Workspace.windowList()` (use `Workspace.windows`),
a PlasmaCore.Dialog's default property takes Items only (a Timer child fails to load),
QtQuick windows with BypassWindowManagerHint never show, and KWin's shared QML engine
keeps a script's first compiled QML until KWin restarts: reloading the script by the
same path tests old bytes. Preserve `scripts/review/nasaq-native.py` (private KWin,
real clients, private EIS pointer) and its memory-off negative. KWin also refuses a
second script with an already-loaded name without returning an error: number helper
scripts, or a repeated activation silently does nothing. A scripted effect's
`effect.readConfig` answers only keys declared in its `contents/config/main.xml`; a
kwinrc key alone reads as the default. KWin re-centres a window that resizes itself,
so "the top-left stayed" does not identify a program's own resize
(`scripts/review/glide-native.py`). Keep crash-prone private compositors on short
`/tmp` socket paths with a one-byte core limit: a long path broke the private bus, the
compositor crashed, and earlier test crashes had left 16 crash-reporter launchers
(860 MiB) in the owner's session.

## Where the rest of the knowledge is

**A wallet switch must control both native providers.** User Settings explicitly
owns opt-in/out through `moos-control`; fresh profiles remain off and PAM stays
separate. Persist and lock unlocked collections before terminating only pinned,
same-user KDE providers, and wait for their actual exit. Keep encrypted files,
unknown providers and concurrent preference edits intact. Preserve real private
on/off, failed activation/save, malformed status and migration controls. A
source KCM preview with scoped helper mounts is not signed installed delivery.

**A downloaded collection is not a wallpaper package.** Native KNewStuff can install a flat image archive then fail its Use command on a wildcard folder. Keep the actual old refusal; use the native picker and bounded raster admission, then delegate to the original appearance owner. Preserve the native provider/version/warning/install bytes and registry identity, Kiosk restrictions, edited/link-cache refusals and cancellation without mutation. A QWidget KCM needs an embedded ApplicationItem/PageRow for native detail pages; its offscreen Window is not a dialog parent. Compile child types before accepting the root ready marker and retain the broken-child negative.

**A personal colour choice is not a complete global look.** The actual V3 selected Light colours while power retained its dark Plasma style. The native lock/power consumers may read only their own UID's bounded appearance through the existing adapter; this never changes the desktop style or permits an ordinary account to choose another user. Keep actual loaded-library paths, normal power prompt/Cancel and lock testing-client pixels distinct from authentication or signed installation. KWin stores Aurorae names with `__aurorae__svg__`; normalise that native prefix before checking the installed package. Validate personal components and native automatic targets rather than marking a missing package healthy. Native saved names may contain spaces/quotes: serialize receipts as JSON, and keep the executed old-format and invalid-component controls.

**A visible primary button does not prove the whole welcome page fits.** The actual640×480 live ISO accepts Begin by pointer/keyboard while its installer action stays below the viewport and cannot be wheel-recovered. Preserve those contrary input controls; require the original actions and actual caption ink to scroll/focus into view on the native host. A private virtual pilot is not physical touch, the rest of the wizard or a signed installation. Native client controls later passed while the title frame pushed content beyond the output: preserve those contrary controls, reserve actual opening room and inspect the natural window with its decoration, not only a client-sized grab.

**A legacy theme file is not the native power destination.** Plasma6.8.1 loads
shell `LogoutControls.qml`, leaving a polished look-and-feel `Logout.qml` unused.
Keep its actual shell root, timer module, shared output owner and C++ signals;
scope the adapter to reviewed upstream bytes and execute the real greeter with
a broken-type negative. QtCore Settings reads `location`, not `fileName`: the
latter rendered fallback Graphite while reporting QML errors. Require actual
selected-look/image readback and unchanged config bytes. A windowed Cancel/exit0
does not establish shutdown, reboot, cold login or signed installation.
The lock probe constructs its own environment: caller QML_IMPORT_PATH is not
source acceptance. Require the actual loaded module path and matching pixels.
The standalone login test also reproduces a qrc LoginState warning with the
installed module and matched style/icons; retain it and its gray scene without
patching authentication or accepting it as the complete login composition.

**An installed new binary does not change a pinned launcher.** The V3's native
Code1.142.0 and OpenCode2.0.32 coexist with Flatpak1.139.1/1.18.8. The actual
running editor and exported desktop IDs still select the older installation.
Audit desktop-file Exec, actual processes, versions, pins and Store ownership
before claiming an app update or retiring a duplicate. Do not close the active
engineering session or delete its account data to make the inventory look clean.

**A valid font inventory is not a rendered editor.** On the actual V3, host
font enumeration found935 existing paths while native Code aborted and OpenCode
lost its labels. Process-specific cache homes restored both actual windows and
Code's registered URI journey. Keep exact original entries, app/URI cache parity
and security prompts; do not purge global fonts or identify a cache writer from
mixed formats alone. Valid Code/Antigravity PNG paths also painted as text-file
icons in the real launcher while standalone Qt rendered them correctly. Named
hicolor registration of the exact publisher bytes repairs the actual surface;
this does not establish the Plasma loader's cause. Keep app/URI icon parity.
A local launcher environment and icon registration must survive its canonical
installer update before claiming durable application integration. A MoOS-prefixed icon name is not proof of
OS ownership: the native old theme migration erased registered Antigravity/Code
publisher icons. Keep exact shipped hicolor shadows recoverable, preserve names
without an image counterpart and retain the actual old/fixed control plus native
launcher pixels. A fresh finder path or same-theme refresh did not update the
already-running popup; scoped shell reload did, preserving other native owners. Two applies can share one UTC second: native17fb overwrote the first recovery file despite green CI. Reserve a unique private destination only when a known shadow exists, retain both file/package versions, and stop the real caller when recovery storage is refused. Keep the old/mutant controls and never promote the refused candidate.

**A healthy app update does not authorize full installation repair.** Actual
Flatpak1.18.4 repair erases `.removed` recursively. The live daily updater did
this immediately after replacing the SDK, leaving running Code processes with
an empty mounted `/usr` and failed child launches. Keep repair an explicit
maintenance operation. Preserve signed updates, one full-object retry, Store
locking/opt-out, final failure reporting and both installation scopes; prove the
old successful-but-destructive control loses its runtime while the fixed paths
retain it. Source controls complement the actual updater/namespace evidence.

**A service condition does not reserve a unique D-Bus name.** Disabled Mawj still collided with the desktop portal during plasmalogin unit loading. Keep the alias scoped to the login account, its enrollment gate intact and normal desktop activation unchanged. Test both request orders with the offline probe outside the vendor directory.

**A running PowerDevil can coexist with discarded login jobs.** On V3 1239 the user manager discarded two DrKonqi jobs. Check simultaneous default and Plasma startup. Keep headless Mo AI independent of the graphical target and retain the crash path's vendor watch and shutdown edges. A personal AC setting can mask a missing image default. Verify both private KConfig and the panel battery route separately.

**A successful unit verifier may discard the service you meant to start.** On
the actual1090 desktop, vendor Baloo's After=graphical-session.target and the
workspace target's implicit After=Baloo formed a cycle; systemd-analyze returned0
while deleting Baloo's startup job. An empty After= in a drop-in cannot clear
inherited ordering dependencies. Require the native old/fixed job diagnostic,
the complete installed graph and a real index journey. A scoped explicit
dependency correction must retain the service's native basic/D-Bus/shutdown
edges, index, idle behavior and resource policy; never disable dependencies
globally. Keep the separate observed DrKonqi timer cycle and greeter core as
failures until their own corrections and cold acceptance are proven.

- **`docs/DEVELOPMENT_PLAN.md`** — the only product plan: architecture,
  measured baseline, ordered tasks, exit evidence and current external sources.
  Runtime evidence outranks plans; never treat a local override or local image
  as a signed OS release.

- **`artwork/MOOS_UI2_DESIGN.md`** — the current Liquid Glass visual contract.
  Visual evidence belongs in a task/CI artifact; generated fixtures remain in
  the tree only when a test or runtime consumer needs them.

- **`docs/AGENT_GUIDE.md`** — the map this file is not: which files can break
  boot vs only the desktop, the five desktop mechanisms that have each cost a
  session (plasmashell overwriting your config edits, the tray's three lists,
  why a disappearing applet must be a tray item, why OSTree's frozen mtimes make
  `THEME_REV` mandatory, and the motion gate that floors at 1), how a change
  reaches all four editions and how to actually see the desktop. Open tasks
  belong only to `docs/DEVELOPMENT_PLAN.md`.
- **`PROJECT_STATE.md`** — concise current terrain and evidence only. Git owns history.
- **`docs/MCP.md`** — the four MCP servers every agent here gets (structured
  reasoning, version-current library docs, a real headless Chrome for the Mo Remote
  PWA and SVG review, and image generation), what each is *for*, which credentials
  are needed, and the one command that sets them up: `just mcp-setup`. It also lists
  the servers that were considered and **rejected**, so nobody re-adds them.

## The one fact that changes how you work

**This physical PC is the dedicated MoOS development station.** `main` builds
signed candidates; the boot-proof promotion workflows control production tags.
The physical NVIDIA station follows the signed NVIDIA release; the Oracle A1
station follows signed ARM. Identify the current host before acting. A broken promoted
image can stop this workstation from booting and interrupt development itself.

This has already happened once. It is the reason for most of the guards you will find in
`build_files/build.sh`, and why they are written to **fail the build loudly** rather than warn.

Do not remove a guard because it is inconvenient. If a guard fires, it is telling you the truth.

## What is actually true about this system

| | |
|---|---|
| Base | Fedora Atomic (bootc/OSTree) + KDE Plasma 6, from `ghcr.io/ublue-os/kinoite-main:44` |
| Editions | `moos`, `moos-nvidia` and `moos-cloud` share the x86 base; `moos-arm` uses the native ARM base and common MoOS overlay |
| Update path | `moai-do update` → resolves and stages a signed immutable digest; applies on reboot and keeps the previous deployment for rollback |
| Signing | every image is cosign-signed; the installed system **enforces** the signature |
| ISO | built in CI by `build-iso.yml` (Titanoboa), published as a workflow artifact |
| Identity | MoOS only, in the **MoOS UI — Liquid Glass** design language, on every user-visible surface — see `verify_image_experience.py` |

## The rules that are enforced by the build

These are not conventions, they are gates. The image build fails if you break them.

- **The initramfs must be able to boot.** `build.sh` proves the `ostree` dracut module is
  present. Without it an installed system drops to an emergency shell.
- **An NVIDIA image must contain a working NVIDIA driver.** The kmod must be built for the
  image's exact kernel, and the module must be *inside the initramfs* — verified by reading the
  initramfs, not by trusting dracut's log. A kmod/kernel mismatch, or a driver that is not
  force-loaded early, is a black screen.
- **The identity must not regress.** `verify_image_experience.py` fails the build if a
  user-visible MoOS surface reverts to another distribution's branding.
- **Every shipped QML app must actually load.** A syntax check is not enough; the build starts
  each app and fails if it exits early.
- **Qt WebEngine must have Arabic and English spell-check dictionaries.** The RPM scriptlet's
  converter invocation still fails silently in a build container, so `build.sh` converts the
  Hunspell inputs explicitly and fails unless both `en_US.bdic` and an Arabic `.bdic` exist.
- **Remote control must ship the PipeWire path.** If `mo-remote-portal.py` is missing or is not
  the PipeWire one, the build fails — the old screenshot-per-frame path was ~1 fps.
- **The agent contract must not leak a key or lose a guard rail.** `.mcp.json` and
  `.claude/settings.json` are committed so every agent inherits the same tools and the same
  limits. `tests/test_mcp_config.py` fails the build if a credential is written as a literal
  instead of `${VAR}`, if a server is listed in one file but not the other, or if one of the
  pinned `deny` rules — force-push, host `rpm-ostree`/`bootc`, reading `cosign.key` — has been
  removed. Your own keys go in `.claude/settings.local.json`, which is gitignored. See
  `docs/MCP.md`.

## A green build proves nothing about what the user sees

**A compiled source tree can be missing from a PR's path filter.** Remote-only
PR282 ran repository, controller and native ARM checks, but never started the
x86 image gate: `moremote/**` was absent. Preserve that live omission and the
four executed old-workflow input failures. Both architectures must cover the
actual agent, Python helper, recovery tests and controller lock; retain the
unsigned workflow's existing no-publish constraints. A manual gate on the exact
frozen source qualifies that source, not the missing future PR trigger.

**A centred title alignment is not a centred caption.** Aurorae v2 centres
the caption between the two button groups, never in the window: with XIA on one
side every MoOS frame sat 36.5 (UI2) or 68 (Bloom) logical px off centre, both
directions, while the theme rc claimed balance. Bloom's 140 px title borders
also left a 388 px dialog with no caption. Keep the one disabled KDecoration
spacer opposite the actions, sized by each theme's ExplicitButtonSpacer to its
action group; keep `tests/test_window_caption_centring.py` and measure frame
changes with `scripts/review/window-frames-native.py` (private KWin, never the
owner's), whose detector must also refuse the old captures. Virtual KWin6.8
refuses QPainter composition and crashed on screenshot; use O2 with no core.

**A mirrored overlay is not a mirrored page.** In Arabic, Electron's Window Controls
Overlay draws ChatGPT's buttons at the left and reports that side correctly, but its
RTL page reserves the opposite side: its drag region turned every press into a window
move (owner and private X11/Wayland controls; English passes). Keep those controls.
Carry `--force-ui-direction=ltr` only through the vendor launcher allowlist and its
no-download refresh; never admit sandbox/platform switches, patch vendor bytes or move
KWin's buttons. A KWin-framed window does not qualify a client-drawn caption: read back
the target's active state and geometry before every click, and keep its covered page
controls reachable. VS Code's HTML `controlsStyle: custom` avoids the overlay entirely.

**A light colour scheme is not a complete light Plasma theme.** The native
launcher fixture selected Light colours while inheriting Aurora's dark Plasma
Style and icons. Its white labels/icons were real pixels of a mixed fixture,
not proof that the product's matched Light defaults were broken. Read the
selected Global Theme's actual colour, Plasma Style and icon defaults into the
private config together; retain their identity/hash in each native receipt.
Keep original mixed frames and input/geometry controls. Never change the owner
theme or product palette to repair a private fixture, or infer physical input
or whole-shell acceptance from its native virtual output.

**A stopped Store job does not make its target application idle.** Native private
cwd/mmap children remained alive while App Drop remove returned true and deleted
their resource/receipt. Reuse the existing bounded process-reference guard before
any removal mutation, preserving tree/launcher/receipt/menu when use is observed
or inventory is unavailable. Keep native cwd/exe/argv/maps old-failing/fixed
controls, normal-exit recovery and localized failed jobs for catalogue/indexed/
file routes. This snapshot is not a lifetime lease or a new guarantee to retain
arbitrary personal files inside a normally removed installation directory.

**An isolated extractor does not sandbox an installed app.** App Drop's native
generated launcher reads a private synthetic Documents file while its old engine
resolver reports sandboxed and selects Flatpak for an AppImage. Keep the actual
file adapter and running-app permissions truthful; preserve extraction isolation,
existing full-access consent and Store labels. A different format's installed
adapter must not make this file ready. This does not qualify all portal journeys.

**Android readiness is not an application window journey.** The official
20260927 images reached boot-completed and both desktop properties on the V3,
yet a real calculator surface disappeared while its process remained alive,
and a later resize painted an incomplete frame. Preserve the actual window
IDs, rendered frames and bounded logs before recovery. Require visible content,
input, switching, resize and close/reopen separately; a successful launch CLI,
RUNNING container or property readback does not establish those results. Match
upstream source fixes to the actual image/binary and architecture before any
scoped repair. Do not downgrade an entire vendor image, patch an unknown binary
or disable isolation merely because a similar issue reports success elsewhere.
Native task roots can retain global bounds with transparent pixels outside their
app subsurfaces. Check alpha and full-desktop composition before diagnosing black
paint or changing geometry; resizing that root may change the global display.

**A Java dialog can paint while its main frame is blank.** Native Ghidra with Java25 showed tips over an empty main frame on Wayland. Preserve the old/fixed/restored GUI captures and inspect current OpenJDK XWM: its non-reparenting switch tests presence, not a truth value. Scope that setting to the GUI launcher, carry the host session decision across Toolbx and preserve caller values/X11 behavior. Require actual canonical project/program/decompiler/normal-close and environment/argument controls; a version string, headless decompile or first dialog is not GUI acceptance. Never change global Java/WM state, install another JDK or infer a cold new-OS result from1078.

**An unpatched advisory in a build-only package still blocks release.** GHSA-fc5q-39xc-vjpf covers every picomatch release; Vite8 and the vite-plugin-pwa/Workbox build chain require it, so the unchanged high audit refused every signed x86 build although the shipped bundle contains only React. Do not narrow the audit to production dependencies, vendor an unreviewed fork or rerun the refused build. The controller now uses the same engines Vite8 drove (locked rolldown/oxc and lightningcss) plus the Workbox runtime modules bundled into one sw.js; the lock carries no glob matcher. Keep CSS/manifest/precache revisions equal to the old output, the pre-login asset-name refusal, the identical repeat build, browser journeys and a real old-Workbox-to-new upgrade with its no-skipWaiting negative. A browser fixture is not owner phone acceptance.

**A KDE GTK bridge can paint empty buttons over every GTK3 app.** On the V3, Plasma's window-decorations-gtk-module loaded gtkconfig's window_decorations.css after the user gtk.css, and gtkconfig cannot paint QML Aurorae frames: all 24 caption images were empty SVGs, so GTK3 buttons drew zero pixels while their widgets existed and responded. A gtk.css rule at the user priority cannot win; measure drawn pixels, not widget presence. Fill only those 24 bridge names with generated MoOS frame states, leave other frames to gtkconfig, keep personal gtk.css lines, and retain the empty-image and priority-800/801 controls.

**A dependency-only update can change shipped JavaScript.** The Oct21 signed cycle correctly refused Vite8.2.0 at the high-audit gate before image composition. Preserve that refusal, audit the exact old/new locks and retain the existing Dependabot ancestry. Rebuild and commit the generated controller asset/index/service-worker together, then require an identical second build, the unchanged freshness gate and isolated browser input journeys. Run the unchanged suite with its supported existing Node22; Node26 removed its experimental transform flag. Never remove tests, waive the audit or count an uncommitted derived bundle as qualified source.

**A current base and a local mirror need not reproduce CI's transaction.** Oct20's local mirror kept systemd259.9 while CI installed259.10; its upgrade scriptlet ran tmpfiles and materialized rpm-ostree's native `/var/lib/selinux -> ../../etc/selinux` rule. Changing bootc alone did not reproduce it. Reproduce the actual vendor rule before correcting the compose finalizer. Require the exact root-owned alias, immutable tmpfiles authority, direct configured store, real module inputs and matching boot policy; unlink only that alias after every cleanup preflight. Never relax `owned_path`, follow/rmtree a policy link, or treat unknown links as empty state. Keep the old-source native refusal and all policy/authority/owner/mount negatives.

**A vendor runtime alias still fails an empty-image contract.** The fresh8ae build passed the SELinux correction, then refused D-Bus's machine-id alias. Preflight only the exact native root-owned link and creator, preserve a pristine image identity, unlink only that alias, and let the unchanged general state gate run. Never accept arbitrary /var links or remove a regular machine-id. Recovery helpers also need their actual ctx mount: a native missing-context negative exited2, not the harness's guessed1. Keep the raw failure and verify both binding availability and absence after the build step.

**The bare ARM input is a different pristine shape.** Published bootc carries native0775 empty package scaffolds and a var/run alias; prove their exact emptiness/authority before canonicalizing, never accept arbitrary preexisting var data. A systemd259.10 upgrade also moves the provision recipe to/root: accept only its full reviewed file under the already-proven canonical root alias, keeping even empty authorized_keys protected. Native rpm-state creator0664 needs its own exact100-byte/hash exception, not relaxed x86 authority checks. Two known generated NSS inputs also arrive0664; restrict only their exact reviewed bodies to root-only write before the unchanged reader, retaining every account byte. Keep the earlier refusals, actual same-object before/after native package probe, explicit helper COPY/removal and production base readback; qemu userspace is not native boot.

**A point release is still a different vendor source.** Oct20's live repository moved to6.8.1 while d57 was building; the exact6.8.0 guard correctly stopped it. Verify signed historical/current RPMs when live metadata omits the old release, compare all seams, load the real new greeter with a broken-type negative before recording a new narrow set, and re-review vendor helper/daemon changes. The unchanged fingerprint patch still produces a different prepared main.cpp because upstream adds its null-geometry guard. Preserve that guard and exact new backend aggregate; an old physical binary hash is historical evidence, never acceptance of the new binary.

**An alias target can expose the rest of a native package transaction.** The9a full image correctly refused a populated machine-id; systemd259.10 had created identity/seed/catalogue and global tmpfiles scaffolds before SDK stages. Require a pristine empty identity and empty /var input before dnf, retain that in-memory transaction, preflight every reviewed native runtime record/authority, recompute catalogue bytes, and restore only the identity observed empty in that transaction. Never truncate an installed/preexisting identity, accept arbitrary empty directories, or widen the final state gate. Keep multimedia caches on build tmpfs. An already-composed fixture also carries the canary HPLIP recipe: preserve its repeated-authority refusal and reconstruct that exact private fixture input instead of weakening the guard. Native global tmpfiles73 from dangling bootc home aliases is not command success, even though the RPM script ignores it.

**A failed empty-home cleanup may predate dracut.** ARM's systemd upgrade materialized native Konflux/provision tmpfiles scaffolds, then the later rmdir failed. Reproduce the vendor prefix and inventory before generation. Retire only exact empty owned entries after all authority/type/mode/mount checks; even empty authorized_keys is protected unknown state. The published Konflux authority is root:root0664: that one input requires its full reviewed hash, never a generic writable-file exception. Preserve both runtime authorities and the original unknown-state refusal. ARM userspace under qemu with real dracut is package evidence, not a native boot.

**A retry can arrive before the first delivery is consumed.** A one-second
job-presence resignal was consumed inside the same delayed/blind interval as
the original event. Quiet reruns passed; a real Qt consumer deliberately delayed
1.1s proved the old loss. Use one finite three-event recovery worker per directory,
not an idle poll; preserve end ages, coalescing, retired directories and the
late-consumer old-source negative. This proves the measured timing class, not
that every earlier intermittent startup failure had the same cause.

**A detached process is still in its parent's cgroup.** Android sessions started
with `setsid` inside a Store job die when that job's unit ends. Keep one on-demand
user unit, with no idle autostart, and tie it to graphical logout. The private
native old/fixed lifetime probe must observe both survival after the job and
termination after its fake graphical target stops; never stop the owner's
actual session to test this. Mo AI's post-install Flatpak branch also needs
`moai-open --app`: fixing the Store spawn alone leaves its separate setsid
path vulnerable. Require a parent-job old/fixed lifetime control and propagate
manager refusal or a missing helper. Handoff fixtures must provide their own
recording launcher; an installed workstation helper can hide a missing CI dependency. A transient startup reply is not readiness.

**Basic controls can disconnect an app from Plasma's motion policy.** Kirigami
selects a platform plugin using the controls style; Basic fell back to generic
200ms Units even with animations disabled. The shared QML host selects the KDE
platform plugin before loading. Both image builds execute the actual binary
with private Basic-style probes at factors0/.5; require1/100ms and a marker,
not an empty successful process. Keep the old-host negative control.

**A fresh HOME still inherits the image's defaults.** With the actual KDE
platform restored, the full motion fixture read the image's factor0.5 and
correctly got100ms; its unscaled200ms assertion failed on both architectures.
The fixture's private config must explicitly select factor1 and isolate
XDG_CONFIG_DIRS. Never change the shipped speed or bypass KDE to make that
fixture pass. Preserve the real old-harness100ms failure, full interaction
positive and a broken reduced-motion negative.

**A file update need not add a package.** APK before/after package-set differences
miss already-installed updates. Install an owned, validated disk snapshot,
verify that package and readable installed bytes, then publish its receipt.
Silent refusal must leave the prior receipt unchanged; preserve the source-file
replacement and malformed/symlink negative controls.

**An Android property cannot be set before Android is ready.** The old setup
set desktop-window properties while the session was stopped; upstream logged
the refusal and returned success, then MoOS printed ready and opened a separate
phone desktop. Wait for the actual boot property, apply and read both desktop
properties, restart once only when changed, and read them back after that boot.
Keep confirmation and the existing-session restart notice. Correct sessions
need no writes/restart; silent setters, failed readbacks and restarts must never
print ready. Isolated stateful controls are not physical Android acceptance.


**A development profile has its own runtime contract.** A current OpenCode SDK failed on Node22 at `await using`; native Node26 imports pass. Do not equate npm installation, an extension list or MCP configuration with a working SDK/browser. A missing helper inside an `if` also returned a false-green Flutter harness: record individual command exits and check the actual ELF. Keep user SDKs separate from the immutable OS and pinned Mo AI adapter; native app onboarding/wallet/provider authentication remain separate acceptance.

**A config file does not override every key.** V3's user kxkbrc contained only Model; KConfig inherited LayoutList correctly and native KWin agreed. Preserve that owner file. The post-update check must distinguish an absent LayoutList from an explicit empty one, verify the effective inherited value, and still reject real conflicts. A56/0 check does not erase the separately captured greeter screenRemoved SIGSEGV or the crash-report units it historically filters.

**A PAM match does not prove that the reader starts without submission.** Native
PLM begins authentication on form submit. Its first automatic-start review also
looked healthy in mock mode while a real QQuickView hit `window.screen` undefined
and the scan expired before the owner saw it. Exercise the exact reveal with a
real QQuickView and retain the original-property negative. Record actual PAM
grantors and owner observations separately: reader startup, fingerprint match,
password-only fallback and cold login are distinct proofs. A functional native
frontend correction must use the exact verified vendor SRPM, retain backend/
helper/daemon sources and refuse input drift; never bury it in a visual seam or
count a one-boot /run override as signed delivery. Synthetic PAM module results
prove ordering, not that the real greeter forwarded a typed password.

**A language check can print errors and exit0.** Native gopls reports the intentional string-to-int error with success status; inspect diagnostics, and require a real debugger breakpoint/value read separately. A direct watcher create/unsubscribe control missed Antigravity IDE's exit bug: live subscriptions reproduce2.5.1 double-free; official2.6.0 passes the same control and3private native close/reopen cycles with60actual events. Verify the loaded addon and child exit, preserve the original bundle backup, and keep authenticated/editor/endurance acceptance separate. An incomplete historical core does not explain every renderer/zygote signal.

**The last success line is not the process exit.** An editor exec ended143
after the final catalogue gate printed success. Its termination cause remains
unproven. Preserve that result; a native parent must save the command's exit,
source/tree and log hash independently before calling the full gate green.

**A BUILD marker does not describe its compiler.** Remote PR261's marker-only
check passed while its new locked Vite build changed the shipped JavaScript.
Keep the full locked-build comparison in the PR fast workflow as well as main.
Preserve the native old-compiler exact reproduction, repeat-build equality and
old-bundle1/new-bundle0 controls; a marker pass is not bundle reproducibility.

**A workstation's Qt is not a generic CI dependency.** The Island input fixture
initially failed13 probes on the Ubuntu source runner because PySide6 was absent.
Both image builders now require the same real Qt input proof against installed
`/usr` bytes; missing PySide6 must fail there. Source-only runners explicitly
report the unavailable native probes. Preserve all12 cases and the executed
old-source negative; no empty/skipped image probe is acceptance.

**A complete theme needs its actual image path and native icon alias.** Bloom's original PNG cannot satisfy a4K JPEG assumption in the profile loader, shell resolver or finished-image gate. Preserve every legacy4K contract; qualify new native packages explicitly and run the actual QJSEngine plus image decoder, including the old resolver negative. A genericQIcon(folder) passing does not prove KIO directory icons: retain the inode-directory alias and rendered file-manager evidence. Native button bounds also need real margin clicks; visible circles and config readback alone do not prove touch targets or a complete desktop.

**A screenshot's filename does not establish its phase.** ISO 38807911559
saved `installed-login.ppm` only after PAM accepted the password and logind
opened the session. It caught the empty handoff background and correctly failed
the visual gate, although the earlier password-card frame, ten apps and second
boot were healthy. Preserve the actual pre-authentication attempt frame before
typing; never recapture that alias after login or lower the visual thresholds.

**A PNG can be the empty X server after its greeter exited.** Stable Plasma 6.8
removed the logout greeter's theme/mode switches; the review harness still
reported a black screenshot as rendered. Read the actual binary's help, refuse
unsupported modes, require the surface process to survive every capture, and
size its testing window before scaled input. A private review bus must omit
service directories/systemd activation: otherwise desktop portal crashes outlive
the test display and enter the host coredump journal. Keep the dead-surface negative
(nonzero, no PNG). An isolated login test lacks PAM/power backends and is never
ordinary login, Wayland compositing or installed acceptance evidence.

**A valid archive can close its consumer before its producer is finished.**
The pinned Plymouth SRPM has 8,836 zero bytes after its newc trailer. Native
ARM extraction reproduced rpm2cpio SIGPIPE (-13) with cpio succeeding and all
27 files intact. Finish/check rpm2cpio into a private build-stage archive before
cpio reads it. Keep the padded-stream negative and producer/corrupt-archive/
consumer failure controls; never suppress a pipeline status or weaken the
source digest, vendor patches, native library or final-initramfs proofs.

**A returned proxy call does not transfer ownership to garbage collection.**
Mo AI's relay now closes the upstream response after success, truncation, failed
headers, a departing client, explicit/authentication refusal or an automatic
free-candidate retry. Keep the private socket-backed HTTP controls and
retained-response negative: the far end must see FIN/reset. This proves release
after the relay returns, not cancellation of a provider stalled before data.
Remote TCP connections can be status/control requests; they do not prove decoded
frames or CPU cost. Include the separate capture scope in accounting and never
recommend stopping the Oracle owner's only monitor as a diagnostic repair.

Everything in this section shipped while every gate passed.

**An unreadable build listing does not prove that no build exists.**
The release coordinator encountered HTTP 500 after a successful workflow
dispatch. Record that run ID before reading metadata, and retry only bounded
read commands. A failed listing must stop the cycle, never become an empty
result that dispatches another candidate. Keep the executable old/fixed controls,
the wrong-revision refusal and the prohibition on retrying workflow mutations.

**The identity gate ran before `set -e` and its failure was ignored.** It was the second line of
`build.sh`; `set -euxo pipefail` is the tenth. A build in this repo printed
`MoOS image-experience gate failed` and went on to `Successfully tagged`. It also ran before
build.sh did any work, so it could only see what `COPY` had put in place. The gate that exists
to keep another distribution's branding away from the user had never stopped anything. It runs
last now. If you add a gate, make sure it runs where it can actually fail the build.

**Gate the system that exists, not the one you remember.** Fedora Kinoite 44 replaced SDDM with
`plasma-login-manager` — `sddm` is not installed at all. MoOS was still shipping a full SDDM
theme and an SDDM config, and the gate asserted `Current=moos-nova` in that config and *passed*,
while the real login screen showed Plasma's default wallpaper. A green check on a file nobody
reads is worse than no check: it buys false confidence. The gate now resolves
`display-manager.service` and asserts on whatever it actually points at.

**The first screen was another desktop's.** `plasma-setup.service` runs
`Before=display-manager.service` and holds the screen, so a fresh install greeted the user with
"Welcome to Plasma Desktop". Hiding the plasma-welcome *app* did nothing — the *service* draws
the wizard.

**Plymouth needs `rhgb` on the kernel command line, or it draws nothing.** The image set no
kargs at all, so the MoOS splash appeared only if the installer happened to add them.

**Repoint configs before deleting what they point at.** Removing Fedora's look-and-feel packages
without first fixing the kde-settings profile that named them would leave Plasma silently
falling back to Breeze. This was written as a warning and then came true anyway — see below,
because the config that still named Fedora was not one this repo ships.

**A theme this image ships is not a theme the user gets.** Four separate surfaces of the retired Nova generation were
shipped, gated green, and never once reached the desktop. Every one of them lost to a config
that outranks `/etc/xdg`, and no gate on a file in `system_files/` can see any of it:

- `~/.config/*` — the user's own config, and the strongest. Existing users carry keys from the
  defaults they were *created* under, and those keys never expire. One user's `kdeglobals` still
  had `AutomaticLookAndFeel=true` + `DefaultLightLookAndFeel=org.fedoraproject.fedora.desktop`;
  the day the Fedora packages were removed, Plasma's day/night switch resolved a name that no
  longer existed, fell back to **Breeze**, and persisted it. Plasma does not fall back to your
  `LookAndFeelPackage` — it falls back to Breeze, and it writes that down.
- `~/.config/kdedefaults/*` — **comes BEFORE `/etc/xdg` in `XDG_CONFIG_DIRS`.** This is where
  `LookAndFeelManager` writes the applied Global Theme's defaults. Anything Nova's `defaults`
  file does not declare is simply left there from the last theme, forever. Nova declared no
  window decoration, so Breeze's — written when the user was created — shadowed the repo's
  `/etc/xdg/kwinrc` on *every install since day one*, while the gate on that file stayed green.
- `LookAndFeelManager` applies only a **hardcoded subset** of a defaults file. `[Sounds]` is not
  in it, so the MoOS sound theme shipped for months and never played. Arbitrary `[kwinrc]`
  groups are not in it either. `[kwinrc][org.kde.kdecoration2]` *is* — upstream
  `org.kde.breeze`'s defaults is the list of what actually works.
- **GTK reads three sources, and `settings.ini` is the weakest.** Wayland apps take
  `gtk-theme-name` from GSettings, X11/XWayland apps from the running `xsettingsd`, and
  `settings.ini` only answers when neither does. Writing just the ini changes nothing and looks
  like it worked. Plasma's `gtkconfig` module fills in icons, cursor and font in all three and
  leaves the theme *name* empty — which means Adwaita, which ignores the 84 Nova colours the
  same module faithfully regenerates into `colors.css` for a Breeze stylesheet that references
  them 965 times.

The rule: **ship the default, then pin it in the user's own config from `moos-apply-theme`, then
read it back from the running desktop.** `kreadconfig6`, `gsettings get`, and
`Gtk.Settings.get_default()` answer what the user actually has. A file in `system_files/` does
not, and neither does a gate that reads one.

**A sudo child can leave its user's unit.** Oracle's official .756 update
continued in root's PAM session after the owned user-unit wrapper stopped;
its empty Tasks count and memory limit did not describe the real transaction.
Read rpm-ostree's actual transaction/deployments before retrying. Do not cancel
an in-flight update or claim the wrapper bounded it. An owner restart needs
the native graphical user-manager context; SSH's authentication failure is
not permission to alter policy or manufacture a polkit identity.

**A remote shell does not inherit Plasma's configuration cascade.** On the Oracle
`.733` boot, SSH omitted `XDG_CONFIG_DIRS`, including `~/.config/kdedefaults`, and
the native readback reported four/five mixed-theme failures. The actual graphical
user environment passed 51/0 and 55/0. Run desktop acceptance in an owned transient
user unit inheriting that environment, or read its exact configuration paths;
do not guess them or call an SSH fallback value the running desktop. Keep the
same checks and their failure evidence; never weaken them to hide the context.

**A correct image launcher can be hidden by an old account copy.** On Oracle
ARM .756, 51 selfchecks and 55 post-update checks passed while the native menu
listed no Settings entry: `~/.local/share/applications/systemsettings.desktop`
still held the old vendor file with `NoDisplay=true`. Inspect effective XDG data
precedence and the native menu, not only `/usr/share/applications`. The shared
launcher helper reports hidden/duplicate/foreign entries and quarantines only
the exact reviewed legacy bytes after verifying the image replacement. Unknown
owner overrides stay intact. Run this migration before the applied-revision
fast path and preserve its backup; do not restart the cloud compositor to fix a menu.

**A button is only as real as its route.** Mo AI is pure QML: it cannot exec, so every button
is a `Qt.openUrlExternally("moos://…")` that lands in `moos-open`'s `case`, which runs the
matching `moai-do` action. Nothing checked that the two agreed. Eleven buttons once shipped —
every Install button, Mo PC Remote's Start/Stop/Reconnect, Install/Run for Codex and Claude —
opening `moos://` routes `moos-open` had no case for. They fell through to the default arm,
popped "unknown MoOS action", and did nothing. Every gate was green: one asserted four route
strings existed, none compared the routes the UI *opens* against the routes the router
*declares*. `verify_user_experience.py` now cross-checks both directions — every `moos://` URL
in every QML app must have a case, and every route `moos-open` hands to `moai-do` must be an
action `moai-do` implements.

When you write that kind of gate, **exclude the default arm**. The first version of this one
collected `*)` as a route, and `startswith("")` is true for every string on earth — so the gate
passed everything, including the dead buttons it was written to catch. A gate that cannot fail
is worse than no gate. Prove a new gate bites by breaking the thing it guards and watching it
go red.

**plasmashell cannot read a local file through `XMLHttpRequest`.** Qt 6 refuses it unless the
process exports `QML_XHR_ALLOW_FILE_READ=1`; the first-party app launchers do, the shell does not
and should not. Wave W5 read Mo Store's `job.json` and the privacy token that way inside a
`try/catch`, so Store jobs never appeared in the Island on any machine and the chip always said
"Application" — green everywhere, promoted to ARM. A plasmoid gets state from a FILE NAME
through a `FolderListModel`, the way the Remote chip always has (`IslandTokens.js`), or from
D-Bus. `tests/test_island_tokens.py` runs both ends and fails any MoOS plasmoid that tries.

**A greeter API is not a greeter picture or password login.** Its user manager
does not own `graphical-session.target`; import the actual owned Wayland display
before the vendor KDE portal backend starts. Keep its named app grant in its own
store. `--locale1` can make its actual EIS device map differ from desktop KConfig:
read the bounded borrowed keymap FD, never close it or guess a desktop map. Missing
device/map means unavailable sensitive typing, including after reconnect. Force
the first input capability snapshot: a helper can become ready between hello and
the loop. Preserve ordinary PAM and account isolation; a disabled successor agent
is not a failed PAM login. Require real decoded frames and session ownership.

**Resuming a private VM must never recreate its disk.** Assert the existing
qcow2 format/virtual size and firmware state before launch; creation is a separate,
exclusive operation. A client disconnect must not kill the VM control server.
OVMF's stored BootOrder can select an installed disk despite `-boot order=d`:
read actual mounts and the QGA security context before claiming a live-root test.
These are fixture rules, never exceptions to installed authentication or boot gates.

**A directory scan is not a state transaction.** Native Qt lost the last remove
of the old blur/clarity marker pair while its asynchronous scan was finishing;
the real publisher reproduced a stale view. Publish both fields through one
atomic generation filename. Keep the existing finite 100/750 ms event readback,
never a recurring heartbeat. A fixture must use that actual event policy and
acknowledge this generation or newer, never an old matching line in its pipe.
Preserve ambiguous/missing/invalid opaque controls and the broken-reader negative.
Changing the shared QML reader requires THEME_REV/cache invalidation, including
the existing greeter tmpfiles authority; an isolated transition proof is not
installed or phone/scale acceptance.

**A live socket and an empty decode queue do not prove a picture.** A browser
can consume H.264 chunks without output while its pongs remain healthy. Recover
against actual decoded output, with bounded IDR requests; keep incoming-data
silence separate from a decoder failure. Retire both decoder generations on
reconnect and Safari `pagehide`, and release late JPEG bitmaps without painting
or unlocking the new generation's queue. Isolated browser fixtures are not phone
endurance, and a measured DRM HDMI disconnect is not repaired by controller code.

**A working capture can be shorter than a crash cooldown.** Repeated output loss
closed useful Remote helpers every 20–60 s and grew the supervisor wait to 30 s.
Reset that wait on sustained frame delivery from the same helper, not merely
Ready/PLAYING. Keep rapid-crash backoff and the five-minute permission-refusal
cooldown. A new viewer may wake an idle output-loss retry; refusal is never
woken. Restore the agreed quality/width/FPS/codec before the renewed helper
encodes; H.264 never polls the JPEG settings path. Use a private child/socket
recorder for this proof, never the owner’s portal or input socket. A new helper or a dropped H.264 backlog is also a new reference history even when its codec and SPS match. Carry that boundary to the viewer in socket order before the new IDR; never send that history if its reset marker failed. The source's error budget does not belong to its replacement.

**A lost first presence delivery can leave an idle consumer idle forever.** Mira's
running-job reread starts only after the Island sees running work. Preserve the
coalesced delayed producer directory notification: it carries no state, leaves
ended-token timestamps untouched and never recreates a departed session's
runtime directory. Prove recovery with a real FolderListModel whose first
consumer delivery is discarded; expiry of that blind interval must not itself
call sync. This measures recovery, not the cause of an earlier intermittent Qt
startup timeout. No perpetual idle polling or finished-task resurrection.

**A hidden tab still has width, and fallback coordinates still need a real desktop.**
Plasma TabBar counts invisible children in its default equal-width formula. Five declared
Island tabs left two active Arabic labels a letter-wide column. Render the real Qt controls:
active tabs need content width, hidden tabs zero width, and single-line ink inside a bounded
strip. Remote's pre-consent fallback must read KScreen's logical workspace (including fractional
scale), never assume 1920×1080 or use video pixels. Portal motion invalidates the fallback
estimate; a later tap must reacquire after external mouse motion. Keep the two capture paths'
embedded-cursor choice consistent. Prove transitions with a private datagram recorder; native
GUI consent assistance and phone acceptance are separate from those isolated tests.

**A visible tab is not a keyboard destination.** Native Qt arrows moved the Island's
selection into a hidden tab, and changing currentIndex did not run onClicked, so
visible ink and content disagreed. Return/keypad Enter did nothing, and a finished
Store context could leave every detail page hidden while other domains remained.
Route arrows from the focused tab through its ordinary action, skip absent/disabled
contexts, retain the locale direction and the domain binding, and ignore held Enter.
Resolve retired domains to a present one. `scripts/review/island-tabs.py` sends real
Qt keys and checks focus, selection, shown content and disappearance in isolated
state; Node routing checks alone are not that proof. Bound initialization too,
keep the private bus free of service activation and distinguish a fixture timeout
from a completed functional negative control. Changed /usr QML needs THEME_REV.

**A colour named after a role is not that role's use.** Four apps painted secondary text with
`Kirigami.Theme.disabledTextColor` because the token gate only required "follow the theme". As
text a person reads it measured 1.6:1 on the light schemes. Secondary ink is the theme's text
colour at an alpha (`tests/test_secondary_text_contrast.py` does the arithmetic per scheme).

**A translated placeholder does not make a search Arabic.** The live ISO
offered "برلين" as its example but searched only IANA identifiers; the result
was empty while Next accepted a hidden Riyadh guess. Keep localized CLDR city
labels separate from the IANA recipe value, and require the selected zone to
match the current search. `verify_installer_timezones.py` exercises actual Qt
Arabic/English input, row clicks and unmatched/no-result refusal in both images;
the old raw-ID-only search is a native negative control. A live source overlay
tests that UI path, not the identity of a subsequently signed ISO.

**A property that does not exist is not an error QML reports.** `root.novaOrange` evaluated to
`undefined`, the privileged-action card painted Qt's defaults, the window opened and the launch
gate passed. `tests/test_qml_root_references.py` is the static half; `scripts/review/render-app.sh`
prints the runtime half.

**A fixture that reads the network once races DHCP, and a silent fixture hides it.** MoOS
disables NetworkManager-wait-online for boot speed, so neither `After=NetworkManager.service` nor
`network-online.target` means a lease exists. The CI proof-channel helper read the default route
ONCE: on a first boot sshd's key generation delayed it past the lease; on the SECOND boot the
read came back empty, the oneshot died, its SSH rule was never added, and the ISO proof lost
three release candidates out of four to "Connection timed out during banner exchange" (plan row
P0.8). Two things made it a three-day hunt. The evidence that seemed to clear the helper —
`systemctl --failed` was empty — came from the harness's QGA context, which SELinux confines:
**its silence about units means nothing.** And the helper said nothing on the console, the one
record the harness always keeps; a fixture's progress and failures go there
(`StandardOutput=journal+console`). The fix written first, on the more plausible theory (one slirp
forward per boot), was measured as irrelevant by the run that proved the real one: **when you
fix on a theory, make the green run measure the theory.**

**A prepared mount must survive the installer process.** ISO 37888192868
passed live boot but bootc refused an empty `efi` directory. A private virtual-disk
control reproduced that exact refusal by detaching the ESP externally; a private
mount namespace retained it. This measures the failure class, not the identity
of the original detacher. Keep target/subvolume readback and bootc's own empty-root
guard; never bypass it or call a successful copy a login/reboot proof. A broad
trace then installed successfully but its unbounded QGA log read timed out:
bound diagnostics, preserve unreadable-file failures and state the real deadline.
Root installer logs belong in a private directory; a fixed shared /tmp filename
can redirect truncation. Acquire the mandatory install lock before resetting
shared state. Scope redirection on `exec` with a group: an unscoped `2>/dev/null`
also silences all later errors from that shell.

**An idle greeter is not an empty account list.** Plasma Login Manager 6.7.5
hides controls after ten seconds; capture after waking it and allowing the
animation to finish (one second), then prove ordinary password login. The
private .1018 Arabic install passed two such logins across clean shutdown and
cold boot. Earlier background-only captures were fixture timing, not an account
defect. QGA's confined root is not the authenticated native user's context.
Offline containers-storage can rewrite a manifest: record its local digest
separately from the verified registry source, compare actual uncompressed layers
and runtime config, and keep a strict digest mismatch visible. Never rewrite
origin metadata or relax a gate to make that comparison green.

**`/` is not the disk.** On bootc/OSTree, `/` is a read-only composefs overlay; `statvfs` reports
it as a ~60 MB filesystem that is 100% full. `shutil.disk_usage("/")` therefore returns 0 total,
0 free, and the Hardware Centre showed "?" for storage on every MoOS machine it ever ran on.
The real filesystem is the one under `/sysroot` (`/var` is part of it). `moai-do` already knew
this — `do_optimize` measures `/var` — and `moai-control` did not.

**A bounded download process can still fill RAM with its temporary file.**
GitHub CLI buffers the entire Actions ZIP before extracting it; its default
`/tmp` is tmpfs on these hosts. The .1026 archive download was stopped after
1,084,719,104 bytes there, then completed in a private on-disk `/var/tmp` with
a 768 MiB unit cap. Use native filesystem/space readback, budget ZIP plus ISO,
and retire only owned scratch after successful extraction. The IDE sandbox's
`/var` is a different filesystem; its free-space figure is not host capacity.

**A fork of an upstream file belongs to the version it forked.** MoOS replaces twelve files
inside Plasma's own packages, and the survival gate proved only that MoOS's bytes were still
there. On 2026-09-24 Plasma 6.8 beta was measured to remove `VirtualKeyboardLoader`, a type
MoOS's 6.7 lock screen instantiates. The real greeter fell back to kscreenlocker's emergency
locker, and the mutable base tag would have shipped that with no commit in this repository.
Every replaced Plasma file is now a seam in `build_files/plasma-seams/seams.json`, keyed to the
upstream digest it was reviewed against. `plasma_seams.py` refuses drift, refuses a modified
Plasma file `rpm -V` reports that is not registered, and loads the real greeter. Replacing a new
upstream file means registering it. A new Plasma means a reviewed set, never a wider range or
an added digest.

**Never fork the file that authenticates; restyle what it draws.** That lock screen was a fork
of `LockScreenUi.qml` and `MainBlock.qml`, the two files holding the authenticator wiring, made
to draw a card and a clock around the password row. It needed a new hand-derived variant for
every Plasma release, and the login screen, whose QML is compiled into its binary, could not
have the same card at all, so the two doors drifted apart. Both screens build their layout from
one breeze component, `SessionManagementScreen`, which never sees a password. The MoOS session
design lives there and in its siblings now; the lock screen runs upstream's own two files, and
`build.sh` refuses a MoOS copy at either path. Before forking a file to change how it looks,
find what it instantiates.

**A disabled filename can still be live configuration.** Plasma Login Manager
6.7.5 reads every regular file in its configuration directories, not only
`*.conf`. Keep a retired development autologin backup outside those directories.
Its existing-session reuse filter accepts `plasmalogin` but not
`plasmalogin-autologin`; switching back to an automatically logged-in account
can start a second session for that same user. Compare actual logind session
IDs, services and compositor ownership before claiming logout/relogin passed.
Since the session design no longer forks authentication, a selfcheck requiring
"MoOS" in `LockScreenUi.qml` is stale: inspect the actual shared components and
preserve negative controls for missing components and a reintroduced fork.

**A finished logout worker can leave a session running.** Plasma 6.7.5 stops
`graphical-session.target` in job mode `fail` and ignores the D-Bus reply. A
pending start of a MoOS oneshot can make that entire stop transaction fail as
`TransactionIsDestructive`; the worker exits and KSMServer remains in Quitting.
Inspect the transaction and target/session readback, not merely the worker PID.
Preserve save/close prompts and authentication. Native upstream corrections
must retain vendor patches/flags, refuse an unreviewed NVR and prove both the
old negative control and repeated real logout/login before signed delivery.
The rebuilt workspace/common RPMs own the session picker too: install them
before the authoritative MoOS overlay (or its existing final reapply), exclude
kernel packages in that transaction, and let the unchanged identity gates
verify the final image. Package presence never proves the overlay survived.

**A cached compile outlives the file it was compiled from.** Qt checks a `.qmlc` against its
source's mtime, OSTree pins every mtime under `/usr` to the epoch, and a zero timestamp turns
the check off: after an update a process keeps running the previous image's QML until its
cache is deleted. `moos-apply-theme` purges the user's caches on every `THEME_REV`, so changed
QML under `/usr` needs the bump. Nobody logs into the `plasmalogin` account, so that purge
never reached the login screen; its cache is removed at boot by the greeter tmpfiles rule,
which `finalize_moos_desktop.sh` rewrites after `build.sh`. A rule in one and not the other is
lost.

**The greeter's workspace target is not a desktop.** ARM's .752 and .756
proofs booted successfully while `moos-theme-sync.service` spent 45 seconds
trying to reconcile a nonexistent desktop scene in the `plasmalogin` account.
Its palette comes from the image's greeter seed/tmpfiles, not the owner's
Konsole/GTK/scene supplement reconciler. Keep desktop maintenance's service,
path and timer scoped with `ConditionUser=!@system`; retain the owner's finite
retry/timeout and every image identity gate. Native private unit-condition
controls must admit the ordinary owner and reject the actual greeter UID;
silence in the owner's failed-unit list says nothing about the greeter.

**A fixed boot library outside the initramfs cannot fix boot.** The Plymouth
frame-lifetime patch is rebuilt from the pinned vendor SRPM with all vendor
patches. Keep the old/fixed native negative control and actual-package proof;
verify the final archive contains the root library's exact bytes after the last
dracut. Upstream NVR drift needs review, never a downgrade or a relaxed gate.
A private X11 renderer proves pixels, not firmware/DRM or a signed cold boot.
RPM Arabic dictionary triggers can abort before the later dictionary pass; a
zero core limit does not stop host collection via a piped core handler. Keep the
container-only private-affix transaction guard and exact vendor restoration;
never suppress the final Arabic/English dictionary gate.

**A Hue stream that connects may still send no lamp colours.** Keep Entertainment
channel regions when adding PC/HA layouts; prove packets contain the targeted
channels. Screen sync must clear lamp effects (Echo's DNA otherwise keeps moving),
turn black output off and report failed/declined capture as stopped. A restore
token remembers a monitor, including a virtual one: give the owner a fresh screen
picker. Claim the Hue area only on the first captured picture: it expires after
ten silent seconds while a screen picker can wait indefinitely. A lost stream
must release the area and restore paced house control for its lamps. Preserve
explicit saved cloud targets on restart. PC state is never physical LED readback.

**A rendered Qt frame can still fail during teardown.** QML bindings outlive a
Python context object if interpreter-local cleanup chooses the wrong order.
Keep the controller alive until the QML engine is actually destroyed. Inspect
the launch process through shutdown, not only its ready marker: the old native
community container rendered a frame then raised a null-context TypeError;
the unchanged image gate refused it, and old/fixed container controls prove it.

**A native test dependency can add compose state.** The ARM community launcher
passed after installing dbus-daemon, then the finalizer correctly refused its
empty `/var/lib/dbus`. Remove only that empty package directory under the
vendor `/usr/lib/tmpfiles.d/dbus.conf` authority; prove native tmpfiles recreates
the directory/machine-id link and rejects populated, linked or mounted state.
Never delete the live directory or permit arbitrary mutable image entries.

**A declared UID guard needs the host UID namespace.** The community API
correctly refused its Tailscale proxy from a sandboxed user unit: despite
`PrivateUsers=no`, the process's actual `uid_map` mapped only UID 1000 and the
root client was indistinguishable from other foreign UIDs. Never trust the
shared overflow UID or a forwarded header to make it pass. A root-managed
system unit with a dedicated unprivileged `User=moos-community` preserves the
host namespace, root-owned code and a private writable data/home directory.
Check the actual map and full reversed socket tuple; prove forged local headers
fail and the reviewed TLS proxy overwrites incoming X-Forwarded-For. Cosign's
public Sigstore trust cache belongs in that account's owned home, never by
relaxing signature/transparency checks or making code writable.

**Loopback and a fixed request header are not user authentication.** Mo AI's
three HTTP services verify the connecting client socket's UID from the kernel
table before doing work (`moai_local_peer.py`). Match the reversed full client
tuple, not the accepted server socket (which is always ours); missing identity
fails closed. Preserve the origin/header guards too. Do not expose secrets in a
status payload to work around this boundary. Held Remote input also belongs to
the backend that accepted its press: a portal reconnect must never send a
fallback button's release into the portal. Test it with a private recorder,
never with the owner's actual uinput socket.
Login Screen Sync requires an explicit owner opt-in, defaults off and stops
resuming when Stop is pressed. Publish owner groups to Mira's context and accept
their exact IDs; one group can contain house lamps, PC headers and Echo.

**A face that loads is not a face that speaks correctly.** Mira's lip envelope follows
playback RMS, while the aura keeps peak energy. Never discard a due silence inside
the notification floor: hold it until it can be sent. Equal-amplitude packets must
refresh the stale-audio watchdog. Review actual speech, pauses, hidden state and
Reduced Motion; keep both selected portraits and register new local patches before
sampling them. Never cross-fade different lip outlines: even an opaque outer mask
leaves doubled lips inside. Deform one registered mouth surface and review quiet
intermediate openings. A source waveform render is not an installed voice-turn proof.

**MoPlayer's close hook bypasses Dart cleanup.** Its GTK runner calls `_exit` before
Flutter's NVIDIA EGL teardown, so `PlayerService.dispose()` does not run when the
window closes. A crash probe armed at app launch therefore counted ordinary
library browsing as a failed GPU start and latched onto the CPU video path. Arm
the probe only for a real video attempt, clear it on a frame/error/stop, and
construct `VideoController` only when playback starts.

**A decoded file is not a live channel.** The native ARM audit played a private
20-second movie while its overlay called it live. Classify direct local files and
explicit movie URLs as finite; retain live policy for HLS and unknown network
endpoints. Direct media has no catalogue payload for history or resume. Desktop
file URIs must accept existing Arabic/space-containing paths and refuse missing
or foreign-host files. Read actual MPRIS length/CanSeek and paused seek, and wait
for visible frames: the first source-bundle capture was black while MPRIS played.
Keep source-bundle, installed-app and signed-boot acceptance separate.

**Measure a Flutter app's graphics memory with the whole `nvidia-smi` table.**
`--query-compute-apps` omits graphics-only memory; read that way MoPlayer looked
clean while it held 4.9 GB of an 8 GB card. The cause, found by bisection, was
Impeller on GLES reserving hundreds of MB for every gradient shader and every
window-sized offscreen layer (blur, `Opacity`) — see `moplayer/DESIGN.md`,
"The renderer's rules". MoPlayer now bakes its gradients into small images.

**A live login-screen server is not a keyboard.** Native KDE's backend was
started while Remote was disabled with neither `XDG_CURRENT_DESKTOP=KDE` nor
`WAYLAND_DISPLAY`; it exported no ScreenCast/RemoteDesktop interface. Publish
those desktop facts before the backend even while access stays disabled; grant
only after owner opt-in. On warm enable, probe actual interfaces and renew only
the greeter account's incomplete backend. Refuse and retire failed enrollment.
EIS ready still did not mean secure text: the real greeter's de/us/ara device map
was refused by a single-group parser. Compile the actual bounded EIS map with
its exact live group count, never desktop defaults; retain missing/mismatch
controls. A fresh authenticated hello's secureText and real ordinary login/handoff
are separate proofs. Temporary greeter-only source overrides are documented,
never counted as signed delivery, and retired after matching delivered bytes.

**A descriptor you hand to an element is still yours.** `pipewiresrc fd=` connects through a
duplicate and NULL closes only that. Mo PC Remote's helper believed its own comment ("pipewiresrc
closes it on NULL") and left one PipeWire remote open per rebuilt pipeline: after 61 hours on the
Oracle A1, 67 orphaned clients and a `pipewire` holding 464 MiB plus 104 MiB of swap, still growing
with nobody connected, because the daemon queues events for a client that never reads. Every Remote
gate read the pipeline STRING; none ran a build and a teardown and asked what was still open. When
a comment says who closes something, prove it: `tests/test_remote_pipewire_fd.py` asks the far end
of each socket whether it was hung up.

**A PipeWire serial is not a GStreamer path.** `pipewiresrc path=` takes a node ID;
`target-object=` takes `object.serial`. Passing the portal's v6 serial as a path
and permitting default fallback sent actual camera pictures instead of the NVIDIA
login screen. Keep each identifier in its correct property, require
`node.dont-fallback=true`, and refuse malformed/non-monitor portal replies.
Preserve the v5 node-ID path and descriptor lifetime guards. A connected socket,
healthy encoder and logical desktop size do not identify the pixels: decode a
picture. Private incidental camera bytes are discarded, never published as fixtures.
The old user-experience gate required that wrong serial/path pairing. Its replacement
executes both protocol selectors and the pipeline prefix; retain wrong-property,
default-fallback and unused-selector negative controls.

**A crashed greeter can stop its whole target.** A physical output disappearance
crashed Qt's ListView destructor while removing the login screen. Its BindsTo
target then stopped Remote too. A bounded `Restart=on-failure` with
`RestartMode=direct` recovers without replacing authentication; ordinary exit and
explicit stop must stay stopped, and repeated failure must exhaust the limit.
`tests/greeter_recovery_probe.py` proves those dependency transactions with random
private units, never the owner's compositor. Recovery is not a fix for the
underlying Qt/DRM hotplug fault. Runtime copied bundles expire on reboot and need
exact signed replacement/no-holder retirement.

**A delegate's height while it is being made is not its height.** A Mira chat entry reported
1208 px, then 452, during creation. Bound into a ListView that follows its newest entry, that
remade the entries above it for ever: one core, 30 MiB a second, 8.9 GiB at the OOM kill. The review
fixture never showed it; the real bridge and the saved chat did. A delegate's height is state written
by a deferred measurement — and measured again when the content changes. The first fix measured once
and left a gap the moment a button disappeared, with every static assertion green.

**A cost measured as free on one machine is a cost on the next, and `ps` does not count children.**
The privacy monitor's 1.5 s `pw-dump` poll measured 0.66% of a core on x86 and was left alone. On
the A1 its cgroup had used 52 CPU-minutes in 61 hours, more than the compositor; `ps` showed 19.
Read a unit's `cpu.stat`. A poll is also load on what it polls: each dump was three registry events
for every other PipeWire client, which is what fed the leak above. And a daemon that is running is
not a policy that is applied: `systemd-oomd` was active on that machine and monitored nothing.

**A setting that reads as a limit is not a limit until something counts.** Mo PC Remote's
frame rate was `videorate drop-only=true max-rate=N`. On a variable-rate source — and a ScreenCast
is one — that element passes every frame: asked for 30, the A1 encoded 35.6 a second, and the
weak-link rung's 15 would have been the same 36. The stream worked, the picture moved, and every
frame got fewer bits than the budget promised it. Count frames on the wire before believing a
rate. And the fix that drops by timestamp is the next trap: the early frame is the newest
picture, so `FramePacer` waits. `scripts/station/compositor-rig` measures such a change in a second,
invisible compositor; on a machine whose screen is Mo PC Remote, never measure it on the first.

**A change signal is not a delivery guarantee.** The Island learns everything from
`FolderListModel` signals. That model's worker is woken by a condition variable, and a directory
event that arrives while it is still reading wakes nobody: the change waits for the NEXT event. A
job's last rename has no next event, so the chip could say "Installing…" for ever. On the A1 with
one busy core the Island's real-model probe never saw a job end in 2 runs of 60, and one
`just check` in four failed there for that reason. The Island now reads a job folder again while a
job is shown as running (guarded: idle it does nothing; 0 misses in 60), and
`moos-privacy-monitor` writes a changed token once more a second later. If you add a token
producer, either its consumer reads again or the producer rings twice. A gate that fails one run
in four on the slow machine is telling you about the product, not about the machine.

**A QML window can load while its native picker never exists.** Community used
QGuiApplication and fell back to a separate Quick file picker; Plasma's native
KDE helper needs QApplication. Test the actual client bootstrap, not a fixture
that silently chooses a different application class. `community/dialog_review.py`
opens the real QML picker, observes KFileWidget and rejects it without touching
an account or network. Schedule observation before native `open()` enters its
nested dialog loop; missing observation fails even after a clean client exit.
Give private children a clean environment and their own bus/HOME: inherited
Flatpak variables can route a supposed native fixture into a portal. Pixels from
an offscreen widget do not prove the scaled owner Wayland surface; review both.

**An editor download is not a working SDK.** Qt's downloaded `qmlls` failed
inside VS Code Flatpak on a missing native library. A Toolbox proxy passed an
LSP test but missed the actual extension's one-second executable probe. Prove
the editor starts its server, then exercise valid and invalid QML. A small
user-space QML SDK must match the installed Qt package exactly; preserve the
version-mismatch negative control and refresh it after a Qt transition. Never
fix a language server by layering packages on the signed OS. MCP configuration
and an account's stored login are likewise separate from actual tool calls,
active-session discovery and provider entitlements.

**Boot the image and look at it.** `podman build` + `bootc-image-builder --type qcow2` + qemu
with `screendump` takes about half an hour and is the only thing that found any of the above.

**The same home path on two stations is not the same account state.**
R2 publication's rclone/profile and managed Wrangler login live on Oracle;
calling their identical-looking paths on NVIDIA failed before any upload.
Transfer only reviewed source/public artifact bytes and execute the account's
managed CLI on its actual host. Never copy private profiles to make a path work.
A user-unit namespace can also make a vendor SSH include fail its owner check:
use a dedicated owned `-F` configuration with strict identity/host-key checks;
never relax global ownership checks or file permissions to hide it.

## Things that are easy to get wrong here

**An empty timer assignment clears every trigger, not just the one it names.** The user app
updater's drop-in wrote `OnBootSec=` then `OnBootSec=25min` to move the first run past login;
per systemd.timer(5) the empty assignment also cleared `OnCalendar=`, so the daily 04:00 run its
own comment promised did not exist from July to October 2026 (`TimersCalendar` was empty on the
station). Restate every trigger after a reset, and read `systemctl show -p TimersMonotonic
-p TimersCalendar` back. The same audit found the system-scope updater disabled and masked "to
save boot time": that cured the boot (the vendor timer's `Persistent=true` caught up AT boot) and
left every app installed for all users without an update, ever. Fix the cause, not the feature.

**A file name is one line break away from a launcher key.** App Drop wrote the program's and
icon's PATHS into the launcher verbatim, and an archive member may contain `\n`: a tar member
became `Icon=…`, `MimeType=x-scheme-handler/moos;` and `X-Injected=yes`. Every path that enters a
`.desktop` file MoOS writes is refused if it holds a control character (`tests/test_app_drop.py`).

**A new package does not replace a daemon selected by `/etc`.** On the A1,
Tailscale 1.102.5 was installed while a custom system unit kept running the 1.102.3
standalone binary. Read the resolved unit, its ExecStart and the actual process
executable/version before claiming an update landed. Preserve node identity and
transport configuration when correcting it; verify every private Serve route.
A root-issued reboot also sees the owner's active login as another user: request
native `moai-do restart` from the actual owner, with authorization and inhibitor
checks intact, and confirm a changed boot ID afterwards. An accepted schedule is
not a reboot; a root system unit does not inherit HOME by default.



**A saved mouse mode must not disable a finger.** A phone can retain desktop mode and a laptop can have both inputs. Route actual touch pointers through gestures, real mouse events through DesktopInput, suppress compatibility mouse presses/movement and retire pending mouse motion before the finger takes over. Exercise both with an intercepted browser transport, never the owner’s uinput socket. A GDK no-output state can be one 0×0 placeholder rather than an empty monitor list: neither is a valid resize for renewing the portal grant.

**ydotool release must actually release.** Button indices are 0/1/2;
OR `0x40` sends down, `0x80` sends up, `0xC0` sends both. The station
helper once sent down from `release()`, leaving the virtual mouse held and
blocking owner clicks. Release a dragged button in `finally`, including failed
capture/probe/movement, and test command bytes without driving the live desktop.

**A desktop runtime directory is not a desktop UID.** Installed-ISO SSH uses root
to inspect `/sysroot`. Session/app checks must drop to `moosci` with `runuser`;
setting `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS` as root still fails the
user-manager credential check. Keep system/origin checks root and preserve both
the zero-failed-unit assertion and the real open/close/reopen app smoke proof.

**Never build an edition on a different base.** `moos-nvidia` used to build `FROM
ghcr.io/ublue-os/kinoite-nvidia:44`. That tag was abandoned upstream in May; the "NVIDIA image"
silently became a six-week-old system, 589 packages behind the generic one. Both editions now
build from the same base and the driver is layered on. If you need a variant, layer it — do not
fork the base.

**COPR before rebranding.** `dnf5`/COPR derive the chroot name from `/etc/os-release`'s
`ID`+`VERSION_ID`. `build.sh` keeps `ID=fedora` until the very last section for exactly this
reason. Anything that needs a COPR must run before section (z).

**An `ARG` used in a `FROM` must be declared before the first `FROM`.** Declared after it, the
arg belongs to that stage, `FROM ${ARG}` expands to nothing, and buildah fails the whole build
with the unhelpful `no FROM statement found`. This has already cost one red CI run.

**Build the image when the image can break, not after every edit.** `podman build` runs every
gate CI runs: the `no FROM` failure above, and an NVIDIA image whose initramfs contained no
NVIDIA, were both caught by a local build. That makes it mandatory for changes to the
Containerfiles, `build.sh`/`build-arm.sh`, packages, initramfs/dracut, kernel arguments, boot,
signing or the installer — and a waste of an hour for a QML string or a test. Batch the rest and
build once at the end of the milestone (see **How MoOS work is scheduled** below).

**`producer | grep -q pattern` under `set -o pipefail` reports a match as a FAILURE.**
`grep -q` exits the instant it matches; a producer with more to write then dies of
SIGPIPE (141), and `pipefail` gives the pipeline that 141. So the pattern was found and
the gate says it was not. This cost three image builds: a hardening gate insisted
`__stack_chk_fail` was absent while `readelf -sW … | grep -i stack` in the same shell
printed `UND __stack_chk_fail@GLIBC_2.4`. Small producers hide it — a file header
finishes writing before grep leaves, a 281-symbol table does not — so the same idiom
passes in nine places and lies in the tenth. Capture first, match second:
`out="$(readelf -sW file)"; case "$out" in *pattern*) ;; *) fail ;; esac`. Reproduce it
in four lines: `set -o pipefail; seq 1 200000 | grep -q '^7$'; echo $?` prints 141.

**`command -v <tool>` answers from bash's cache, not from the disk.** bash hashes the
location of every command it runs, so after `build.sh` compiled with `g++` and then
removed the compiler, `command -v g++` kept reporting the deleted path — and the gate
that checks "no compiler ships" failed on an image that had been cleaned correctly. The
sweep was right and the check was wrong, which is the same shape as the pipefail trap
above. Ask the filesystem (`[ -x /usr/bin/g++ ]`) or the rpm database; neither remembers
what this script ran. `hash -r` also clears it if you must keep `command -v`.

**Recognize a signed origin positively; never infer it from one absent prefix.**
The physical NVIDIA machine booted from
`ostree-unverified-image:containers-storage:localhost/...`, while
`moos-verify-origin` checked only for `ostree-unverified-registry:` and let every
other transport fall through to “already enforces the signature policy.” The
Updater correctly called the same deployment unverified. Match the complete
official signed reference (transport, registry, exact edition and digest/tag),
repair only the complete official unverified-registry form, and report every
local/foreign/unknown origin honestly without silently replacing it.

**A different digest is not necessarily an update.** Production `latest` can
move backwards after a failed release operation or manual registry edit. Compare
the validated `org.opencontainers.image.version` label with the booted deployment
before offering an update, and repeat the check after privilege escalation. A
digest-only updater can silently downgrade a newer working machine.

**The journal may not reach back one boot.** MoOS caps it at 500 MB, and one noisy device
fills that in hours: on 2026-10-01 the Echo gadget's USB microphone logged ~60 xHCI "buffer
overrun" warnings a second, the whole journal spanned about five hours, and the previous
boot's user logs were gone when a 34-hour Mo PC Remote loop needed explaining. Its own log
(`~/.local/share/MoRemotePersonal/log.txt`) still had every line. Run `journalctl --list-boots`
before concluding that nothing happened, and read the component's own log.

**`pgrep -f <name>` matches your own shell.** `until ! pgrep -f bootc-image-builder; do sleep 30;
done` never exits: the waiting shell's own command line contains the string, so pgrep finds
itself and the loop waits forever on a process that already finished — or, worse, on one that
never started. Wait on the actual thing (a PID, a container name, an output file), not on a
substring of your own command.

**Disk images do not fit in a tmpfs.** A qcow2 of this image is ~10GB and `/tmp` here is a 7.8GB
tmpfs. Build them somewhere on real disk.

**`/var` must be clean.** `bootc container lint` is the final build stage, but
its exit status alone is insufficient: the 2026-09-10 generic image returned 0
while warning about actual DNF/Flatpak files in `/var`. Inspect the finished
filesystem and lint warnings; fix lifecycle ownership without losing Flatpak
initialization or boot assets. The clean-state requirement is unchanged. See
`PROJECT_STATE.md` for the measured result and `docs/DEVELOPMENT_PLAN.md` for
remaining artifact proof.

**A test that runs a MoOS desktop tool inherits your live desktop.** CI has no
session bus, so a suite can pass there while, on a workstation, the same run drives
the real plasmashell. `tests/test_moos_theme_safety.py` executed `moos-theme`, and
every gate run on the daily driver silently switched the desktop wallpaper to the
fixture profile until `moos-theme-drift.timer` put it back — recorded for weeks as
an unexplained "wallpaper drift". Isolate `DBUS_SESSION_BUS_ADDRESS`, `DISPLAY`,
`WAYLAND_DISPLAY`, HOME and the XDG directories before executing such a tool, and
read the live state back before and after when you suspect a side effect.
A synthetic health machine must also isolate `os.statvfs`: image builds drove the
station past 90% used and made a planted quiet-machine test report the real disk.
Keep the production probe real; private fixture disk values must still prove the
90% warning and 97% important thresholds.
The owner's journal is live state too: until 2026-09-25 a host `just check` wrote 36
fabricated `moai-do` audit lines ("action=update verdict=ok") and 22 `moos-update` records
into it, because three suites ran the real `logger`. Tests stub `logger`, and a meta-gate
runs every auditing suite with a trap that fails if the real one is reached. A build or
test container is not isolated from the host's `systemd-coredump` either: a helper that
lets a tool abort (bluetoothctl with no system bus) leaves real crash reports on the station.

**A firmware failure does not prove nothing changed.** A multi-device update can
fail after one device was flashed. Say the operation did not complete and direct
the owner to re-check device versions. Persistent transaction state is private,
atomic, tied to boot/PID start identity and written only by the fixed executor;
fixtures must isolate `XDG_STATE_HOME` so they cannot fabricate owner history.
A completed process is a transaction result, not physical firmware readback.

**A native KCM needs its real loader.** Direct `KPluginFactory` construction without
`KQuickConfigModuleLoader` omits the QML engine and can crash a review harness.
Use the native loader, drain jobs before release and keep HOME/XDG/session state
private. Negative native crash probes must disable coredumps and fail on unexpected
signals; test-container execution alone does not isolate the host coredump collector.
A zero core limit does not disable it either: the pipe ignores 0, and each crash left
a DrKonqi launcher in the owner's session (eight, ~50 MB each, alive 5-13 h on V3).
Set RLIMIT_CORE to exactly 1 byte (`prlimit --core=1:1` in shell; `ulimit -c 1` is
1 KiB), which the kernel uses to abort a piped core; `test_crash_probe_hygiene.py`.

**A queued result is not a finished worker.** Mira page tests must join their
workers and drain queued follow-up reads before releasing the Qt page or removing
backend mocks. On 2026-10-03, a one-CPU container reproduced a PySide queued-call
segfault on the twelfth suite run; waiting for worker termination passed forty
runs. Image tests print names, enable faulthandler and preserve the real exit code.

**Plasma's System Settings window is `systemsettings`, not `org.kde.systemsettings`.**
KWin reads its resourceClass and desktop file as `systemsettings` (measured 2026-09-24), so
the `StartupWMClass=org.kde.systemsettings` MoOS's entries carried never matched, and a
pinned MoOS Settings entry opened a second dock icon. W9.9 made Plasma's own
`systemsettings.desktop` the one visible "MoOS Settings" entry; the MoOS pages are native
modules of its MoOS group (`moos-settings-kcm/`), deep-linked by module id.

**`/usr/local` has two layouts.** The x86 Atomic base links it to
`../var/usrlocal` (absent during compose); ARM has a real immutable directory.
Never blindly install through that dangling link or replace it. Preserve the
Atomic link and its boot-time tmpfiles rules; pre-create immutable ARM paths.
Regression evidence: `tests/test_usr_local_layout.py` and `PROJECT_STATE.md`.

**Privileged actions go through `moai-do`, and nowhere else.** It is a fixed allowlist with
confirmation and Polkit. Mo AI can *name* an action from that list — the UI turns it into a Run
button — but the model never executes anything itself. Do not add a path that lets a model, or a
web page, run a command. If you add an action, add it to `moai-do`, to `moos-open`'s case
statement, and to Mo AI's system prompt. Exception: an action reached only through the native
tool loop (a schema in `moai_tool_schemas.py`, no button anywhere) has no `moos://` route on
purpose — today `check-update` (read-only) and `restart`. `moos:` is a public scheme, and
`verify_user_experience.py` refuses a route nothing in MoOS opens; a drive-by link must never be
able to reboot the machine.

Mo AI's native tools have **three executors and three promises**, declared in one place
(`usr/lib/moai/moai_tool_schemas.py`): `moai-do` changes the system, is always confirmed and may
escalate; `moos-control` is instant, reversible device control; `moos-inspect` reads, redacts and
changes nothing, so its tools run with no card. A tool may advertise only what its executor
accepts, and **the executor — not the window — decides what needs a card**
(`needs_confirmation()`, which also covers a value that can cut the owner off, such as Wi-Fi
OFF). A confirmed action is a job that ends when its process ends; its exit status is the
result the model receives. Whether Mo AI ever gets a tool that runs a command the MODEL wrote is
an owner decision recorded as plan row P3.9; until it is taken, do not add one.

**A Mo AI skill is knowledge, never a capability.** The playbooks under
`usr/share/moos/moai/skills/` tell a free cloud model what it cannot know about this system
(which services carry sound, that `/` always reads full, which repair exists and which does
not). Each step must be an existing tool with arguments its schema accepts —
`tests/test_moai_skills.py` reads every skill the way the model will and fails an invented tool,
argument or enum value, a command line, or another system's name. To add a skill: write the
file, add its id to `SKILLS` in `moai_tool_schemas.py`, run that gate. Never put a shell command
in a skill "because the model may need it": that is P3.9 by another door.

**An unchecked `run_priv` prints a lie.** `moai-do`'s `main` runs inside `if main "$@"; then`,
which suspends `set -e` for every `do_*` function. Until 2026-09-17 three actions printed their
success line after the person DISMISSED the password prompt, and the audit trail said `ok`.
Every escalation is `if ! run_priv …; then … return 1`; `tests/test_moai_do.py` forbids the rest.

**An application that arrives as a file is App Drop's** (`usr/lib/moos/moos_appdrop.py`,
`moos-app-drop`, `moos-storectl install-file`). It needs no administrator rights and must never
ask for them. Nothing installs without a dialog whose default is No; what a file IS (magic
bytes) decides, never its name; an AppImage is only ever extracted inside bubblewrap; an
archive is extracted by the module, never a shell; the launcher entry is WRITTEN by MoOS, never
copied from the package (`Exec=` in a package's .desktop file is its author's instruction).

`moos:` is a **registered URL scheme**, so web pages can hand `moos-open` a URL.
Every route must remain a fixed action with validated arguments. The Flatpak
route validates reverse-DNS IDs in both router and executor. Local RPM paths
also require ownership, confirmed digest, architecture and trusted-signature
validation at the privileged helper. Installation requires explicit confirmation;
a drive-by URL must never silently mutate the system. Coding agents
(`moai-do install-codex` / `install-claude`) take
**no privilege at all**: `/usr` is read-only here, so they `npm install --prefix ~/.local` and run
as the user. Do not "fix" that by reaching for pkexec.

## Layout

**MoPlayer ownership is intentionally closed:** `moplayer/` is the canonical
first-party source. Both Containerfiles build and test that tree and install only
its release bundle. Never restore `VENDORED.md`, `sync-moplayer`, a nested GitHub
workflow, or a download from another MoPlayer repository/release. Packaging copies
inside `system_files/` are refreshed only from this tree with
`just refresh-moplayer-packaging`; `verify_user_experience.py` enforces the boundary.

```
scripts/review/        off-station tools: mirror the tree and run gates, render an app from source
Containerfile          three x86 editions; IMAGE_NAME selects whether NVIDIA is layered on
build_files/build.sh   everything package-dependent, plus the boot/identity gates
system_files/          copied verbatim onto / — identity, themes, apps, units
moremote/              Mo PC Remote, vendored source; built by a stage in the Containerfile
moplayer/              MoPlayer (Flutter), first-party source; built by a stage in the Containerfile
mira/                  Mira, the MoOS assistant (Mo AI's app); tested and staged by mira-build on x86 and native ARM
tests/                 run these before pushing; they are the same gates CI runs
skills/                the mandatory moos-engineering agent skill
.github/workflows/     build.yml (moos + moos-nvidia + moos-cloud), build-iso.yml (ISO), build-disk.yml (qcow2)
```

## How MoOS work is scheduled

**Milestone batching is the default. One task does not end a session.**

`docs/DEVELOPMENT_PLAN.md` is the single execution backlog and owns the current
milestone order. P0–P6 identify work streams, not a rule that unavailable hardware
blocks all UI development. Resolve active boot/security/data-loss defects first;
then follow the owner's visual-first milestone. Implement the largest safe,
coherent group of related tasks in one working cycle; when a task is finished, move to the next
automatically while no real blocker exists. Fix defects you find on the way
inside the same cycle. Do not stop to ask for the next task, and do not open a
release cycle for every fix.

| During the cycle | Once per milestone |
|---|---|
| targeted tests, `just check`, live/rendered review | full local image build |
| commit reviewable slices; integrate the coherent batch after its fast gates | signed desktop + QCOW2 + ISO, independent ARM proof, two additional disks with `--full` |
| keep implementing while CI runs | promotion of the proven digests |

For the standard desktop use `scripts/release-candidate.sh --expected-revision "$MERGE_SHA" --promote`.
A main push runs x86 source checks and can start the independent ARM pipeline.
Only a manual x86 candidate of matching scope and its exact disk and offline ISO
proofs can move desktop tags. Use `--full` to include NVIDIA and Cloud for shared
security, kernel, base, NVIDIA or server deliveries. Verify all three disks
then. Preserve the previous signed specialty channels during desktop releases.
Follow RELEASE.md. Never switch an installed edition for speed.

Inspect active release runners and workflow SHAs before dispatching. Reuse their
run IDs; never start duplicate image builds to learn their status. A running
candidate freezes `main` until its promotion/failure is resolved. Independent
work continues on a topic branch with non-overlapping agent file ownership.
Review related slices together before pushing: `main` pushes start image builds,
so per-file pushes defeat batching. The full local build tests the final image
tree once; only a later image change or a real failed gate justifies repeating it.

**Batching reduces iterations, never safety.** Every gate, signature check,
rollback guarantee and identity rule in this file still holds, a boot/initramfs/
signing/installer change is still proven before it ships, and nothing is called
released before promotion.

**GTK secondary ink can be dimmed twice.** Its palette colour already passes
4.5:1; vendor `.dim-label` opacity can undo that on the real screen. Own the
final opacity for readable secondary labels and keep disabled controls distinct.
Native old/fixed frames and all-scheme negative controls guard this boundary.

**Pre-login Remote enrollment is root authority, off by default.** Only its
exact administrator helper may publish the root-owned marker after private
TLS/PIN provisioning. Session units follow the native login target; no PAM,
autologin or authentication fork. Stop from the panel/control/URL paths revokes
the greeter profile and its device trust; On never silently restores it. A TLS
JSON fixture proves lifecycle logic, not a real private-TLS enrollment.
The node may also publish Community on a separate HTTPS Funnel. Validate the
actual endpoint/handler map: refuse public Remote on any port/path, unknown
transports and malformed proxy URLs, while permitting the unrelated service.
Keep the real Oracle old/fixed read-only control and public-Remote negative
controls; do not change ingress or enroll a greeter to diagnose this boundary.

**Two ESP paths can be one shared mount.** On the owner's bootc workstation,
unmounting `/boot/efi` also unmounted `/sysroot/boot/efi`; treating them as
independent aborted before fsck, and a fallback bind exposed the empty underlying
directory. Inspect actual mountinfo peer groups. Detach once and restore the
authoritative vfat mount once, then verify both real sources/options and boot
file hashes. Keep the private old/fixed propagation control and failed evidence.
Never repair a mounted ESP: a dirty-bit-only clone proof must reject all other
byte changes, match the actual offline result and retire only its owned scratch.
Offline fsck and restored mounts do not prove the next firmware cold boot.

**A merged review artifact is not an applied correction.** The Oct15 independent
readback found the prior Windows data-preservation/recovery patch still present
only as review data while product source deleted the prefix even with
`delete_data=false`. Full branch ancestry and image gates were green. Compare
the final product bytes and execute the failing-old/passing-fixed controls.
When a shared update policy changes, check both the app index's button and the
backend's actual decision, including adopted apps and unchanged-index refresh.

**A shared startup target does not order its children.** On the native `.1062` boot,
Baloo started before the graphical environment was published and every extractor
inherited no display. Restarting only the indexer with the real manager environment
restored actual content search without purging the database. Order it after
`plasma-core.target`, never its own `plasma-workspace.target` parent (which would
cycle), and retain the native idle backend. An offscreen bootstrap control is
not a cold-boot ordering proof. Historical startup failures must keep the unchanged
post-update check red until a fresh boot is actually accepted.

**Grouping a product must not erase its installed platform alternatives.** Keep
all installed variants before deduplication. Filter the requested platform first,
then group that selection and count it. Otherwise an installed Linux VLC wins the
all-apps row and makes the installed Android VLC disappear from its own filter.
The real native AR/EN Store walk checks the selected ID and platform counts;
Node grouping tests alone do not prove that window behavior.

**A moving CI host is another compatibility input.** The standard7ff cycle reached signed images and a successful ISO/ARM pipeline, while all three nested QCOW2 builders refused storage mounts on ubuntu-latest26.04. Keep the disk-builder host explicitly24.04 until another family passes the unchanged full proofs. This is a host qualification boundary, not proof of an exact LSM cause; never disable host protections or waive signatures/sealing/boot checks to hide it.

**A windowed host is not the panel popup.** Adaptive launcher changes must exercise the actual Plasma AppletPopup, close it and read its saved size back. AvailableScreenRect falls back to item size without a valid screen: guard it before using it for implicit dimensions. Keep desktop minimum-size controls, finite/invalid geometry refusals and the same predicate in selfcheck/post-update. Real Qt input and broken-focus/RTL controls complement installed-session review; synthetic touch is not physical touch acceptance.

## Before you push

**A portable program folder contains user data too.** Native Notepad4 wrote
settings and a saved document beside its executable. The old Windows update
and ordinary remove both returned success while deleting those bytes. Keep a
pristine publisher inventory before carrying added/modified files, preserve
permissions, refuse Windows case/ancestor collisions and unknown legacy or
partial ownership, and retain recovery predecessors. Ordinary removal keeps
portable data as well as the prefix; reinstall must respect that retained tree.
Canonical launches hold the same stable shared lifetime inode that Store
mutations reserve exclusively; refuse observed external users before stopping
anything. Keep old-loss, actual open-fd, inherited-descriptor and same-filesystem
bind controls. External bypasses remain a limitation; never delete an unknown
`.app.previous`/`.app.installing` or treat an absent installation record as
permission to replace residual data. A correct private transaction is not a
native Arabic Save dialog or a signed installed update.


**A Remove flag is a promise about files, not a label.** Oracle's private Store
review found that Windows Remove accepted `delete_data=false` and still removed
the prefix containing a saved document. Test both choices with a real fixture
file, prove unmarked directories are not adopted, and retry an interrupted
update with the network unavailable. The working version must remain at its
launch path. Private old/fixed controls are review evidence, never signed
delivery; preserve active file ownership before integrating their patches.

Run `just check` for repository changes and the affected component checks.
Visual changes require rendered/live review. A complete local image build is
required for Tier 1 changes (Containerfiles, `build.sh`, packages, initramfs,
kernel arguments, boot, signing, installer) and at the end of a milestone;
documentation, test and app-level edits do not rebuild an unchanged image. The
boot and promotion contract remains in `RELEASE.md`.

```bash
python3 tests/verify_user_experience.py     # the user-experience gate
python3 tests/test_device_plan.py
bash -n build_files/build.sh
just build                                  # Tier 1 and milestone end — catches the real gates
```

A change a person can see or do ships with its line in `system_files/usr/share/moos/whats-new.json`
(bilingual, written for the owner, with a `moos://settings/…` route when Settings can take them
there). That file is how an update stops being invisible: MoOS Settings shows it and
`moos-whats-new-notify` announces it once. `tests/test_whats_new.py` reads every entry the way the
page will; an entry it drops is a feature nobody is told about.

A pull request that touches `Containerfile`, `build_files/` or `system_files/` also builds the
generic x86 image and runs its in-image gates (`.github/workflows/pr-image-gates.yml`; nothing is
pushed or signed). Wait for it: the repo gates cannot see what `build.sh` asserts inside an image,
and that blind spot turned `main` red after a fully green pull request (W5). The NVIDIA and cloud
editions are not built there.

## Pushing workflow changes

The maintainer's `gh` token needs the `workflow` scope to update anything in
`.github/workflows/`. Without it GitHub rejects the push outright:

```bash
gh auth refresh -h github.com -s workflow
```

## What is NOT done — do not claim otherwise

**An optional unit's condition does not make its missing executable verifiable.**
Cloud's Oct17 build correctly refused the shared Android unit: its provider is
deliberately absent there, and `ConditionFileIsExecutable` does not suppress
`systemd-analyze verify`'s executable check. Compose the unit only with the
qualified desktop/NVIDIA provider; Cloud/ARM retain their existing unsupported
engine policy and no dormant dead unit. Both builders check the finished tree;
desktop missing-provider, unsupported reintroduction, global-start and wrapper
negatives must stay fatal. Never install an unsupported engine or hide the
command behind a wrapper merely to pass verification. A passing generic PR
image does not qualify Cloud composition.

**A final image layer can exhaust the workstation after every build gate passed.**
An Oct17 local commit consumed the initial42GiB headroom, reached8.5MiB free,
and Chrome/ChatGPT crashed. Preserve that nonzero parent exit and application
impact; a success line is not image qualification. Budget at least60GiB on the
native writable `/var` for a fresh image/VM lane, including copied rootfs,
temporary archive and retained layers; measure/cache-aware estimates are not a
universal guarantee. Monitor headroom continuously and stop only the owned local
builder with an8GiB reserve. The reviewed cached retry used4GiB/four CPUs and
kept39.75GiB free; its private session helper is not shipped low-space protection.
Inventory `podman ps --all --external`: Buildah containers can pin unnamed cache
layers invisible to an ordinary libpod listing. Wait for the exact owned builder
to stop, check holders, then retire only its recorded scratch/working containers
and exact unused obsolete images after replacement/ancestry checks, without
force. Sync Btrfs before measuring reclaimed space; do not double-count delayed
samples. Retain owner containers/SDKs/backups and signed rollback. None of this
authorizes cancelling a root OS update: its real rpm-ostree transaction can
outlive the user wrapper and must be read independently.

**`setsid` is not a cgroup boundary, and a launcher PID is not its app.** A native
Notepad4 Store job reported Opened and then killed its real window on job exit.
Use the canonical `moai-open --app` user-manager boundary; keep `Type=exec`,
`ExitType=cgroup` and graphical-session stop ownership. The private native
fork/socket control must fail for both old Popen and a helper without cgroup
lifetime, then pass after the caller exits and stop with only its private target.
Manager refusal must never become Opened. A mocked argv is not this lifetime proof.

- **Remote v56 is delivered in the signed `.1011` / ARM `.724` scope.** Source/native input and browser recovery proofs do not close owner phone/WAN endurance. The installed A1 runs immutable Remote without the earlier review override. Unattended capture consent belongs only to `org.moos.remote`, never the empty host app ID. Preserve PIN/device authentication and held-input ownership. New audit corrections still need their own signed delivery; see `PROJECT_STATE.md` and `moremote/ONE_REMOTE.md`.

Being honest about this list is more useful than shrinking it.

- **The install path runs end to end in a VM and on real hardware.** The only reachable
  installer is the MoOS installer (`moos-installer` → `moos-install-to-disk`); the Anaconda
  kickstart in `build.sh` is live-ISO infrastructure that no UI opens. The installer copies
  the image embedded in the ISO offline (a local copy carries no signature attachment) and
  then re-arms the signed origin, so every later update is verified. CI proves the offline
  install and the installed-disk boot on every candidate; the owner's 2026-09-13 USB install
  wrote only its target disk. Installer and boot screens were not all photographed. A
  signature error after install points at the origin re-arm step, not at the copy.
- **Mo AI is cloud-only.** Free models are the default; paid models require an explicit
  choice. Cloud connectivity and provider availability are required. Local model downloads
  are retired; see `docs/MOAI_CLOUD_ONLY_PLAN.md` for fresh-install acceptance gaps.
- **Mo AI's tool loop and fixed Arabic/English action cases have been measured** on
  the station; see `PROJECT_STATE.md` and P3.3 for the results. A second model and
  machine are still owed. `moai-measure-free` ranks models; `moai-measure-actions`
  measures action choice, and neither replaces a live confirmation/cancellation review.
- **App Drop installed and removed a real AppImage on the station.** Remaining
  entry-path, file-manager and watch acceptance belongs to P4.6; do not infer every
  entry path from one install/remove journey.
- **W6 has been reviewed on a MoOS desktop.** The outstanding Store foreground-job
  and wider locale/scale evidence is recorded in `PROJECT_STATE.md` and the plan.
- **Deliberate rollback is not proven on hardware.** Source now has automatic boot
  fallback (`moos-boot-assess`, P1.2) and a disposable-VM rollback harness (P0.4), but no
  bad candidate has been rolled back and forward on the physical station.
- **Audio/Bluetooth/Wi-Fi/suspend/multi-monitor** have not been verified on hardware other than
  the maintainer's desktop.

`docs/DEVELOPMENT_PLAN.md` is the single list of open work and the current
milestone order. Work it in milestone batches: finish a task,
attach its evidence, update the current state, and continue with the next one in
the same cycle. Stop only for a real blocker — the owner's hardware, a
credential, a reboot, a failing safety gate — and say what it is. Never claim a
task is done without the evidence its row requires.

The Settings native review harness runs source QML without installing user
overrides. Platform ownership and implementation order live in the development
plan.
Hardware identity for Settings and Mo AI belongs to `usr/lib/moos/moos_hardware.py`;
keep GPU classification with `moos-visual-tier` and cover consumer agreement with executable fixtures.

**A private bus can still activate services in the owner's runtime.** Putting HOME/XDG overrides after dbus-run-session isolates its child but leaves the bus daemon with the owner's paths. V3's first private greeter test activated document portals against the real FUSE mount; new Chrome launches then failed because doc/by-app disappeared. Set the private environment before starting the daemon, verify its selected HOME/runtime through its DBus PID before compositor mutations, and preserve the owner mount before/after. Keep the original launcher failure, targeted document-portal recovery and successful canonical launch; an isolated no-repro is not a cure for the real greeter screenRemoved core.

**An enrolled finger and locker match do not qualify the login greeter.** V3 retained enrollment across reboot, but its vendor greeter used password-auth, which authselect intentionally keeps password-only. Keep vendor authentication backends and account/password/session rules; derive greeter-only local authentication only through the reviewed desktop-image configuration, preserving custom PAM overrides and password fallback. Require real greeter prompt/match/session return, then cold-login acceptance; a CLI verifier or lock match is a different path. Battery charge caps likewise require a real firmware API or the documented BIOS setting; never invent a sysfs/EC write.

**A PCI-only driver scan cannot qualify a tablet.** The physical V3 exposes
`SMOCF05` as an unbound ACPI/I2C client while its PCI devices are healthy and
SensorProxy reports no accelerometer. Keep that measured missing-binding case
in `moos-device-plan` and its private-sysfs controls. Do not label every I2C
adapter or driverless USB vendor interface broken: libfprint uses userspace.
Diagnostic detection does not establish touch events, fingerprint verification,
rotation or signed driver delivery; record each separately.

**An active application unit does not identify the window left on screen.** ISO39082792111 installed offline and accepted ordinary login, then failed Themes close after seven completed app journeys. Its old failure kept neither a post-close frame nor the named cgroup's tasks; a private native offscreen close passed and did not explain it. Stop the finite input resends before observing the failed window, bound read-only diagnosis to that authenticated fixture user's unit, and preserve the original nonzero verdict even if capture or diagnosis fails. Keep both real close assertions and their75s budgets. Do not kill a helper, drop cgroup lifetime, infer a root cause or promote the other passing proofs to make this failure disappear.

The observer in diagnostic39086687915 did preserve the closed desktop, but its first unit query inherited the wrong SSH runtime/bus and was refused. A matching UID is not the native user-manager environment. Pass that UID's exact runtime/bus explicitly, and retain a failed metadata read as nonzero even when the following journal read succeeds. An unavailable task list is never an empty cgroup or proof of its cause.

**Killing a status collector does not kill its probe.** Corrected diagnostic39089750710 read MainPID0/ExecMainStatus0 after the Settings window closed, but bluetoothctl still held its cgroup. Give only the read-only collector a new session/group, verify its leader before signaling that group, and preserve independent mutation units. The native control must reproduce the old orphan, reap fixed descendants and leave a separately owned change alive; both image builds execute it. Never change the app launcher back to main-PID lifetime or relax the ISO close deadline to hide an orphan.

**Independent review windows still share the workstation memory budget.** The first512MiB-bounded Oct18 full check was OOM-killed while the Store walker launched all private windows concurrently. Run every existing variant and planted-error negative sequentially; keep their assertions/deadlines. A capped test failure is a failure, never a full-gate success, and does not authorize closing owner apps or weakening the memory guard.

**A drop-in does not create its unit.** Native ARM .804 had the shared app-update drop-ins and helper but neither service/timer base, so both scopes had no scheduled updates while self/post checks passed. Supply both complete pairs in the shared overlay, enable both real timers and verify their finished units, providers and wants in both builders. Preserve Store opt-out/locking, metered-network refusal, delayed idle work and the separate signed OS updater. The first verifier accepted a wrong Timer Unit, an extra false ExecCondition and a property name inside a fail-open comment; require the matching service and exactly the reviewed condition, and keep all three failing controls. Private-root enablement and native recording controls are not signed delivery; local /etc compatibility copies need exact replacement/retirement proof.

**An active indexer can still address the same file twice.** On the Oct18 physical boot, content creation worked, while an atomic save retained both old and new document IDs and deletion left results behind. Native `balooshow6` showed the same HOME inode but different database/filesystem device identities. Use alphabetic content markers absent filenames and ordinary create/atomic-save/delete events; a forced index or one successful query does not prove the lifecycle. Preserve the complete old derived index offline with no readers before any fresh derived rebuild; never edit raw LMDB or delete documents. Keep display-start aborts in the boot journal and the bounded identity readback's malformed/empty/mismatch/always-success negative controls. A same-boot repair is not cold-boot durability, and this observation does not establish why the historical filesystem identity changed.

**A killed index reader can fill the disk.** On Oracle Dec16 a `timeout` killed `balooctl6 status` mid-read. Its LMDB reader slot pinned one snapshot, and Baloo 6.32 runs `mdb_reader_check` only when baloo_file opens the index: a full check's file churn grew the 3.0 GB index to 76 GB, /var reached zero bytes free and Chrome crashed. Never run a tool that reads an LMDB index under a killing timeout; read the index size with `stat`. `moos-index-policy --release-readers` applies LMDB's own check every quarter hour while Baloo runs and never releases a live reader; keep its real-liblmdb old/fixed control. Fedora ships the library only as `liblmdb.so.0.0.0`. Deleting that derived index without a copy was an exception forced by zero free space, not a new rule: preserve the old index first whenever space exists.

**Zero failed units and a green postcheck are not zero process crashes.** Native1072 passed35 hashes/54 selfchecks/55 postchecks and cold search, yet the login greeter faulted in QtQuick ListView destruction through screenRemoved and the owner Remote failed to bindlocalhost8765 while the old greeter Remote unit was still active. One managed Remote retry recovered; retain the actual core/exit and account/unit timestamps. Read coredump metadata without exporting cores, credentials or provider state. Require isolated screen-removal and real private socket/handoff negatives before a repair; never hide this with a journal reset, PAM change, arbitrary port or speculative theme/graphics policy.

**A second shortcut is not a UI redesign.** The owner explicitly rejected adding compact Workspace and Control Center buttons beside the MoOS mark: both destinations already exist inside Home and native shortcuts/gestures. Keep one compact launcher entry and one tooltip; improve the existing composition and its actual input/scale/theme behavior. Preserve the real Home destinations and native KDE owners. A visual review that lands on the covering editor is a failed capture, never desktop evidence; do not type into an owner window while it is being used.


**A native widget may be embedded in a binary.** Plasma6.8 offers calculator from a Qt applet plugin while `kpackagetool6 --show` reports no filesystem package. Keep both package and exact validated Qt applet metadata availability checks; metadata inspection must not load/instantiate executable plugin code. A successful metadata read is not a working preview: retain actual `plasmawindowed` load/input and canonical route evidence separately. Local compatibility launchers remain exact owned previews, not signed delivery.

**A preview package link may resolve outside its own root.** Native stable digital-clock preview was blank because the owned shell preview linked66 resources to immutable `/usr`; KPackage correctly refused those paths. Preflight the exact owned link destinations and bytes, use identical in-package files for the live preview, and retain the old refusal. Never relax package path safety or count a calculator-only success as acceptance of compact-expander widgets. The fixed clock renders and opens its actual calendar; blank unconfigured weather and a separate memory-widget controller failure remain unaccepted.

**A ready KCM marker is not an executed new verb.** The first scoped preview executor path contained Arabic while the fixed backend converts its constant path from Latin1. Its page rendered but no action reached the helper. Keep product fixed `/usr` paths; a live compatibility bridge must use a documented ASCII-only path, exact source bytes, a real loaded-library readback and actual pointer on/off/state verification. Restore the canonical build and stop only owned preview processes afterwards.

**A raw appearance export can omit inherited selectors.** The actual V3 partial kdeglobals omits ColorScheme/Icons.Theme while kdedefaults selects Bloom. Preserve the seven native export inputs and effective owner precedence; fill only those two selectors in private frontend snapshot storage and refuse failure before KAuth. Keep actual KConfig old/fixed/owner/input-preservation/storage controls and unchanged auth/helper/daemon bytes. A directory-copy exit0 once selected stale SDK proof inputs: compare exact selected hashes and require executed markers. A reused older compiler can establish a scoped native KCM journey, never canonical new-provider RPM/image qualification. Do not overwrite a mapped KCM or stop pending authentication to switch versions.

**An empty package migration marker is still unknown until its creator is proved.** Fresh stable compose refuses var/lib/.ssh-host-keys-migration after native OpenSSH14-to16 upgrade. Retain the pristine input and native refusal. Admit only an empty owned single-link644 marker under the exact reviewed x86 package/NVR/source, POSTIN, immutable unit/script and matching RPM payload; any host-key name, content, creator drift, override or mount remains a refusal. Validate all transaction state before unlink; preserve general owned_path and identity gates. The exact Atomic local-prefix mapping also applies to this systemd override location, never arbitrary aliases. A read-only post-failure authority preflight is not a complete fixed transaction/image.

**An administrator prompt can outlast a default D-Bus request.** Actual native sync emits NoReply at25s while Polkit remains open. Preserve that result and use the native frontend Action timeout with a finite5min bound for save/sync/reset, retaining every action/helper/argument and error/cancellation path. A pending dialog, no failed unit or syncAttempted signal is not success; require the exact mapped KCM and a terminal numeric job result. Even0 needs destination readback: the native file writer can ignore open failure. A pkexec child's stdout belongs to its root session scope; a launch description containing the literal marker is not executed evidence. Native save may drop commented-only default groups; compare effective account/autologin/session entries separately from serialized comments, and never claim bytes unchanged when they are not.

**A newer native engine API is not portable to the older edition.** ARM6.7.5 compiles the appearance module but correctly refuses a contract consumer using6.8 globalEngine/header. The reviewed6.7 greeter owns SharedQmlEngine and its native startplasma sets the KDE platform theme; its real attached owner is PlasmaDesktopTheme.6.8 uses globalEngine/KirigamiPlasmaStyle/PlasmaTheme. Keep each actual API/owner assertion and the same palette, Complementary, custom selection, raster, persistence and administrator negatives. Do not force a QML style, accept BasicTheme or skip ARM. Require actual loaded old package libraries for private replay and matching final installed libplasma version in the image receipt; an x86 legacy replay is not native ARM or physical login acceptance.


**A sibling stage does not supply the private bus.** Native ARM08c5 compiles the corrected6.7 appearance consumer, then fails before its first journey because the bare kcm-contract stage lacks dbus-daemon. The logout stage already installed it, but stages are independent; x86’s desktop base hid the omission. Declare the private bus plus actual KDE platform/desktop-style owners in both contract stages. Keep the real native two-process journey and final receipt gate; never substitute the owner’s bus, skip ARM or infer closure from an enriched SDK.

**A current SDK alias is not an available archive.** Signed1105 fails both Linux/Windows setup before compile/tests: aka.ms selects a dotnetorigin archive returning409 while the identical current SDK is200 at Microsoft’s official builds CDN. Preserve both native failures and endpoint controls. Resolve the supported10-channel metadata to an exact stable SDK for the unchanged pinned installer; retain security updates, bounded reads, output validation and all native tests. Require actual Linux/Windows install/build proof, not a HEAD request or dry-run alone. Never rerun the failed job, install an older SDK silently, waive Remote tests or promote the refused cohort.

**A parsed workflow need not publish any check.** The first SDK-bootstrap fast workflow placed runner.temp in job-level env, where GitHub has not assigned a runner and rejects the file before creating PR jobs. Move that value to the actual setup step. Keep the real old actionlint negative, corrected native fast-workflow positive and actual Linux/Windows journeys. An existing queue key unsupported by a validator is a separate baseline diagnostic; never remove the release queue or add a broad ignore to make lint green.

**A failed transfer is not a new dependency digest.** Keep the Kawkab0.501 pin when using its exact official asset API. MoPlayer preflights a complete SHA256-verified mimalloc archive before the unchanged plugin MD5 check; HTTP errors, partial/corrupt bytes and unknown links remain refusals. Preserve first build/test failures and contrary native controls; a quiet or CPU-limited pass does not establish the cause of a concurrent-build timeout.

**A named Arabic face still needs its Latin partner.** A real LibreOffice PDF used DejaVu for361 em dashes while correctly embedding Meyar Arabic. Preserve that native old/fixed control and the source document. Extend the existing named-only pairing owner; keep exact delivered policy2 bytes/recovery, cache generations, personal order and generic defaults. Fontconfig metadata alone never proves rendered family selection.

**A native integer signal is not a flags GValue.** Flatpak1.18.4 registers
operation-done/error as G_TYPE_INT while GI annotates flags; real Store installs
warn and connected callbacks lose every nonzero bit. Keep native0/1/3 old/fixed
controls, cancellation and per-instance callbacks. Use the original native
Transaction virtual handlers and its GInitable lifecycle; never suppress the
warning, bypass the Store, continue fatal errors or patch global introspection.
An initialized empty native run proves construction, not app installation.
A healthy future vendor old-control no-repro is retained explicitly. Both image
compositions require all installed native cases without skipped acceptance.

**A read-only review can hide a build-state write.** Keep -B/-s when a native
proof re-executes Python into its private HOME/XDG profile. Require the child
flags and an unchanged canonical cache inventory on a writable private image;
never count an ignored read-only cache-write error as proof of no writes. Keep
the first stopped source check and do not infer its exit from collected-unit
defaults. No installed owner profile or repository label is changed by review.


**A popup can restore focus after the next control requests it.** Native Store
ar10/2.5 first refused its final keyboard filter check. Quiet and1200ms exit
controls pass; a360ms exit reproduces old1/fixed0 while Qt returns focus to the
previous grid between transfer and key. Wait boundedly for actual popup closure,
then require the actual native keyboard target and unchanged real row assertion.
Keep normal/late contrary controls, the executed wait-removal negative and the
first full refusal. The original lacks focus state: this timing class does not
identify every earlier intermittent failure. Never extend a budget, weaken the
input assertion, or change owner motion/security policy to make it green.

**A Fontconfig match is not a Chromium painted font.** Chrome157 native CDP
still paints DejaVu Arabic for named Meyar Sans/Mono under policy3, while the
same private Fontconfig query selects Meyar Arabic. The exact upstream fallback
path uses a locale font set without the original family. Generic preference
prototypes also fail later personal precedence and fixed-cell acceptance; keep
those refusals and do not ship them. Require actual glyph-family readback,
personal/generic/mono controls and owner-config preservation before a wider
font-default change. Private headless pixels are not installed desktop input.
Native host Electron uses that family-less locale set too: an English-UI VS
Code renderer mapped PakType Naqsh for Arabic. Only a pattern with no family
value becomes generic sans-serif (named and generic requests are unchanged);
keep the old-policy control that reproduces the non-Meyar choice.

**A failed service-manager query is unknown, never zero failed units.** Both selfcheck and post-update checks must retain the manager command exit before parsing one plain, locale-stable snapshot per scope. Keep partial-output/nonzero, malformed-success, real failure and exact crash-handler-only controls. A healthy current snapshot never clears earlier greeter crashes or driver errors, and testing source helpers does not update immutable installed helpers.

**A JSON string is not a CMake argument.** The actual Arabic checkout made the native archive fixture emit invalid `\u` escapes before any HTTP request. Use literal native bracket arguments with a noncolliding delimiter, and exercise Arabic, `${...}` and bracket bytes through the real CMake parser while preserving every transfer failure/digest assertion. Never rename the owner checkout or weaken the archive verifier to pass a fixture.

**An inherited app library is not an installed ABI failure.** The engineering shell resolved notify-send against OpenCode’s bundled libnotify and refused a missing activation symbol. The unchanged native user-manager launch succeeds with the immutable library. Retain both resolved paths and actual pixels; use the existing desktop launcher and never overwrite system libraries or weaken loader/security policy to repair an application-scoped environment.

**A curated palette does not erase personal tray preferences.** The actual Quiet Glass Light journey retained empty shownItems/spacing2, while changed-only native appearance detection caused a false canonical tray refusal. Session health may validate every installed counterpart without demanding an unrelated font/colour edit; keep reconciliation’s changed-only meaning and strict apply/image checks. Preserve the actual old/fixed native observations, missing-component/invalid-setting controls and unchanged deadlines; do not force the owner’s tray to match defaults.

**A qualified new palette can invalidate an old native sample.** ARM’s actual native appearance owner painted Quiet Glass192436 correctly while the original C++ contract still required Aurora172236. Keep that image refusal and the executed old/fixed source controls. Update only the reviewed fixed sample, preserving same-style personal colours, native Qt/KDE palette/icon owners, image pixels and every authority/negative control; never derive the expected sample from the observed painting or extend its budget.

**A healthy live panel still needs protection in the revision migrator.** Selecting a curated Light palette made changed-only appearance detection false; the original boot block would call canonical bar apply over a valid personal tray. Retain actual guarded old-write-attempt/fixed-no-write controls. Before that write, the existing migration owner may preserve only a layout whose installed components and original live session validator pass. Keep personal-theme behaviour, structural repair, strict apply/image checks and every failed/unknown probe distinct; this guarded branch proof is not a full cold boot.

**A design language does not rename the locked family contract.** a5’s actual local/ARM images refused Quiet Glass package names where the identity gate requires exact MoOS UI/Aurora names. Keep those first refusals, restore the original names in generated source and leave all three identity gates unchanged. Source preflight reads the original authoritative name table, not a second allow-list. A no-delta QML/SVG fingerprint record is not a refusal; metadata generations still need their reviewed cache revision.


**A detached control process is not a graphical application owner.** Native Nov11 control
launches lost their child when the short caller unit ended and inherited its C locale.
Use the existing canonical app launcher, retaining cgroup/session lifetime and a waiting
client for the finite early-error observation. Keep the actual old-dead/fixed-alive,
manager-refusal, missing-helper and native0/7 controls plus the real immutable Settings
Arabic journey. A scoped source PATH is development evidence, never signed installation.
Display-connection journal failures remain fatal, but a message alone does not identify
startup or prove a restart: the native30 Chromium-owned failures occurred at+1563..1571s.
Preserve those failures and refuse unavailable/partial journal queries.

**A relative XDG path can load the installed frame instead of the reviewed source.** Resolve private HOME/data/config paths before starting KWin, retain copied asset hashes and require the actual native title extent to match the declared bar. Gtk allocations can precede its first managed Wayland buffer: wait boundedly for the actual caption set before placing/maximizing, and preserve the empty-window refusal. A pixel-sized icon is not its input extent; qualify both on real native owners.

**An upstream signature append changes a whole-file kernel digest.** The stock7.3.4 RPM kernel and final base retain identical executable/non-certificate bytes and the original signature, while the base appends one Universal Blue PE certificate. Keep exact source-manifest/layer/blob and original-RPM readback, every certificate extent and the complete final hash. Production admission still compares one exact full-file digest; never generalize PE normalization into acceptance or infer machine trust from certificate subjects.

**A preflight is not an atomic file publication.** A real late-editor control overwrites GTK4 personal CSS after the shared snapshot check while the old helper reports success. Retain actual displaced bytes with native no-replace/exchange, publish assets before importing stylesheets, and remove imports before retiring stylesheets. Preserve late-create, late-save, unsupported-primitive and per-file rollback conflicts; one conflict must not strand other owned writes. Keep recovery copies and report their paths when current bytes differ. The existing appearance lock coordinates its participants, not every external editor.

**A catalogue-relative icon is not an absolute RPM payload member.** The unchanged catalogue gate refused an absolute icon while the native index/helper refused its relative form. Keep those original refusals; carry the bounded relative icon through the index and resolve it only under the already-admitted app root, retaining canonical/traversal/control-character refusals and historical absolute direct-helper callers. Source controls and a restored user launcher do not make the fix part of the booted signed image.

**A pinned extension is not excluded from the official bulk CLI updater.** Native Code1.145.2 updated pinned Codex26.1007 to26.1021 despite pinned=true; retain that actual selection/refusal and the Flutter update. Compare actual selected versions after bulk work, and recover the qualified official version through the native extension manager. Never patch its database, replace credentials or terminate an active engineering session to manufacture compatibility.

**An accepted TCP connection is not a started TLS handshake.** The native private greeter reset fixture sometimes returns curl7 instead of35 even with four accepted connections, no fixture errors and a live listener. Observe the first TLS handshake record within the existing bound before sending RST; retain strict35, four connections/four records, zero errors and no source admission. Keep the plain-connection negative and original refusals. Never widen the accepted production status, retry budget, digest or signer to hide a fixture-phase race.

**An opposite preference pulse is not a failure-safe notification.** Native KConfig fault controls leave Active reversed when the desired write fails. Replay only the existing fixed NightColor ConfigChanged byte-array notification after requested writes; retain typed KWin enabled/mode/available readback and explicit write/emit refusals. A private host6.32 watcher reload is separate from installed on/auto or physical colour acceptance. Preserve the malformed-signal replay timeouts from both source and native producers; a valid-channel proof does not diagnose or qualify their recovery.

**A notify flag is not a delivered notification.** kwriteconfig6 --notify sends KConfig's ConfigChanged and exits without flushing its D-Bus connection: on kf6-kconfig6.32 under CPU load 3/300 signals never reached a private bus, while busctl delivered 300/300 of the byte-identical a{saay} signal. moos-control left 16/300 setting writes unannounced while reporting success; Mira's native proof failed once in CI with the same symptom, which a writer shim that drops --notify reproduces deterministically; that proof keeps the shim as a must-still-publish control, and its copy without the resend fails with the CI message. After a fixed-key write and its readback, resend that native signal through busctl, best effort (moos-control kconfig_notify; moos-visual-tier never under a fake root): a sender that reaches no session bus has no desktop to tell and must not fail a verified write or stop a caller between two writes. A GVariant b"" literal adds a NUL and is not the same signal. Keep the lossy-writer, unpublished-write and bus-less write controls; never answer a lost notification with a longer wait.

**A reopened fixture is not the same native popup.** Native PlasmaWindowed reparents fullRepresentation after expanded changes; retain the original AppletPopup owner through the private host lifecycle and refuse another actual window. A restored KAStats snapshot can precede GridView row layout: require native polish/render plus current canonical delegate identities before acquiring input references. Synthetic touch must reach native frames before release, retain hover/cancel/order guards and clean up through the original window. Preserve the old touch/window/layout refusals; do not alter product DragHandler or infer physical acceptance. Freezing a running Buildah cgroup caused its runtime to refuse paused status: retain that operator-induced build failure and schedule heavy qualification sequentially instead.

The system tray loads plugins through `extraItems`. Verify every declared provider in each finished image, including plugins whose visibility is automatic or hidden. An archive can also ship extension demo images larger than its product icon. Preserve declared icons first and keep fallback icon extraction inside the existing App Drop installation transaction.

**A renumbered base account moves installed ownership.** fedora-bootc 44.20261119 added static rpc/sshd/dbus groups and moved passim/coredump/oom IDs; the pristine ARM gate refused the unreviewed bodies. Register only the exact new bytes with old/fixed native controls, keep the old bodies refused, and inventory installed files owned by every shifting ID. A systemd StateDirectory owner may re-own its tree; anything else needs an explicit migration.
