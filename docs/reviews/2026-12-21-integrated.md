# December 21 integration on the V3

Signed 1239 on Wayland, 2560×1600 at 145%, with signed 1216 available for
rollback. The earlier [Island review](2026-12-21-island.md) covers the 219
session. Revision 220 integrates the panel history action and media gestures
from #364. It keeps preview, writing and safety states in the same compact
footprint. The native tray change requires its rebuilt package.

## Animated boot

The owner archive contains one 1920×1080 25 fps H.264 preview, 80 frames,
SHA-256 0b84f46d649deae963f55d77d8da5320e7120dba04a566d3cb1bf51151038443.
The device's installed theme matched the dff34e30 theme byte for byte.
The three drops, glass, lettering and greeting are already native sprites.
The reference predates the updated Arabic lettering and December idle cycle.
The old composition script failed to parse the current emblem geometry.
The repaired preview evaluated the actual callback at 25 Hz. Before this
change the 740×660 centre crop across the 80 frames measured SSIM 0.972
against the reference. This comparison measures a composition, not DRM output.

The shared theme now pulses the mark in place between 86% and 100% as the
glass brightens over 80 ticks. It retains the finite entrance, no extra
assets or refresh-time scaling, prompt, quiet farewell and immediate quit.
Run `python3 artwork/preview_boot_animation.py --out /tmp/scene --frames 126`
in a private review directory. Generic, NVIDIA and Cloud share build.sh.
ARM and ARM recovery have independent builders. Each runs the existing
verify_plymouth_initramfs.py on its own image. A serial console cannot
display graphical animation. Actual boot and signed promotion remain separate.

## Regression controls

- The new Mawj recovery path initially reset a healthy unit too. The journal
  trap rejected the extra write. Only failed units now request reset.
- Plasma Keyboard 6.8.4 with Qt 6.11.3 intermittently aborted on standalone
  refusal, including with the preceding keyboard source. Memcheck found
  eight invalid accesses in two contexts during Qt pixmap cache teardown.
  Starting directly in Breeze passed 20 launches but lost the original
  delayed-theme negative. The private probe instead starts in a bare
  KeyboardStyle with no pixmaps. Plasma itself still switches to Breeze.
  The native suite passed all 55 tests including the original null-theme
  draft, planted constant and crash refusals. Memcheck reported zero errors
  on the clean probe. The user session and keyboard process are unchanged.
- [Exact CUPS review](2026-12-21-cups-2421-3-review.json) for the original
  image refusal. No installation or printer test is implied.

## Installed review of 220 and narrow Mawj

V3 Plasma 6.8.4 loaded the 220 Island and clock through the same shell-only
review method. After checking the old manifest, the 287-byte drop-in now
selects `$XDG_RUNTIME_DIR/moos-island-20261221/review.ZqhWJ2`. Its 32 files
total 880252 bytes. The local manifest including the drop-in is
`~/.cache/moos-island-review-20261221/live220.sha`, SHA-256
`3788d0e0ea890b5ea5e33fa99f6ddfe8a4d0e140891cdc51be9b248127695b0a`.
The previous prefix is outside discovery. Both expire with the runtime
directory. Follow the earlier retirement procedure using the new manifest.
The embedded tray is still the immutable 1239 plugin. Verify the rebuilt
plugin, unread shortcut and exact applets together on the new signed boot.

A real Arabic notification showed summary, complete message, History and
dismiss. The opened Island showed Mawj and its actions. The bar matched
UPower at 48%. The shell consumed zero CPU ticks during a three second quiet
sample and 23 ticks during notification arrival plus screenshot. These short
samples do not predict frame rate. The isolated tab check initially timed out
at sample zero with accessibility enabled. All eight reduced-motion cases
passed with the private accessibility bridge disabled. Desktop accessibility
preferences were unchanged.

A private GTK4 measurement of the actual Mawj window used a synthetic
63-character hostname, URL, QR and warning. Its minimum width fell from
1043 to 286 logical pixels after wrapping long words and status values.
An injected refresh failure hid both the stale QR and the stale URL.
The sign-in flow retains ownership of its own challenge during refresh.
The diagnostics withhold a link for an expired local key, even if a proxy
is configured. A healthy local key with an expired peer keeps the link for
the other devices. This is separate from physical iPhone renewal.
