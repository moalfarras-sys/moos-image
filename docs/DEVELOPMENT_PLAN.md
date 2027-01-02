# MoOS development plan — current execution backlog

Updated 2026-12-29. Start with the [active batch](#active-delivery-and-acceptance-batch)
for the next checks and [ordered execution](#ordered-execution) for milestones M0–M5.
The P0–P6 rows below hold each task’s acceptance criteria.
[Project state](../PROJECT_STATE.md) records measured results. [Agent instructions](../AGENTS.md),
the [engineering skill](../skills/moos-engineering/SKILL.md) and the [release contract](../RELEASE.md)
define how to qualify a change. Dated entries below preserve earlier evidence.

## Product direction and success criteria

**هدف MoOS:** نظام عربي متكامل وجميل وسريع للحاسوب والجهاز اللوحي، يشغّل
تطبيقات Linux وWindows وAndroid من تجربة واحدة، بخط مِعيار وواجهة متناسقة
ومتجر غني وتحديث موثوق. الطموح هو المنافسة عالميًا؛ إثبات التفوق يحتاج
مقارنة منشورة بعتاد وأحمال متكافئة، وليس عدد الميزات أو وصفًا تسويقيًا.

Build on the existing signed OS, KDE/Qt/KWin/Wayland, app engines and native
services. Prioritize daily usefulness, correct Arabic, coherent interaction,
responsiveness, application compatibility and recovery together. An installed
runtime, a larger catalogue or a new wallpaper does not close a product journey.

| Product outcome | Acceptance that changes its status |
| --- | --- |
| Arabic identity and text | Distinctive OFL-derived Meyar with retained licences; native joining/stacked marks, mixed RTL/LTR, IPA/extended characters, editing and terminal cells; meaningful fallback for other scripts, without promising every Unicode sequence in one font |
| Beautiful daily desktop | Connected login → launcher → app → files → Settings/Store → lock/power journey, coherent light/dark materials and icons, legible small text, keyboard/accessibility and reduced motion; before/after installed pixels plus owner feedback |
| Three application ecosystems | One Store/App Drop lifecycle with honest per-app/version/architecture/GPU evidence for Linux, Windows and Android; runtime availability is separate from successful use |
| Fast and durable operation | Workload-stated boot, launch, frame pacing, PSS/CPU/wakeups, thermal/battery and pressure measurements, repeatable baseline and regression budget per hardware tier |
| One integrated system | Existing native owners and versioned API contracts; visible pending/failure/cancellation, actual state readback, preserved user data and no competing executors |
| Trustworthy delivery | Matching source/artifact evidence, all edition-specific boot gates, signed promotion, installed readback and working recovery |

## Active delivery and acceptance batch

### ترتيب التنفيذ بقرار المالك في 29 ديسمبر 2026

هذه مراحل قبول ضمن P0–P6 على الأجهزة الفعلية لكل نسخة. ابدأ بأول مرحلة مفتوحة، وسجّل
ما اختُبر والإصدار والمانع والخطوة التالية في [نقطة الاستئناف](RESUME_AR.md).
طلب المالك بدء الأداء الآن وتأجيل اختبار صورة موج وعودتها لوقت لاحق. يبقى قبول الاسترداد مفتوحاً.
لبقية المراحل انتظر قبول المرحلة الحالية. لا تمنح اعتماد جهاز من نتيجة جهاز آخر. لا تُنشئ نسخة نظام أو محاكياً
للتطوير. تبقى فحوص الإصدار والتوقيع والاسترداد إلزامية.

1. **الاستقرار والاسترداد (P0.4 وP1.2 وP1.5).** افحص حالة موج
   على جميع النسخ (سطح المكتب وNVIDIA وARM وCloud) مع إبقاء الجلسة الحالية متصلة. افحص بدء الجلسة
   والخدمة ومؤقت المراقبة والمسار الخاص واستجابة موج وجاهزية الإدخال.
   اختبر الإلغاء وإعادة الاتصال دون إيقاف الخدمة أو الخروج أو إعادة التشغيل.
   لا تعتبر وصول الجهاز الحالي دليلاً على أن جهازاً ثانياً يستطيع العودة.
2. **الأداء (P5.1 وP5.4) — بدأت بقرار المالك.** قارن 20 محاولة لفتح الملفات
   والبحث والتبديل تحت حمل الخلفية وفي الخمول. سجّل الوسيط والمئين 95 وضغط
   المعالج والذاكرة والقرص، واختبر جدولة المهام والتنظيف دون فقدان بيانات.
3. **سطح المكتب (P2 وP4).** اختبر مِعيار والاتجاهين والتباين والحركة وشريط
   المهام وترتيب النوافذ باللمس والفأرة ولوحة المفاتيح على المقاسات الفعلية.
4. **الإيجنت (P3).** اختبر منح الصلاحيات وإلغاءها والإيقاف الفوري وسجل
   الإجراءات، وتحقّق من رفض الإدخال بعد القفل أو تبدّل النافذة لكل عميل.
5. **الكلاود (P1 وP5 وP6).** اختبر استئناف الجلسة وتعدّد الأجهزة، وقارن
   بكسلات KScreen وإعداد الإرسال والإطار المستلم والكمون مع تغيّر الشبكة.
   آخر بند فقط هو شاشة الدخول لجميع النسخ، مؤجّل بقرار المالك في 29 ديسمبر.
   لا يوقف المراحل السابقة. يلزم بديل مستقل وموافقة المالك عند التجربة
   والتحقق من التوقيع ونسخة الرجوع بعد الإقلاع.

**23 ديسمبر · V3 · P5.3** أقلع 1256 مع 1253 للرجوع. [لوحة اللمس وحول النظام](reviews/2026-12-23-tablet-about.md). تحقّق من اللمس الفعلي بعد فصل الغطاء مع المستقبل وبدونه، ثم أعد توصيله واختبر مدخل معلومات النظام بعد الإقلاع الموقّع.

**23 ديسمبر · V3** أقلع 1253 وبقي 1239 للرجوع. اختُبر [مِرصاد](reviews/2026-12-23-mirsad.md) محلياً. بعد التحديث الموقّع تحقّق من تشغيل النسخة المدمجة من المتجر والاختصارين، وجرّب اللمس ونقل ملف تجريبي بين قرصين.

**22 ديسمبر · V3 · P5.1 وP5.7** [إدارة الطاقة وفحص الأجهزة](reviews/2026-12-22-v3-power.md). تحقّق من تشغيل الجلسة بعد إقلاع موقّع بلا مهام محذوفة، وتفرّد بوابة شاشة الدخول باسمها مع موج المعطّل والمفعّل، وبقاء الشاشة مضاءة على الشاحن، واستمرار إعدادات البطارية والقفل. اختبر منفذَي USB بعد عودة المتحكّمَين إلى العمل مع ملحق فعلي.

**21 ديسمبر · Oracle** نجح الفحص المعزول لقارئ السمات الفارغة على 1195 و1191. بقي قبول الحزمة الموقّعة ومسار التحديث والرجوع. إصلاح الجزيرة 221 فوق 0c011051 ينتظر بناء الصورتين واختبار لوحة فعلية مع وصول الإشعارات. احتفظ بفشل البناء 50795191297 وباختبار غياب اللوحة.

**21 ديسمبر 2026 · يعمل V3 على الإصدار الموقّع 1239 مع إمكان الرجوع إلى 1216. [دفعة الجزيرة وموج وشعار الإقلاع](reviews/2026-12-21-integrated.md) قيد الاختبار.**

| الأولوية | الاختبار المفتوح | متى يُغلق |
| --- | --- | --- |
| M0 · الإصدار (P0.2، P0.6، P5.7) | اختبار دفعة 21 ديسمبر وصور الإقلاع والاسترداد المستقلة | بناء موقّع من المرجع المراجع وإثباتات الإقلاع والتثبيت والترقية وإعادة فحص الجهاز |
| M1 · الإدخال والنوافذ (P2.8، P2.18، P5.3) | مع لوحة مفاتيح فعلية، اكتب في تطبيق عادي وافحص اقتراحات الجزيرة. افصل الغطاء وأعد توصيله والخانة نشطة. جرّب إطارات النوافذ باللمس بعد تدوير الشاشة. | تُحدَّث الاقتراحات للكلمة الحالية وتختفي عند تغيير التركيز أو الانتقال إلى كلمة سر. يظهر شريط الأدوات مع لوحة الشاشة عند فصل الغطاء، وتظل مقابض الإطارات قابلة للمس في الوضع العمودي. |
| M1 · الملفات والتطبيقات (P4.1، P4.3–P4.5، P5.6) | انسخ ملفاً باسم عربي ولاتيني من وسيط خارجي، ثم افتحه وأخرج الوسيط بأمان. افحص أيضاً وسيطاً للقراءة فقط. جرّب تطبيقاً يومياً من كل من Linux وWindows وAndroid عبر المتجر. | تفتح النسخة المحفوظة بعد إخراج الوسيط. تُسجَّل نسخة كل تطبيق ومعماريته ونتيجة تثبيته وتشغيله واستخدامه وتحديثه وإزالته. |

### Recent evidence

Nov25, V3 development branch. With an attached hardware keyboard, the device
policy suppresses automatic key rows. Device tools stay accessible from the Island
and from the Touch Bar when the input panel is open. Both use the same KWin window search through KRunner,
System Settings, Mira and active media player actions. Detaching permits the bar
above the full native keyboard. The
desktop panel follows KWin posture and keyboard visibility preferences. An
unknown posture or a protected field keeps the full keypad. At 1200×800 the
native Wayland mask changed from 52 to 292 logical pixels and back, including
the manual keys and settings journeys. In a strict form the released Arabic
layout left the field empty after ten presses. The reviewed layout entered
0123456789. Check cover hotplug again on the personal session and signed image.
The Places and Mira work uses the existing Dolphin, Plasma and Mira services.
In a private V3 Plasma session the Arabic device pane painted four 99×52
logical-pixel targets. The English light portrait pane returned to search with
reduced motion. A private GStreamer player paused and resumed through Plasma's
MPRIS owner. Invoking Overview crashed the private GPU-backed compositor. The
device button uses KRunner’s Windows provider to find an existing KWin window.
A private KWin run kept both halves and four quarters inside the
48-pixel panel margin after rotation, 125% scale and restoration.
On the physical V3, four independent applications occupied four quarters and
returned to two halves when two closed. A separate native decorated-window
control refused the old minimum-size calculation. Preserve the 1187 receipts
and boot rollback while qualifying this batch.

Nov24. PR328 (a6577cd8) reached signed production on x86 and ARM. V3 booted
1187 with the expected signed digest, a working file search and 56/56 post-update
checks. The open PR tips for the Arabic theme names, glass, quarter layout and
Meyar variants (#327, #324, #326, #323 and #322) are ancestors of this release.
PR329 changes the optional engineering profile and is outside this revision.
The V3 later completed the four-application landscape journey recorded above.
Physical cover hotplug with a focused field and portrait frame interaction remain active M1 checks.
Record the attached display, scaling and orientation for each journey.
[Signed x86 promotion](https://github.com/moalfarras-sys/moos-image/actions/runs/45314040906).
[ARM build, packaged recovery boot and promotion](https://github.com/moalfarras-sys/moos-image/actions/runs/45259218792).

Nov23 owner steering (second message): one polished, modern system across all
eighteen looks. The MoOS corner (square top-trailing, three round) and Liquid Glass
apply to every card and frame. The interface scales to each screen's size,
resolution and scale. Plasma, KWin and Wayland stay the owners. Windows arrange
themselves: two programs take halves, four take quarters, and frames and programs
adapt to their cells. The tablet behaves as a tablet when the keyboard is detached,
showing the full keys then. Nov24 evening steering suppresses automatic keyboard popups while a physical keyboard is attached. The Island pages device tools within its fixed width while a physical keyboard is in use. The V3 native Qt review covers complete tool cells at rest and after a swipe in RTL and LTR. For P5.3 hardware-keyboard completions, a nested KWin editor received the physical Arabic key with the panel hidden in Never mode. Its Wayland input context received the word while the Qt keyboard style did not receive the same word change. Plasma Keyboard 6.8.3 updates Qt surrounding text only while the panel window is exposed. The remaining integration belongs to the focused native input method, with stale-focus and protected-field refusals before signed acceptance.
Delivered in source so far: Meyar Arabic on Tajawal (PR325), real Hub frost
(PR325) and automatic arrangement (feat/v3-auto-arrange-20261123, P2.18). The
remaining slices are P2.18 frames and P5.3 tablet keyboard. Research inputs (to be
re-checked at implementation):
- Plasma 6.6 Plasma Keyboard can be limited to tablet mode, Plasma 6.7 made its
  triggers configurable, and KWin !8592 limits the virtual keyboard to tablet mode.
- KDE bug 467583 still lacks native auto-tiling.
- Polonium, Krohnkite and Fluid Tile are the KWin 6 auto-tilers.
- Windows 11 Snap Layouts adapt to screen orientation and guide the remaining zones.

Nov23. PR320 (the MoOS corner on cards and commands, the Meyar Glass on-screen
keyboard and the PR319 station repairs) merged as aa779022; its signed cycle is
pinned to that revision. The follow-up batch advances the reviewed x86 base to
44.20261123.1 (ced7919b). Only fzf and pipewire-libs-extra changed, and the
vmlinuz differs only by the Universal Blue re-sign that refused the nightlies
([kernel input review](reviews/2026-11-23-v3-kernel-input.json)). It also carries
Codex's Meyar alef/lam caps with redrawn Plymouth captions and the Mova Home
caption fit. Tier 1: the complete local image build and both PR image builds
qualify it before the next signed cycle.

PR318 contains the Arabic session keys from PR317, the selected-look handoff,
and the light-theme contrast fixes. On V3, check the native fingerprint prompt,
keyboard input, refusal and accessible action names after signed installation.
1178 supplied the visual baseline for the subsequent 1187 review.

V3 session qualification follows the signed 1178 baseline. Check the twelve
session symbols, password entry, lock/unlock and power confirmation on the
signed successor in the selected light and dark themes. The signed 1178 baseline was 21.173s. Plymouth exited at
10.505s, KWin selected DRM at 11.787s, and the greeter signalled readiness at
13.209s. On eDP-1 at 1.45 scale the owner requested larger glyphs and text.
The revision enlarges the drawn symbols by 12% and increases caption size by
one reference point. The current V3 visual result is recorded in the active batch.

Nov21 login handoff (owner: "black for a second or two, then a heavy, badly
designed login"). On 1178 KWin takes 11.53→12.59 s before its clients start;
the scene then painted the login config's stale BloomLight fallback while the
island used the greeter account's Graphite seed, and both repainted when the
dark Bloom appearance arrived (13.55 s). The successor waits for the selected
appearance (≤900 ms, latched), paints the splash ground meanwhile, and draws
one password capsule with a time-of-day greeting. A warm QML disk cache made no
measurable difference in the private harness (cold/warm first paint 0.41/0.42 s),
so the boot-time greeter cache purge is unchanged. The Nov21 review requested a physical eDP-1 observation. KWin still owned its first black
frame in that review. whats-new.json reached 65,476/65,536 bytes;
Nov23 retired the five entries merged before 2026-09-25 (62,502 bytes after two
new entries). Keep retiring the oldest history rather than raising the cap.

Nov20 P0.1. The owner assigned V3 the merge and signed rollout for PR316.
Its full source checks passed at c157f126. The local x86 image refused the
new complete kernel digest from base 44.20261119.1. Its executable bytes,
original vendor signature, sensor core and transport match the reviewed inputs.
The successor admits the verified complete kernel from that upstream image.
Qualify it through the four edition pipelines, packaged recovery disk and V3
boot. [Kernel input review](reviews/2026-11-20-v3-kernel-input.json).

Nov20 follow-up. The local and PR images passed on 7753b182. The full local
check refused a 206-line state summary. The packaged ARM recovery proof timed
out reading an early boot screen before it saw the menu. Preserve that run and
exercise the bounded observer on the next packaged disk. The x86 release now
shares the verified 44.20261120.1 digest across its three editions while the
nightly still discovers the upstream base. At dacd5245 the complete local checks
and both PR image builds passed. Run 44696732832 reached a real tty1 login on
the packaged recovery disk and timed out waiting for the installer menu. Its
target stayed intact. Give the recovery menu exclusive tty1 ownership while
preserving serial login. At f239ef8f the local suite and both PR builds passed.
The packaged guest instead displayed cloud-init host-key generation on the
graphical console. Route system output to the serial port and explicitly hand
the display from Plymouth to the menu. The pinned disk builder also injects tty0 and ttyS0. Omit those defaults for recovery, verify the actual packaged boot entry, then repeat the interaction. Run 44742631108 booted with the single reviewed console and displayed the menu. The OCR reader saw only the backtitle. Verify the captured Linux-console glyphs and focus coordinates, then exercise navigation, Cancel and clean poweroff on the next packaged disk. Run 44799995260 passed menu, navigation and Cancel focus. After Cancel the original controls stayed visible above the exit message. Both recovery menus now request newt’s native clear-on-exit; the next packaged disk must visibly close and power off.

Run 44821608069 passed the packaged recovery menu, visible exit, clean guest
poweroff and target preservation. The separate full ARM desktop reached SSH
and captured Mira, then returned 124 at the 120-second first-open limit.
Its import trace charged 17.21 seconds to ESPHome and 4.34 seconds to the HTTP
server on a computer without a paired Echo. Load these only for a paired device.
Repeat both boots of the desktop disk with the same time limit before promotion.

Dec26 P2.17. Confirm v59 on the phone and verify late replies stay still behind the Mira drawer and resume following on close. Test the opt-in desktop portal on ARM, desktop, NVIDIA and Cloud with a disposable window. Check denied capture, focus change, fractional scaling and actual key, click and wheel receipt through the portal independently of Mawj EIS. On signed ARM and x86 verify Mawj → Mira in both languages, display approval and cancellation, reconnect and KScreen readback after login. Verify the Island display job label and check the installed desktop MCP with local deny and one approved window action. Confirm physical screens stay unchanged.

Nov21 P2.17. The owner uses Mawj (موج) as the daily phone/browser connection.
Keep the existing account, pre-login boundary, routes and pairing through the
rename. At the five-second retry cap the old controller waited out the timer
after a network return, and could miss a socket left closing. The revised
controller starts one attempt on the foreground network event, preserves a
handshake already in flight and retires stale events. Native private-agent
setup, sign-in, reload and an authenticated WebSocket reply passed on V3.
The Chromium mobile fixture covers Arabic typing, frame continuity, switching
workspaces and return from the background. Physical phone timing and the signed
installed update require their own readback. [Mawj evidence](reviews/2026-11-21-mawj.json).

The x86 editions reached production as 1173. ARM 994 from main a0261263 passed the desktop QCOW2 UEFI boot and production promotion in run 44573209173. V3 follow-up PR315 passed the full Oracle suite and ARM/x86 image CI. Keep the separate recovery disk and physical tablet checks open. [Release and installed application checks](reviews/2026-11-19-app-runtime-compatibility.json).

Nov19 P0.1/P6.8: the upstream ARM base moved to 44.20261119.0 and renumbered service accounts. Register the exact new account bodies, refuse the old ones (PR CI rebuilt ARM/recovery on the new base), then follow the signed ARM pipeline and read back passim ownership after the Oracle update. [Review](reviews/2026-11-19-arm-base-accounts.json).

Nov19: qualify the integrated ARM tray providers, Store runtime and archive icons on the same source as the native frame and V3 changes. Verify all 16 tray components and the offline npm journey on the built images. Oracle boots signed 966 with 964 retained. [Maintenance record](reviews/2026-11-19-oracle-maintenance.json).

Nov18 owner authorizes preserving/pushing all remaining source, correct integration
and a signed system update, and has explicitly approved the requested automated source/image/CI/boot-fixture
checks. Physical host reboot/suspend remains coordinated with open editor work.

Oracle merged PR313 at 3f114cb0 and started the signed x86 cycle (44511467942).
V3 coordinates the packaged ARM recovery follow-up. On signed 1173 its normal firmware
order contains only MoOS entry 0001, and GRUB hides the normal menu for one second.
The 966 recovery guest recorded a coldplug probe before udev readiness in one
boot and a cloud-final/menu ordering cycle. Its native dialog also refused an
occupied target and misreported the second empty-target row. Require a real
menu, confirmed cancellation, clean shutdown and unchanged target on the
packaged successor. [V3 evidence](reviews/2026-11-19-v3-integration-and-recovery.json).
A late native KConfig failure control reproduces the Night Light opposite-pulse persistence defect.
The successor sends only the requested value and the existing fixed KConfig notification;
native watcher and unchanged already-off KWin readback pass. Final combined qualification
remains required; malformed-notification recovery and physical on/auto remain unqualified
(see `docs/reviews/2026-11-18-night-light-notification.json`).
The final private launcher fixture retains the86a full-check Qt-touch refusal,
requires the same actual AppletPopup after reopen and current native delegate
identities/rendered touch delivery. All9 tests/8 native viewport cases and original
broken controls pass; production launcher/image runtime inputs are unchanged.
The b677 local image was stopped by the coordinator freezing its cgroup; Buildah
refused paused status at44%. Keep that operator-induced failure and the earlier
3GiB OOM distinct. V3 subsequently built the 6315e997 image in 900 seconds
and verified eleven shipped files against source. This build reused the cached
Plasma transaction. The fresh x86 dependency failure is recorded below.
V3 also reproduced a delayed Store wheel event in Arabic at 250% scale. Its
probe now waits for the page and shelf to settle before measuring either axis.
[Input fixture proof](reviews/2026-11-18-launcher-input-fixture.json).
`fix/moos-complete-integration-20261118` is based on Oracle PR311
`d5d4897a`, which already contains PR308/309/310 and layout525e5600. It pins the
actual composed-base7.3.4 vmlinuz bytes while retaining original vendor lineage
and exact gates, and supplies native44px Tidal Cut frames/GTK transactions.
Earlier1df ARM44323788733/x8644323788622 results remain historical. Repo44323788769
refused stale32px/20px geometry assertions; the successor keeps exact44px
height/width/spacing/margins plus every SVG/state/identity control. First aggregate
aab fullcheck separately refused the stale native appearance fixture;d5 extracts
the real native_selected dependency and retains the old-order negative. Its
atomic GTK publication now preserves late personal writes with native race controls.
[Window proof](reviews/2026-11-18-window-integration.json).

The aggregate adds App Drop98fed279/qualified source913f016b and local Night
Light016e518d with ancestry retained. Their earlier checks do not qualify the
new combined tree. Preserve all news entries within the bounded reader and
original64KiB limit. [App Drop](reviews/2026-11-18-appdrop-active-removal.json),
[aggregate record](reviews/2026-11-18-complete-integration.json).

All formerly detached source tips have named GitHub archive refs. Old Qt review
and equivalent Center/Plasma changes retain provenance without restoring obsolete
production bytes. Private captures/build trees, credentials and inaccessible
native evidence directories are not publication candidates. No blanket add,
prune or worktree removal is authorized by an inventory.

On Nov19 V3 booted signed 1173 in 22.202 s. The only other deployment is 1162 for rollback.
The owner authorized retiring 1152 and 1078 after their local settings and origin metadata
were archived privately and checked against the originals. The locally retained 1139 offline ISO
previously passed full-byte checksum and detached-signature checks. The successor 1.8 s Liquid Glass scene passed native render, early handoff, and Arabic passphrase checks. At that checkpoint, signed-image and physical-screen qualification were still due. The historical user qualification
159 failure has a preserved log and was cleared after the d8 source pass.
The V3 service reproduced exit 1 while ddcutil could not locate its dynamic
sleep cache. A private systemd runtime cache restored a completed, inactive
oneshot and a new stamp with the same mixed display topology. After reboot, the signed 1173 unit completed on the internal backlight.
Repeat on the mixed-display topology to verify that separate path. The existing PowerDevil policy and
zram size were preserved.

The V3 audit at 6315e997 includes all 70 local branch tips, 216 live GitHub
branch tips and 36 worktree heads. Seven untracked historical Qt files in the
older review tree match the named GitHub archive byte for byte. Exact-head
repository and ARM image checks passed. The x86 job 44347819021 and a fresh
transaction on its exact base both refused libavcodec 8.1.3-3 because no enabled
repository provided liboapv.so.11. Qualify the original transaction when the
provider is published to the stable repositories. Preserve the first attempt.
[V3 qualification](reviews/2026-11-18-complete-integration.json).
The a6a4eff3 image gate 44388295850 retained the same refusal. Bodhi
FEDORA-2026-a03cf645f0 (ffmpeg 8.1.3-3, openapv 1.1.3.0) reached Fedora 44
stable at 2026-11-19 01:29 UTC. Mirror propagation was uneven: at 05:40 UTC,
7 of 8 US and 5 of 16 European HTTPS mirrors served it. One V3 transaction on
an older mirror still refused. The original unchanged transaction is
requalified through fresh first-attempt PR gates. No exclusion, pin or testing
repository was added. Gate 44466840542 (7c2ce73a) then refused against
an older mirror: the rebuilt base 44.20261119 already contained openapv-libs
1.1.3.0 and libavcodec 8.1.3-3, and the runner's Updates mirror lacked
openapv-libs 1.1.3.0. The unchanged distro-sync then resolved on V3 against
the same base (config ce9eadd2) through both metalink and the primary mirror.
Both refusals are retained.

After approved qualification, push one final reviewed tree, let exact-head PR
image gates complete, integrate once, then freeze the actual merge SHA through
`--expected-revision` for one signed cycle. Preserve3×QCOW2/offline ISO/ARM,
separate recovery boot, signatures/tree/attempt and physical installed acceptance.
Never claim universal stability or move an unproven digest to production.

## Product acceptance

A supported release has a declared edition/hardware/application scope. It must
complete boot/login, files/apps, sound/network, Settings/Store/Mira and
update/recovery journeys within that scope. Unknown, failed and untested cases
remain visible. A finite matrix cannot establish universal compatibility or
absence of all defects. Compare other operating systems only with legal access,
the same hardware/workload and reported versions; do not infer private source
access or architectural superiority from screenshots.

## Non-negotiable architecture

1. One source tree produces four editions: general x86, NVIDIA x86, cloud x86
   and ARM. The three x86 editions share one base and one kernel.
2. The immutable image owns `/usr`; persistent system and user state lives in
   `/etc` and `/var`. Updates preserve a previous bootable deployment.
3. Every published digest is signed. Installation and later updates enforce the
   signature policy.
4. KDE Plasma and KWin remain the desktop engine. MoOS owns identity, defaults,
   first-party surfaces and integration; it does not fork the desktop without a
   measured upstream limitation and a maintenance budget.
5. `moai-do` is the only privileged product executor. Models and web content can
   select fixed actions but can never execute generated commands.
6. Mo Store is the application-lifecycle authority; W9.3 removed the direct
   Bottles and first-run Flatpak install paths. Shared end-to-end job/API acceptance remains open. Desktop applications
   use sandboxing and portals by default; system drivers and services stay in
   the signed OS image.
7. Mo AI is cloud-only. Free service is the default, paid providers require an
   explicit choice, and credentials remain private user state.
8. A build, a local image, a published candidate, a booted artifact and a
   promoted release are different states and must never be conflated.
9. MoPlayer is a first-party in-tree application. `moplayer/` is its only source;
   x86 and ARM build and test it directly and install only the resulting bundle.
   No external MoPlayer branch, release archive or nested workflow participates.

## Every app, one verb — the app-engine contract (P4.x)

The owner wants install/open/update/remove to feel like one MoOS product.
The existing authority chain is:

`Store / file picker / drop / launcher → registry and resolver → Store job and
engine adapter → native runtime → result and installed-state readback`.

- `system_files/usr/share/moos/app-engines.json` declares supported engines and
  truthful capabilities; `moos-app-engine` resolves readiness read-only.
- `moos-storectl` owns application mutation/jobs; `moos-run-foreign` and
  `moos-app-drop` delegate through the existing routes. `moai-do` remains the
  privileged product executor. Never add a second installer or privileged API.
- Linux uses the existing native/Flatpak/App Drop paths. Qualify the exact package
  and ABI; “Linux apps” does not promise arbitrary distribution packages install
  into the immutable host. Keep development containers separate from OS delivery.
- Windows uses the registry-selected Wine/Bottles path and managed per-app state.
  A Wine prefix is not a security sandbox. Preserve isolation disclosures,
  file/data ownership, runtime/version and32/64-bit qualification. Additional
  gaming/runtime paths require reviewed integration through the same authority.
- Android uses the existing Waydroid path and reviewed system/vendor images.
  Record APK ABI, image provenance, graphics path and actual app behavior.
  NVIDIA software rendering, fractional scaling and Android's internal caption
  remain separately measured limitations until a supported repair passes.
- ARM capability is measured independently. Do not equate x86 emulation with
  native support, quietly enable translation, or copy an x86 compatibility label.
  Cloud editions qualify their actual service/remote contract; desktop tests
  may be inapplicable with an explicit reason.

Ordinary product surfaces say Windows programs, Android apps and Linux apps.
Keep runtime details in appropriate engineering/support evidence. Existing
branding gates and file-name exceptions remain; legal attribution survives.
Unsupported formats and unmet DRM/anti-cheat, driver, service or proprietary API
requirements need a clear capability result, not an enabled button that cannot
complete. Do not bypass security, licensing or isolation to obtain a pass.

The catalogue has264 source entries, including46 Android and20 Windows recipes,
within the recorded qualified inventory. Recalculate it from current source
rather than editing counts as a growth target. `moos-compat-matrix` already
separates recipe availability from unassessed application testing. Extend that
existing product path with actual evidence; do not create a parallel catalogue
or use catalogue count as a compatibility score. See [Mo Store](MO_STORE.md).

For each engine, first complete one representative daily app through discover
or file-open → consent/install → visible app → Arabic-named file save/reopen →
launcher after login → update/cancel/failure → remove with data retained by
default. Then expand P4 coverage: at least ten Windows, ten Android and ten Linux
applications across documents, media, communication, development and graphics;
include supported gaming workloads without extrapolating to all games. Choose
named, licensed, version-pinned apps from the existing catalogue and record the
selection in P4 evidence before running. Keep a cross-app clipboard/file/URI
journey and a concurrent mixed-engine workload in the acceptance set.

Historical A1–A5 labels remain aliases, not another ordered backlog:
A1 engine baseline → P4.3/P4.4; A2 launchers → P4.1/P4.3/P4.4;
A3 catalogue → P4.1/P4.5; A4 dropped files → P4.6/P4.7;
A5 third-party app API → P4.1/P4.2. A public Apps API needs a documented schema,
authorization, cancellation and backward-compatibility tests over the existing
backend before its interface is called supported.

## Task protocol

Work in release batches. Related slices may use reviewable commits, but integrate
the coherent batch in one pull request after its fast gates pass: targeted tests,
`just check`, PR CI, and a local image build when a Tier 1 boot/image file changed
(see `docs/AGENT_GUIDE.md`). A push to `main` starts candidate work, so do not
spend one image build on every small file. Merging does not deploy:
`build.yml` pushes only `candidate-*` tags, and production tags move only
through `promote-x86.yml` after exact-revision proofs. Do not stop and wait for
a release cycle between slices; keep implementing while CI runs.

A batch ends with one release cycle, started by `scripts/release-candidate.sh`.
Before dispatch, inspect active workflow SHA/run IDs and reuse them; never start
a duplicate build merely to learn status. At dispatch, merges freeze, the signed
candidate is built from `main`, the generic QCOW2 and offline ISO proofs
run on the exact desktop digest, and ARM remains independent. Use `--full`
for shared security, kernel, base and specialty releases. This also requires
NVIDIA and Cloud QCOW2 proofs. Only the selected, fully proven channels move. Merges reopen
after promotion, or after the failure is fixed and a new cycle starts. The
candidate SHA stays fixed for its cycle; neither a second branch nor a running
build is a second release authority. Independent implementation may run in
parallel with explicit non-overlapping file ownership.

For every task:

1. Read this plan, `PROJECT_STATE.md`, the engineering skill and the affected
   component documentation.
2. Record the current runtime or artifact behavior before editing.
3. For runtime defects, add a regression that fails for the reproduced defect;
   for new behavior, define measurable acceptance. Documentation/editor-only
   changes need direct validation, not tests that merely mirror their wording.
4. Implement the largest safe, coherent batch of related tasks, each as a
   complete vertical slice. Do not leave a second owner, compatibility alias or
   dead service unless an upgrade path requires it, and do not split one
   coherent change into several release cycles.
5. Run targeted tests, `just check` and, for Tier 1 boot/image changes, a local
   image build. VM, ISO and hardware proofs run once per release batch unless
   the slice is itself a boot fix that must be proven before anything else.
6. Update `PROJECT_STATE.md` with current evidence and update the task status
   here. Remove superseded prose instead of appending a diary.
7. Commit reviewable results and integrate the coherent batch once. Report
   changed behavior, evidence and open exclusions.
8. **Move straight to the next task in the batch.** Do not announce readiness and
   wait: a finished task is recorded, not celebrated. Stop only for a real
   blocker — something that needs the owner (hardware, a credential, a reboot),
   a failing safety gate, or a decision that changes the plan — and then state
   the exact blocker and carry on with the next unblocked task. Source
   completion and release evidence are separate: a merged slice is complete in
   source, and its row closes when the batch promotion proves it. Report the
   whole cycle at the end: what landed, what each proof showed, what is open.

## Ordered execution

Use the [active batch](#active-delivery-and-acceptance-batch) for this cycle.
Boot, security and data-loss defects take priority throughout M0–M5. P0.4 still
needs automatic fallback after a deliberately failed boot and a forward return.
P5.6 still needs a personal-file restore from an off-device backup to a separate
destination. P2.12 covers the combined OS, app and firmware update view.

The [PR313 branch audit](reviews/2026-11-18-unified-oracle-integration.json)
and [PR328 ARM recovery and promotion](https://github.com/moalfarras-sys/moos-image/actions/runs/45259218792)
record earlier cycles. Freeze each candidate's reviewed source, verify its first-attempt
proofs and admit the merge SHA under the [release contract](../RELEASE.md).

| Order / milestone | Outcome and implementation focus | Rows | Exit evidence |
| --- | --- | --- | --- |
| 1 · M0 current delivery | Qualify the current native UI and ARM recovery changes | P0.1–P0.2, P0.6–P0.7, P2.5, P2.8, P6.7 | Full exact-source/image/CI, signed3×QCOW2+offline ISO+ARM proofs, separate recovery qualification, promotion and physical readback; live copies retire by recorded bytes |
| 2 · M1 daily Arabic workspace | One coherent desktop/typography journey and one daily app per engine through Store/native launchers | P2.3–P2.5, P2.7–P2.10, P2.18, P4.1, P4.3–P4.4, P5.3–P5.4 | Installed Arabic/English whole-workspace review, files/clipboard/input, reduced motion/accessibility and baseline performance; owner feedback |
| 3 · M2 first run and M3 integration | Onboarding, login/lock/power, Settings/Store/Mira and shared jobs/API | P1.6–P1.7, P2.1–P2.2, P2.12, P2.16, P3.1–P3.7, P4.1–P4.2 | Clean/upgraded/offline profiles; real auth, cancel/retry/failure/readback, preferences and data survive update |
| 4 · M4 compatibility and hardware | Expand three app suites and qualify device/tablet/GPU/performance tiers | P0.3–P0.5, P4.3–P4.5, P5.1–P5.8 | Version/architecture/GPU matrix, ten Windows+ten Android+ten Linux journeys, physical tablet input/rotation/suspend, measured performance/recovery |
| 5 · M5 sustainable product | Reproducible inputs, security cadence, staged rollout, support/migration | P6.1–P6.6, P6.9 | Proven rollout/halt/recovery, digest-linked provenance, support scope and maintainer/user docs |

Run security/Plasma-transition work when its input changes; P6.7 is recurring
qualification. Blocked physical tests do not block disjoint native/app source
work. While a candidate runs, keep its SHA fixed, use disjoint files and one
integration owner, and preserve signing, identity and recovery throughout.

## Product design and implementation decisions

### Rust and incremental modernization

**تنفيذ تدريجي بدأ في 2 يناير 2027 ضمن P0–P6.** الهدف أن يستطيع مطوّر تعديل منطق الميزة
في مكان واحد واختباره على المعماريتين. نعتمد Rust كخيار أول للمنطق الجديد
الكثيف أو الحساس للذاكرة الذي يملكه MoOS بعد إثبات فائدته. تبقى QML لغة
العرض. نقيس عدد التنفيذات المكررة والتبعيات وخطوات البناء وزمن الاختبار
إلى جانب أداء المستخدم. إضافة Rust خلال الانتقال تزيد عدد اللغات مؤقتاً.
لا نبدأ نقلاً ثانياً قبل قبول الأول أو إغلاقه. ترتيب الدفعة الحالية وفحوص
الإقلاع والاسترداد لهما الأولوية، وشاشة الدخول آخر بند في النسخ الأربع.

#### حالة الدفعة الأولى ضمن P5.4 وP5.7

بقرار المالك نُقل فحص MoKernel من استدعاءات Bash المتكررة إلى
[قارئ Rust](../native/mokernel/src/main.rs) في مساحة المستخدم. السياسة
واختيار المعمارية في [الأمر الحالي](../system_files/usr/bin/mokernel).
يقرأ المحرك procfs وsysfs دون صلاحيات إضافية أو أوامر فرعية أو مكتبات
خارجية. يفحص `mokernel --rust` ملف إعداد الإصدار العامل فقط. لا يؤهّل
وجود CONFIG_RUST وحدة خارجية. لا تغيير لحزمة النواة أو وحداتها أو مسار
إقلاعها. يبقى رفض ABI للبناء الدوري قائماً.

شغّل من native الأمرين `cargo test --workspace --frozen` و
`cargo build --workspace --release --frozen`. تختبر مرحلتا الصور الكود
بالمعمارية الأصلية وتنسخان الملف التنفيذي فقط. يلزم قبل القبول مقارنة
status و--quiet والرجوع بأخطائهما مع المثبّت، وبخاصة وسائط x86 الحصرية،
وحالة CPU المتدنية وغياب وحدات الشبكة. اختبر الأمر المثبّت وmoos-selfcheck
بعد الترقية الموقّعة لكل نسخة. لا تنسخ المشغّل وحده إلى جهاز سابق.

في P4 بدأنا بتحسين فهرس Python بنفس عقد التخزين. يفهرس أسماء الأبناء
المباشرين مرة واحدة لكل عنصر مقبول حتى 1024 ابناً، ويبقى البحث المتتابع
للعناصر الأعرض. يجب أن تختلف بصمتا metadata_token وinput_token عند تغير
بصمة الملف المولّد. قارن المحتوى وملفات التفاصيل وتحقق من إعادة الاستخدام
دون تعطيل إبطال المخبأ. قياس الزمن تحت حمل متغيّر لا يغني عن اختبارات
الخمول والحمل المتطابق أو شروط اعتماد أي قارئ Rust للفهرس.

#### حدود الملكية وقرار النقل

في المصدر 172848d2 يوجد 11 ملف cpp وثلاثة cc وخمسة c وسبعة h بهذه
الامتدادات، بينها اختبارات وشيفرة مولّدة. لا توجد ملفات rs أو Cargo.toml
متتبعة. هذه أعداد المستودع، وتستثني مصادر التوزيعة الخارجية والشفرة المضمّنة
داخل ملفات أخرى. في الشجرة تحت system_files/usr/bin وsystem_files/usr/libexec
رصدنا 77 مدخلاً بترويسة Bash و51 بترويسة Python وواحداً بترويسة sh
من الملفات العادية المتتبعة. نراجع ما يعمل على الجهاز ووتيرة تشغيله قبل
اختيار أي ملف، ونستثني أدوات الاختبار والبناء من هدف توحيد وقت التشغيل.

| المجال | القرار وشرط الانتقال |
| --- | --- |
| P4 وP5.4 المتجر | مسؤول الدمج هو مشرف فهرس المتجر. يبقى [الفهرس](../system_files/usr/bin/moos-store-index) مالك النشر، وmoos-storectl مالك عمليات التثبيت. نجرّب قارئاً واحداً قبل توسيع نطاق Rust. تبقى محركات Linux وWindows وAndroid ضمن السجل الحالي. |
| P2 وP5.8 الواجهة | نحتفظ بـ Plasma وKWin وQt Quick وQML ومِعيار. نفحص QML Profiler وتوقيت الإطار أولاً. ننقل الحساب خارج خيط العرض. يبقى [MoosBackend](../moos-settings-kcm/src/moosbackend.cpp) مسؤولاً عن دورة حياة Qt وإشاراته والتحقق من نتيجة الأمر. إذا ثبت تكرار قواعد تحليل الحالة نفصل دالة نقية عبر CXX. ندرس CXX-Qt فقط إن احتجنا QObject مكتوباً بروست. لا نضيف الجسرين معاً بلا حاجة. |
| P1 وP3 أدوات النظام وميرا | تبقى Python للتنسيق والاختبارات وBash لربط أوامر البناء البسيطة. نقيس تكرار إنشاء العمليات ونقل البيانات قبل تغيير اللغة. ننقل المنطق المشترك مرة واحدة خلف واجهة الأمر الحالية، مع نفس رموز الخروج والصلاحيات. تبقى بوابات القفل والموافقة والإلغاء وسجل الإجراءات لدى أصحابها. |
| P5.5 موج والتطبيقات | نبقي C# وTypeScript في موج وDart في MoPlayer. نفصل زمن الالتقاط والترميز والنقل وفك الإطار عن تكلفة المعالج. نفضل إصلاح اختيار الترميز أو التسريع العتادي إن كان هو السبب. لا ننقل مشغلاً أو واجهة متصفح كاملة لتوحيد الصياغة. |
| P5.7 النواة | نتابع Linux والتعريفات من المنبع ونحافظ على حزمة النواة الموقعة. نفضّل حلاً في مساحة المستخدم. عند حاجة فعلية لتعريف جديد نراجع تجريدات Rust المتاحة في إصدار النواة المحدد، ثم نقترح التغيير لدى المنبع. لا يتحول كود النواة الموجود بتفعيل خيار البناء. |

#### أول تجربة قابلة للإلغاء ضمن P4 وP5.4

1. **تثبيت القياس.** على Oracle ARM 1270، تطابق الملف المثبت والمصدر ببصمة
   `b1a145dc61c8f5cd1a2e5f126b3a1a763ecd9363ce10344995fcfe820a88b5cd`.
   أنشأ `/usr/bin/moos-store-index --output "$private/index.json"` فهرس 3076
   تطبيقاً في مجلد خاص فارغ على /var/tmp خلال 19.475 ثانية، منها 8.052
   ثانية معالج وذروة RSS بلغت 88948 KiB. إعادة الاستخدام استغرقت 0.313
   ثانية و0.245 ثانية معالج و66404 KiB. عيّنة واحدة لكل مسار، دون تفريغ
   مخبأ النظام، ولا تقيس زمن فتح النافذة. في تشغيل cProfile مستقل ظهر
   4647324 استدعاء لـ local_name و755309 لـ direct_children. لا تجمع
   أزمنة الدوال المتداخلة ولا تنسب فرق الزمن كله إلى Python.
2. **تثبيت السلوك.** ثبّت SHA للمقارنة وبصمات AppStream والكتالوج واللغة
   والتطبيقات المثبتة وحالة المساحة. شغّل اختبارات tests/test_mo_store_index_*.py
   على الأصل والمرشّح. قارن الفهرس وجميع ملفات التفاصيل وترتيب النتائج
   والعربية والإنجليزية والتفضيلات والتكرار وحالات الرفض وفق
   [عقد المتجر](MO_STORE.md). وثّق فقط حقول الزمن والمسارات المؤقتة
   المتغيرة المستثناة. تحقّق من XML المبتور ومساحات الأسماء والملفات
   المضغوطة والمدخلات الضخمة وفشل الكتابة وتزامن قارئين.
3. **مقارنة ثلاثية.** قارن الأصل بتحسين Python يقلل المسح المتكرر لأبناء
   العنصر ويحافظ على ترتيبهم ومساحات الأسماء، ثم بقارئ Rust متدفق إذا
   بقيت كلفة مؤثرة. افصل iter_components وparse_component عن النشر. مرّر
   الملف مرة واحدة إلى عملية محلية غير مميزة، واستقبل سجلات محدودة الحجم
   عبر أنبوب بإصدار معلوم. احسب زمن بدء العملية والتسلسل والنقل بالكامل.
   لا عملية لكل عنصر ولا خدمة دائمة ولا وصول للشبكة. عند فشل المرشح أو
   تجاوزه الحدود أبقِ آخر توليد سليم وأظهر الفشل. لا تعِد تفسير مدخل مرفوض
   بمحلل أضعف. اختبر النسختين في مجلدين مستقلين دون الكتابة في مخبأ المستخدم.
4. **قرار الأداء المقترح.** نفّذ 20 قياساً صالحاً لكل بديل ولكل حالة مع
   تبديل ترتيب التنفيذ، في الخمول وتحت نفس الحمل. افصل بناء فهرس جديد
   وتحديث حالة التثبيت وإعادة الاستخدام والوقت إلى أول نتيجة قابلة للنقر.
   سجّل الوسيط وP95 ووقت CPU وذروة ذاكرة شجرة العمليات وقراءة وكتابة
   القرص وحجم الصورة. احتفظ بالإخفاقات. اشترط تكافؤ النتائج وتحسناً
   لا يقل عن 20٪ في P95 للبناء الجديد مقابل أفضل بديل Python، دون تراجع
   يتجاوز 5٪ في P95 لإعادة الاستخدام أو أول نتيجة أو ذروة الذاكرة.
   هذه عتبات مقترحة لهذه التجربة فقط. إذا لم تتحقق نعتمد أبسط إصلاح مثبت
   ونوقف نقل الفهرس. أي نقل لأمان الذاكرة يحتاج مبرراً مستقلاً.
5. **إغلاق الانتقال.** بعد القبول نحتفظ بتنفيذ إنتاج واحد واختبارات
   العقد. يُستعاد السابق من الإصدار الموقّع السابق عند الحاجة. لا نحذف
   المسار القديم حتى يثبت التوافق مع مخبأ الإصدار السابق والرجوع إليه.

#### البناء والقبول على النسخ الأربع

- ضمن P0 وP6 راجع قبل أول تبعية الرخص والمصادر والبصمات والتبعيات العابرة
  وسكربتات البناء وكلفة الصيانة. استخدم Cargo workspace واحداً لكود مساحة
  المستخدم، وCargo.lock وأدوات مثبتة الإصدار ومصادر مدققة متاحة محلياً
  قبل البناء بـ cargo build --release --frozen. لا تشحن أدوات البناء
  لمجرد تشغيل التطبيق. شغّل fmt وClippy والاختبارات على x86_64 وaarch64.
  امنع unsafe في المنطق الخالص. اعزل أي FFI وراجع ملكية الذاكرة والخيوط
  والخطأ ومنع انتقال الاستثناءات عبر الحدود. تجنب الترجمة الآلية الشاملة.
- ضمن P2 اختبر المكتبة المحمّلة فعلياً ومقاسات النص والاتجاهين والتدوير
  واللمس ولوحة المفاتيح وإغلاق النافذة أثناء الطلب ورفض النتائج المتأخرة.
  ضمن P3 أعد اختبارات سحب الإذن وتبدّل التركيز والقفل لكل عميل.
- ضمن P5.7 وجدنا CONFIG_HAVE_RUST=y وCONFIG_RUST=y في إعداد Oracle
  7.3.11-200.fc44.aarch64. تحقّق مستقلاً من كل نواة مستهدفة، وجرّب
  rustavailable بأدوات بناء النواة المطابقة. لا تستخدم Cargo لبناء النواة.
  عالج اختلاف ABI المعلّق أولاً، وأبقِ فحوص المستشعر وNVIDIA وتوقيع
  الوحدات وSecure Boot والاسترداد. توقيع الصورة لا يمنح ثقة تحميل وحدة.
- ثبّت مراجعة الدمج وفق [عقد الإصدار](../RELEASE.md). لكل من moos
  وmoos-nvidia وmoos-arm وmoos-cloud سجّل البناء والتوقيع والترقية
  والإقلاع وقراءة الإصدار الفعلي ورحلة المستخدم والرجوع على حدة. لا
  تختبر الإقلاع على قناة الاتصال الوحيدة. لا اعتماد لبقية النسخ من قياس ARM.

#### مراجع القرار

[دعم المعماريات](https://docs.kernel.org/rust/arch-support.html) ·
[أدوات Rust للنواة](https://docs.kernel.org/rust/quick-start.html) ·
[توقيع الوحدات](https://docs.kernel.org/admin-guide/module-signing.html) ·
[أداء Qt Quick](https://doc.qt.io/qt-6/qtquick-performance.html) ·
[CXX](https://cxx.rs/) · [CXX-Qt](https://github.com/KDAB/cxx-qt) ·
[حدود FFI](https://doc.rust-lang.org/nomicon/ffi.html) ·
[قيود C2Rust](https://github.com/immunant/c2rust) ·
[بناء Cargo](https://doc.rust-lang.org/cargo/commands/cargo-build.html)

### Visual direction

The visual brief is a recognizable Arabic workspace: Meyar's geometric rhythm
and soft curves, clear hierarchy, restrained glass, consistent icons and useful
motion. Implement it through the existing
[Liquid Glass contract](../artwork/MOOS_UI2_DESIGN.md), shared token module and
generators. Do not introduce another palette, token system or shell. Review a
connected daily journey, not a gallery: wake/login → launcher → Arabic document
and browser → Windows/Android app → files/clipboard → Settings → lock/power.
Include empty/loading/error/offline states and preserve personal choices.

Desktop and tablet share the same application/service owners. Adapt navigation,
density and content flow to actual available space and input. Use the existing
40px control/44px touch targets, visible keyboard focus and native virtual
keyboard; verify the focused field stays visible, portrait/landscape rotation,
external keyboard/dock transitions and pen input on physical hardware. A
resized desktop screenshot is not tablet acceptance. Screen-reader navigation,
large text, contrast and reduced motion belong to each slice, not final polish.

Motion explains focus, hierarchy or state. Use existing KWin/Qt animations and
shared timing tokens, allow interruption/reversal, stop invisible work and never
delay an action for its transition. Profile the real compositor/client pair;
reduce expensive effects through the existing visual-tier owner. Do not change
security, driver selection or power policy to make an animation benchmark pass.

Reuse decisions and primary sources are in the engineering skill's
[upstream selection reference](../skills/moos-engineering/references/upstream-selection.md).
It distinguishes established owners, conditional additions and research-only
options. It is a dependency decision reference, not another task queue. Every
addition must name the P-row/user problem, existing integration owner, exact
reviewed release/commit and licence, maintenance/security cost, architecture and
GPU limits, upgrade/removal behavior and acceptance evidence before adoption.

## Hardware scope and performance targets (P5.1/P5.4)

These are **qualification targets, not measured minimum requirements or current
performance claims**. Publish a supported minimum only after the named device
and workload pass. Keep `system_files/usr/bin/moos-visual-tier` as the single
classifier: essential for limited/software graphics; balanced with a bound GPU,
at least4 cores/6GiB; flagship with a bound discrete GPU, at least8 cores/15GiB.
Preserve its user overrides and consumer-owned budgets; do not create a second
tier detector or treat RAM alone as proof of graphics capability.

| Qualification profile | Workload and scope | Acceptance focus |
| --- | --- | --- |
| Entry: 2–4 cores,4GiB,SSD,1080p | Arabic files/editor/browser and one native Linux app; essential effects | Useful core workspace under bounded memory pressure; no forced Android/Windows background startup; heavier apps qualified individually |
| Everyday: 4+ cores,8GiB,accelerated integrated GPU,SSD | Arabic desktop/tablet at1080p/1440p; one daily app from each engine, individually then together | Input/launch/frame targets below; portal/data journeys, suspend and measured power; mixed-engine limits stay explicit |
| Expanded: 8+ cores,16GiB,qualified discrete GPU,SSD | 4K/fractional scaling, multiple apps, video and selected gaming | Same responsiveness at the actual refresh rate, GPU/VRAM and thermal stability; NVIDIA Android fallback measured separately |
| ARM/cloud | Actual native ARM or cloud hardware and its declared display/remote workload | Independent ABI/driver/encoder and boot evidence; neither x86 emulation nor a software-rendered A1 proves tablet/GPU performance |

For the everyday/expanded profiles, start M1 measurement with these product
targets: visible input feedback p95≤100ms, warm launcher p95≤150ms, and the
existing Settings landing page interactive in≤1s warm/≤2.5s cold. Measure third-
party launch times separately; do not apply a launcher target to Android boot
or downloads. For a60Hz active desktop transition, the presentation budget is
16.67ms (8.33ms at120Hz); target≤1% missed presentation deadlines over the trace.
Report p50/p95/p99 frame intervals and stalls too. An unavailable presentation
probe leaves this result untested; average FPS is insufficient. These MoOS
targets are design decisions, not performance guarantees from upstream.

Use at least30 warm launches,5 independent cold launches/boots (report each,
not a confident tail percentile from five samples),3×60s interaction traces,
and10min settled idle. Record versions, resolution/scale/refresh, cache state,
power profile, temperature, storage and concurrent work; do not drop global
caches or reboot the owner's active work to manufacture a cold sample. Bound
pressure tests and preserve recovery. Record whole-workload PSS, CPU/wakeups,
GPU/VRAM, PSI, battery/energy and thermal throttling, including a30min mixed-
engine session and repeated open/close. New first-party idle services must be
event-driven; prove no unintended recurring process/animation work.

Before optimizing, freeze comparable before/after traces and the metric budget.
A repeatable regression above5% in launch/frame/idle resource or energy cost
requires investigation; a smaller change within measured noise is inconclusive.
Existing missed product targets remain open rather than becoming the new target.
Do not trade data safety, legibility, battery or another critical journey for a
headline speedup. Report any justified tradeoff explicitly in the same P-row.
These are M1/M4 acceptance work; they do not retroactively label historical
M0 evidence as measured performance or require another local VM image.

## التسليم للإيجنت المنفّذ التالي

P0.12 · 22 ديسمبر. أقلع Oracle على 1206. كشف فحص الشريط الجانبي العربي 63 مخالفة في سبع خطوات عند 1280×800. عالجت المحاذاة المعكوسة الخلل في معاينة KDE. يلزم التحقق من التثبيت دون شبكة وترقية الصور وفحص ملف التحميل العام قبل إعلان الإصدار.


[استئناف العمل والفحوص الجارية](RESUME_AR.md) · 18 ديسمبر 2026 على محطة Oracle A1 (aarch64). حدّث هذا القسم في نفس الـ commit الذي يغيّر الحالة.

**بروتوكول الاستئناف.** نفّذ هذه الخطوات بالترتيب قبل أي تعديل:

1. حدّد الجهاز وحالته: `hostnamectl` و`uname -m` و`rpm-ostree status --json` (للقراءة فقط). لا تلغِ معاملة تحديث جارية، ولا تشغّل `rpm-ostree` أو `bootc` على المضيف. يمر التحديث عبر `moai-do update` فقط.
2. اجلب المرجع البعيد وقارنه: `git fetch origin` و`git status --short --branch` و`git log --oneline -5 origin/main` و`gh pr list`. ثم `gh run list --workflow <build.yml|build-arm.yml|promote-x86.yml> --limit 5`. إذا كان بناء أو إثبات جارياً، فتابع رقم التشغيل نفسه وSHA نفسه. لا تطلق نسخة مكررة.
3. تابع أول صف غير محجوب في جدول العمل الجاري، ثم الشرائح التالية بالترتيب.
4. على Oracle، شاشة المالك الوحيدة هي Mo PC Remote. لا تُعِد تشغيل Remote أو KWin أو plasmashell أو PipeWire أو البوابة، ولا تفتح نافذة كلمة سر. القيود الكاملة في [دليل المحطة](ORACLE_CLOUD_WORKSTATION.md).

**العمل الجاري.**

| العمل | المكان | الحالة | الخطوة التالية |
| --- | --- | --- | --- |
| صيانة Oracle وإصلاحات المحطة | دُمج PR #361 في `b197e3aa` | يقرأ `moos-health` حالة الجدار الناري دون نافذة كلمة سر. يذكر تقرير المتجر كل تطبيق لم يكتمل تحديثه وسببه. يرفض App Drop حزمة XAPK ناقصة، ويرفض إعداد Windows والألعاب على ARM قبل أي تغيير. لم تعد خدمتا `moos-keyboard-policy` و`moos-material-state` تطبعان تحذيرات PyGObject. يحرّر `moos-index-policy --release-readers` قرّاء فهرس Baloo الميتين كل ربع ساعة (`59ce46cf`). رسم ألسنة مجتمع MoOS بـ `MoUI.TabStrip` المشترك (`2cdd5a4e`، THEME_REV 206). صار زر `MoUI.Button` المعطَّل يخفت مرة واحدة فوق ألوانه النشطة، بعد أن كان مالك KDE يعطيه مجموعة الألوان المعطَّلة الباهتة ثم يخفته الزر ثانية (`3d410a5a`، THEME_REV 207): قاس الالتقاط الخاص نص «دخول» المعطَّل في المجتمع 1.29:1 قبل و3.71:1 بعد، ويرفض الاختبار الأصيل الزرَّ القديم ومالكاً خاطئاً. أداة إحصاء التطبيقات `scripts/review/apps-native.py` (`174be027`). قبول kwin 6.8.4-3 من Fedora بعد مراجعة رقعته الوحيدة من KDE (`2827db64`، مراجعة `docs/reviews/2026-12-16-kwin-684-3-review.json`): رفضت بوابة الحزم الدقيقة بناء x86 في التشغيل 49829092765. قبول cups 2.4.21-2، وهو تحديث أمني من Fedora، بعد مقارنة مجلد الطباعة وسكربتات الحزمة وقواعد tmpfiles مع 2.4.20-1 المراجَع (مراجعة `docs/reviews/2026-12-16-cups-2421-2-review.json`): رفض مُنهي التركيب بناء x86 في التشغيل 49893458785. ترقية خدمة المجتمع إلى Pillow 13.0.0 وopentelemetry-api 1.45.2، وقصر فك الصور المرفوعة على PNG/JPEG/WebP (`c8f3a75e`): رفض تدقيق الاعتماديات في التشغيل 49837721243 القفلَ القديم. نجح `just check` في 2312 ثانية قبل الشرائح الأخيرة | وصل الإصدار الموقّع إلى النسخ الأربع وأقلع Oracle على 1191. نجح فحص OSTree المعزول برقعة القارئ وبقيت الحزمة المثبتة متأثرة. راجع قبول الحزمة في المنبع والصور، وفحوص فرع التكامل في ملف الاستئناف. الخدمة الحية على Oracle ما زالت تعمل بـ Pillow 12.3.0 (`/var/lib/moos-community/venv`): نشر الإصدار `c8f3a75e` بسكربت يحتفظ بالوحدة والبيئة القديمتين ويعود إليهما تلقائياً ينتظر موافقة المالك |
| شاشة لمس Mawj عبر EIS | دُمجت طبقة 1e86e573 مع اختبار الملكية والإلغاء | الجلسة الحالية تطلب لوحة المفاتيح والمؤشّر فقط. طلب قدرة اللمس اختياري ويحتاج عارضاً يدعمها | يبقى توجيه الهاتف والقبول على جهاز حقيقي منفصلين. لا تختبر على مقبس المالك |
| فحص ما بعد التحديث وMoPlayer والإشعارات | دُمج PR #362 في `dff34e30` ويشمل PR #356 | نجح فحص الجلسة 55/55 واختبارات المشغّل 265. تقارير سبعة أيام أعطت تنبيهاً واحداً بعد الإصلاح. بطاقات السجل والنافذة العائمة تستخدمان MoUI.NotificationSurface | راجع [الاستئناف](RESUME_AR.md) لحالة الفحوص وتحقّق من مُكوّني Plasma على الصورة الموقعة قبل إغلاق القبول البصري |
| الجزيرة وسجل الإشعارات والمتجر | `codex/island-notifications-20261219` فوق `dff34e30` | PR #364 يقيّد القراءة بالبطاقات الظاهرة ويعالج سحب الوسائط والرجوع وتقارير المتجر وتوقيت الفحص. تعثّر إصدار x86 السابق عند 180 دقيقة | تابع [الاستئناف](RESUME_AR.md) واختبر الحزمة الفعلية بعد البناء قبل قبول التفاعل |
| PR #359 | Dependabot في `scripts/workstation/analysis-tools` | يحدّث cross-spawn وrea-agents | يضمّه #363 مع ملف التثبيت المتوافق ضمن #364. تحقّق من وصول التعديلات إلى main |
| أول تثبيت لـ Cloud | `origin/feat/cloud-first-install-20261202` (`487c7ff0`) | مُدمج في فرع التأهيل مع تثبيت بصمة 1216 | أعد التأهيل قبل تغيير صورة التثبيت |
| لمس Mova العربي | تمّت مطابقة العمل القديم مع 80071968 | القياس الأحدث يغطي الفئات العربية وأهداف اللمس والقائمة | احتفظ بالتحقق على V3 |

**تحديث القاعدة المراجَعة لـ x86 وحزمة SMOCF05.** يثبّت `Containerfile` القاعدة `kinoite-main@sha256:ced7919b…`، أي 44.20261123.1 بنواة `7.3.4-200.fc44`. يتحقق `scripts/ci/x86-base-ref.py` من مطابقتها لـ `vendor_base_manifest_sha256` في `build_files/smocf05/manifest.json`. بناءات الدفع والإطلاق اليدوي تستخدمها، فلا يتوقف الإصدار. أما البناء الليلي فيحلّ `:44` المتحركة (`sha256:6a8532272629…`، نواة `7.3.6-200.fc44`). عليها يرفض `admit.py compose` الحزمة برسالة `kernel/core package does not match reviewed ABI`، والرفض صحيح. لا تُضعف البوابة. التحديث يحتاج جهاز x86 ومفتاح الوحدة المحمي، وهو خارج Oracle وخارج GitHub:

1. راجع القاعدة الجديدة، ثم حدّث سطر `FROM` و`vendor_base_manifest_sha256` وتجزئات النواة والنواة الأساسية والناقل وطبقة النواة في `manifest.json`. يقرأ `scripts/review/smocf05-kernel-input.py` بايتات PE في RPM وفي OCI.
2. حدّث `scripts/review/smocf05-module.json` (`kernel` و`rpm_base_url` و`rpms` و`header_sha256` و`vermagic`) من حزم koji الموقّعة. نفّذ الترجمة الأصلية القديمة والمصحّحة بـ `scripts/review/smocf05-module.py`.
3. وقّع وعبّئ: `python3 build_files/smocf05/package.py --module … --proof … --key … --output …`.
4. استبدل الحزمة في `build_files/smocf05/`. حدّث `KERNEL` في `module.py`، وبقية حقول `manifest.json`، ومسار RPM في `Containerfile`، وسطر README.
5. نفّذ `tests/test_sensor_module_package.py` و`tests/test_sensor_module_signature.py` و`just check` وبناءً محلياً كاملاً. ثم افتح PR.

إذا تكرر هذا مع كل نواة، يقرر المالك أحد ثلاثة خيارات. لا تختر بنفسك:

- (أ) إبقاء المسار الصارم.
- (ب) قبول الحزمة عند تطابق النواة فقط، وإلا تُبنى الصورة دون الوحدة مع حالة «بانتظار المراجعة» ظاهرة. هذا تغيير سياسة يحتاج موافقة ومراجعة للبوابات.
- (ج) انتظار دخول `53c677fa` في نواة Fedora الموقّعة ثم إزالة المسار.

**الشرائح التالية بالترتيب:**

1. دمج فرع الصيانة.
2. دورة إصدار x86 من main الحالي بـ `scripts/release-candidate.sh --expected-revision <SHA> --promote`، بعد فحص التشغيلات الجارية.
3. تحديث القاعدة وSMOCF05 كما سبق، ثم دورة إصدار جديدة.
4. صقل الهوية الموحدة للتطبيقات المرفقة (M1/M2). افحص بالأدوات الخاصة، لا بجلسة المالك: `scripts/review/apps-native.py OUT --look <id> --lang ar|en [--source]` يفتح التطبيقات العشرة على KWin خاص ويكتب `sheet.png` و`result.json`، و`scripts/review/render-app.sh` و`scripts/review/*-native.py` للتفاصيل. احفظ صور قبل/بعد في مسار المهمة لا في الشجرة. إحصاء 16 ديسمبر (Bloom Light، عربي، 1707×960 بمقياس 0.75): عشر نوافذ في 1.7–5.3 ثانية. أُصلحت ألسنة المجتمع. المتبقي بالترتيب:
   - MoPlayer داكن دائماً تحت مظهر فاتح، وأزرار نافذته المرسومة ذاتياً تبقى يساراً في العربية بينما إطار MoOS يعكسها. يحتاج تعديل Flutter مع بناء وفحص `moplayer/`.
   - `MoUI.Button` المعطّل يخفت مرتين (شفافية 0.48 فوق `disabledTextColor`)، فيكاد نص «دخول» يختفي. المكوّن مشترك مع الصدفة: قِس التباين في كل المظاهر قبل التغيير.
   - حقول إدخال المجتمع بشكل المنصة؛ `WriteArea` لديه شكل MoOS. وحّدهما بمكوّن مشترك بعد قراءة سبب بقاء الحقل السطري على نمط المنصة.
5. سجل الجلسة: في 16 ديسمبر قُتل `balooctl6 status` بمهلة وهو يقرأ الفهرس، فكبر من 3.0 إلى 76 غيغابايت وامتلأ `/var` (انهار Chrome). حُذف الفهرس المشتق دون حفظ لعدم وجود مساحة، استثناءً مسجّلاً من قاعدة الحفظ أولاً، وأعاد Baloo بناءه بـ 17.7 ميغابايت. الإيصال الخاص في `~/.local/state/moos-maintenance/cleanup-20261216/baloo-incident.txt`. لا تشغّل أداة تقرأ فهرس LMDB تحت مهلة قاتلة. أُزيل تحذيرا PyGObject من `moos-keyboard-policy` (`register_object`) و`moos-material-state`
   (`GLib.unix_signal_add`) في فرع الصيانة، مع بديل للإصدارات الأقدم. لا يحرّر
   `moos-reclaim-disk` طبقات تثبّتها حاويات Buildah العاملة القديمة، وتعليقه يمنعه من أي قرار يخص الحاويات.
   إن أُضيف شيء فليكن تقريراً فقط من `podman ps --all --external`؛ يبقى الحذف خطوة يدوية مراجَعة وفق AGENTS.md.
6. شاشة لمس Mawj.

تفاصيل دمج الفروع السابقة في [تدقيق PR313](reviews/2026-11-18-unified-oracle-integration.json)، وخطوات التوقيع والتحديث في [عقد الإصدار](../RELEASE.md).

## P0 — Release qualification

The next signed installer should carry the `moalfarras.de` website link and QR.
Check first-install completion by opening the link in Arabic and English and by
decoding the shipped QR in the candidate image.

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P0.1 | Integrate the reviewed first-install repairs and create one candidate revision | PR313 preserves the reviewed window, sensor, Store/App Drop and Night Light work. All 70 local and 216 GitHub branch tips were ancestors of 6315e997 on V3. PR313 merged at 3f114cb0. The subsequent PR328 release qualified the combined inputs at a6577cd8. | Exact candidate source, all integrated fixes and no local override counted as release. |
| P0.2 | Run generic, NVIDIA and cloud QCOW2 proofs plus offline ISO install/second boot | Signed x86 1162 and ARM 966 have independent promotion receipts. PR313 at 6315e997 passed ARM image CI. Its x86 package solver refused the missing stable liboapv.so.11 provider before image construction. The subsequent PR328 workflow booted and accepted its separately packaged three-drive recovery installer and promoted the ARM image. | Three exact-digest x86 QCOW2 journeys, offline installed ISO and separate ARM two-boot proof. |
| P0.3 | Finish physical NVIDIA qualification | Open: signed .1042 native 55/0 + 55/0, 16 hashes and exact signed player bytes pass; one URI/finite seek/resource journey passes. Kernel -201 NVIDIA vermagic matches. USB-C UCSI -110 remains; broader physical acceptance is open. Offline ESP dirty-bit-only clone/live proof passes, 16 boot-file hashes preserved and both shared vfat mounts restored; the prior unmount mistake failed before fsck and has a private old/fixed topology control. New1072 boot preserves UCSI-110 and a QtQuick ListView/QQuickView teardown SIGSEGV through screenRemoved; exact root cause is unproven. Basic GPU/35 payload/54 selfcheck/55 postcheck/cold-search acceptance passes; isolate real screen-removal before changing greeter/graphics policy. Suspend/hotplug and recovery remain | Actual NVIDIA GPU, initramfs module, displays, suspend and clean recovery on qualified hardware. |
| P0.4 | Prove failed-update recovery | Nov15 disposable-VM run 43769002291 (rollback-proof.yml, signed moos@03c211a6): a second deployment booted, `bootc rollback` returned to the same signed commit with user data intact, signed origin and no failed units, and kept the newer deployment. Open: a deliberately failing boot reaching automatic fallback (P1.2) and an actual forward return; no physical-station rollback | Deliberate bad update, automatic/manual rollback and forward return without owner data loss. |
| P0.5 | Configure and accept free Mo AI on a clean account | Open / acceptance not complete | Clean-account provider setup, free route, reboot, cancellation and network/quota/key failures. |
| P0.6 | Promote only proven digests and update the physical PC | Dec16: the latest promoted x86 release is 44.20261201.1216 (promotion run 46809265398, Dec2). Main 255df3e2's push candidate (run 48954917243) was signed on the reviewed base but has no disk/ISO proof or promotion. Oracle boots signed ARM 44.20261212.1178 with 44.20261202.1159 as rollback; scheduled ARM runs build candidates (1182 on Dec16) without promoting them. Dec1: x86 44.20261201.1215 (a326ed4c) promoted by run 46634879539 after three exact-digest QCOW2 boots and the offline ISO; ARM 44.20261201.1145 promoted by the fresh dispatch 46627598338 after the main push run's Mira runtime gate timed out in a slow guest (kept as a failure, not re-run). The V3 (booted 1212) staged 1215 with the owner's password; its reboot and the NVIDIA station's filmed boot are open. Nov30: x86 1212 (a3998474, run 46490647137) and ARM 1130 (46426674374); the V3 then booted 1212. Oracle staged ARM 1130 through `moai-do update` at 19:05 and restarted through `moai-do restart` at 21:02; it boots 1130 (rollback 1116) with no failed units, selfcheck 52/0 (two notes: owner-masked Bluetooth units) and post-update 56/0, both run in its graphical user manager. Nov19 V3 booted signed 1173/d3ce53eb, retaining 1162. The native hardware unit and all 54 settled self-checks passed. Post-update returned 55/1 after the early check service logged a display error. All three x86 editions and ARM 994 reached production. Nov24 live V3 readback confirms signed 1178 with 1173 and 1162 pinned. The separate ARM recovery disk passes current main CI. Physical V3 boot of the new animation remains open. | Promote only exact proven signed digests; separately verify installed stage/reboot/rollback. |
| P0.7 | Remove the intermittent `plymouthd` crash (ARM second boot; x86 first boot) | Reviewed Plymouth producer/native library and exact final initramfs gates are integrated for desktop and separate ARM recovery. Main ARM44289879261 passes recovery image/archive construction and desktop disk boot/promotion. Nov24 main ARM run 45259218792 passes the separate packaged recovery boot and menu acceptance. Dec1 owner: the NVIDIA boot still looks like a still picture. The theme rested after its 1.8 s entrance; source (PR353) keeps the glass moving until handoff (native X11 pixels old identical 2.0–6.6 s, new changing every interval), but which frame the NVIDIA display actually shows, and for how long, still needs the filmed boot in docs/NVIDIA_HARDWARE_ACCEPTANCE.md. Preserve the old stock-package and source-log refusals | Pinned vendor Plymouth fix, old/fixed negative, exact final initramfs and actual boot visuals. |
| P0.8 | Make the ISO installed-reboot proof deterministic | Integrated at 1a73a4e0; .1022 exact offline ISO 38051456847 passes. CLDR/native AR/EN row clicks and mismatch negatives pass. Earlier .1018 private two password logins/cold boot pass 51/0 twice; offline serialization strict mismatch remains visible. Host batch reboot is separate | Repeated installed-ISO reboot with DHCP/SSH-channel evidence and console failures visible. |
| P0.9 | Run image-only gates before the merge | PR311 Repo44323788769 refuses old TitleHeight32/ButtonWidth20 assertions against reviewed native44px geometry; exact remaining SVG/state/identity controls stay intact. Its ARM44323788733/x8644323788622 jobs retain their original1df inputs. New combined-head Repo/image CI is approved and remains mandatory before normal main merge | PR generic image gates block real image failures; no signing/publishing from PR. |
| P0.10 | Gate NVIDIA persistence on a bound GPU | Stable mechanism/artifact evidence recorded; preserve required gates | Bound NVIDIA hardware and exact-kernel persistence/initramfs proof. |
| P0.11 | Give first-boot Flatpak setup a realistic finite timeout | Stable mechanism/artifact evidence recorded; preserve required gates | Finite realistic first-boot app setup timeout and actual ARM reboot. |
| P0.12 | Deliver usable installation paths from signed releases | Public x86 desktop 44.20261201.1216 passed detached signature, full anonymous transfer, SHA-256 and resumed ranges. The same Cloud release passed a fresh blank-disk installation, UEFI two-boot readback and SSH key authentication in KVM via the [Cloud installation guide](MOOS_CLOUD_INSTALL.md). | Repeat [public ISO delivery](PUBLIC_DOWNLOADS.md#public-moos-pages) and blank-disk Cloud qualification for new releases. Ready-to-import Cloud images and provider-specific acceptance remain open. |

## P1 — Reliability and first run

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P1.1 | every migration records id/revision/outcome in one append-only ledger; the two-key wallet write is staged and renamed so an interruption leaves the original file; interrupted, repeated and clean-vs-upgraded fixtures in `tests/test_migration_ledger.py` | Native explicit wallet opt-in/out, provider lifecycle and migration-preservation controls pass; owner Off is live, exact compiled Settings is locally reviewed. New-source full/image/signed acceptance pending | Versioned idempotent transactional migrations; private durable outcomes and failure recovery. |
| P1.2 | `moos-boot-assess` counts unblessed boots in `/var/lib/moos` because `/boot` is read-only and greenboot is absent; three unblessed boots return to the previous deployment through `bootc rollback`, and it refuses when a rollback is already queued, when there is no previous deployment, or when it already rolled away from this one; enabled on x86 and ARM; `tests/test_boot_assessment.py` | Stable mechanism/artifact evidence recorded; preserve required gates | Correct installed boot assessment and fallback; physical bad-update journey remains separate. |
| P1.3 | `moos-list-disks` now reads TRAN, so soldered eMMC is no longer called removable (which could make a tablet only disk refusable) and eMMC boot/RPMB areas are not offered; `tests/test_installer_storage_policy.py` drives SATA/NVMe/USB/eMMC/SD fixtures, target-only mutation and the live-medium rules; the installer pins LC_ALL=C so the actionable low-space and disk-io messages survive a non-English session; no-encryption is recorded as a deliberate decision with the condition for revisiting | Stable mechanism/artifact evidence recorded; preserve required gates | Target-only installer storage, removable/live-disk refusal and safe partition/boot ownership. |
| P1.4 | `/usr/libexec/moos-support-bundle` with per-section and whole-bundle caps; redaction proven in `tests/test_support_bundle_redaction.py` and on this machine (51.6 KB, 13 sections, no live address, MAC, home path or credential shape); PR #102 | Implemented/delivered within recorded scope; wider acceptance remains; the integrated audit cycle is signed/promoted | Every collected output redacted before truncation; no credential-file reads; private bounded atomic export. |
| P1.5 | `moos-image-update` publishes one atomic record that the Updater window and the journal both read; `tests/test_update_state_machine.py`; PR #102 | Stable mechanism/artifact evidence recorded; preserve required gates | Atomic truthful update state, stale/dead PID handling and meaningful failure UI. |
| P1.6 | Store metadata, dictionaries, locale, drivers and Help remain useful; cloud-only features explain connectivity clearly | Open / acceptance not complete | Fresh offline files/media/Help/store/locale/dictionaries; cloud functions state connectivity needs. |
| P1.7 | gateway, control, agent API, Settings snapshot and Store job schemas; stale/dead/partial response, timeout, restart and same-host cross-user negative tests. **2026-10-04 source:** shared kernel socket-UID guard on all three HTTP APIs; positive live-loopback and negative identity/unknown-record tests. Installed upgrade/reboot and server impersonation remain open. | Open / acceptance not complete | Versioned native/API schemas, partial/stale/dead responses, timeout/restart and adapter failure tests. |

## P2 — Unified desktop

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P2.1 | Native MoOS modules inside KDE System Settings | Implemented/delivered within recorded scope; wider acceptance remains | Installed native loader, every MoOS module and backend; readback and keyboard/locale/scale frames. |
| P2.2 | One Settings entry and stable application identity | Native audit repaired the zero-entry account shadow. One real KDE entry, 52/0 source selfcheck, six launcher controls/seven isolated KCMs pass. Integrated PR228 at 4ee7f158 passes final local ARM/9 hashes and ARM/generic PR CI; signed .1034/.763 delivery passes. Oracle native boot/one entry pass; wider keyboard/scale entry acceptance remains | One actual System Settings identity/window and correct native destinations from all entry points. |
| P2.3 | One qualified Arabic/English locale authority | Signed1162 includes the qualified Meyar defaults and existing native/Flatpak discovery controls. Nov18 source repairs native Chromium family-less Arabic fallback; after reboot the owner editor still paints Noto Sans Arabic through system-ui, whose proposed alias is withdrawn/unproven. Flatpak-browser policy and actual rendered Arabic pairing remain open. Owner steering Nov23: Meyar Arabic takes Tajawal's design. It is built from Tajawal's seven weights (google/fonts 20776328, OFL, no Reserved Font Name) with outlines, spacing, kerning, marks and line metrics unchanged, plus only the Arabic-script code points Tajawal lacks. Those come from the reviewed Noto derivative at the weight whose stroke colour matches each face. `build_arabic_ui.py --verify` passes 16/16 shaping-identical strings per weight, loses no character and keeps پ ژ گ چ. The native editor journey keeps every stacked-mark line inside its box. Codex's alef/lam caps and Meyar Form drafts are superseded for the default and remain on their branches. Signed delivery and installed-app rendering remain open. Preserve named/personal/generic requests and the original discovery/painting refusals | KDE/QML/GTK/Mira/MoPlayer/Flatpak selection after relogin/reboot; Arabic first, English supported. |
| P2.4 | Keyboard and screen-reader operation | Source Island correction passes 48 native Qt configurations and original-source controls; full shell/Orca acceptance remains | Real keyboard traversal/focus and Orca Arabic/English on all primary flows. |
| P2.5 | Visual, contrast, scale and reduced-motion matrix | Nov23 source batch: the MoOS corner (square top-trailing, mirrored) owns Design Core, shared surfaces, 46 app/plasmoid cards, shared and hand-drawn command buttons (17 in installer/Welcome), session surfaces and all 18 popup/desktop-card FrameSvgs with matching blur masks; plasma-keyboard 6.8.3 wears Meyar Glass with layout-following languages (private-compositor evidence, `tests/test_moos_corner.py`; signed delivery and physical touch remain open). Codex's unmerged wide-screen account-beside-prompt session card (same preserved branch) fails the maker's-mark gate and replaces the accent glyph tile with a bare glyph; it awaits an owner design decision, and its keyboard-rotation stale-key report is not yet reproduced here. Merged source includes Quiet Glass, native Control Center/Mova and PR307 frame centring; user-local copies and signed1162 remain distinct. Historical480 atomic material transitions and signed1034/763 proofs remain in receipts. Current full AR/EN/scale/contrast/reduced-motion and installed connected workspace acceptance remain open; window PR309/310 stay with their owner | 1080p–4K, 100–250%, Arabic RTL/English LTR, light/dark, reduced motion and measured readable contrast. |
| P2.6 | Asset reachability and removal of retired UI | Open: archived translucent-dialog prototype retained, but current-theme blur-off qualification/integration remains | Generator/runtime/test consumers proven; retain negative fixtures and required upstream notices; never restore obsolete generated assets over today's theme. |
| P2.7 | Horizon feedback, clock input and system sound | Nov11 shared-role Quiet Lift KWin effect passes native open/close/reversal/reduced/broken controls and is session-loaded on V3; complete source/signed/default/frame-time qualification pending. Existing shell and sound acceptance remain open. See docs/reviews/2026-11-11-native-motion-qt-workloads.json | Finite stable-hit feedback, reversal/hidden/reduced-motion proof, clock keys and actual event sound. |
| P2.8 | MoOS Bar, Search and Island as one shell | Dec21 [V3 runtime review219](reviews/2026-12-21-island.md) adds charge, writing helpers, activity navigation and readable native alerts. Next isolate keyboard teardown, retest focus/lock and exercise the rebuilt tray during player exit. Signed and physical touch acceptance pending. Nov25 Mova library: centred chip labels, an in-window touch menu (one-touch dismiss, focus back to its tile, MoOS words, Arabic mirroring), lifted-finger hover and named session buttons pass the native gate with refused mutants and live V3 touch; signed delivery pending. Merged source unifies native Control Center and Mova through existing tray/Kicker/Milou/KWin owners, retaining old/fixed/input controls. Recorded user-local packages on signed1162 are not immutable delivery. Nov23 source: Mova Home commands take their native caption height; the real native driver refuses the old 66px card (Arabic label 37+32px) and passes the fixed view in its four AR/EN viewports, with scrolled before/after captures. Original Island keyboard/token proofs and installed inventories remain historical evidence; owner portrait/touch/Orca and full connected launcher/panel acceptance remain open Nov24 independent source adds KDE-native section headings and a two-pane Files action to Mova Places. Private V3 Plasma verifies keyboard focus and fit in four Arabic/English viewports. The source action opens real Dolphin with both panes visible; removable-volume touch, screen reader and signed installed acceptance remain open. | Native accessible Search/Island/Bar, keyboard escape, multi-context tabs and truthful lifecycle tokens. |
| P2.9 | User-visible MoOS identity on every surface | Implemented/delivered within recorded scope; wider acceptance remains. Nov19 Liquid Glass boot scene passed native-pixel review. The owner accepted the visible boot on V3 on Nov25. Per-image initramfs and boot checks apply to each candidate | Unchanged identity gates plus actual login/boot/desktop/app surfaces; legal attribution preserved. |
| P2.10 | Readable text and glyph contrast on every palette | Nov23 native review: the common keyboard outline uses the scheme’s DecorationFocus colour. Measured on Window in all 18 looks, Daylight improves from 1.88:1 to 3.13:1. The Arabic desktop scene rendered on the V3 in 18 private Plasma sessions. Physical tablet and signed-session acceptance remain open. Nov22 source: every KDE text role, focus mark, selected ink, Konsole ANSI 1-6 and libadwaita accent pair in all 18 looks meets WCAG (test_theme_role_contrast); retired light-family links/visited/terminal/GTK accent values fail the same predicate. Existing desktops receive only exact retired values via moos-color-roles. Daylight selection vs view stays 2.98:1 (the accent itself). Installed frames and owner review pending | All schemes meet role-specific contrast; actual glyph/card/pointer frames instead of token names. |
| P2.11 | Visible, bilingual update changes | Implemented/delivered within recorded scope; wider acceptance remains | Readable current entries and working routes, delivered update/notification readback. |
| P2.12 | One update surface for OS, apps and firmware | Nov25 V3: the scheduled Store publisher update recorded an in-use refusal. A later read-only check still found one available update with automatic updates enabled. Dec18 Oracle updated GIMP. ChatGPT is held by the active session. Store source now associates a recent in-use failure with the pending app on reopen. Verify retry after normal exit, installed version and retirement of the row | OS image, Flatpak apps and firmware share truthful pending/failure/unsupported/finished states. |
| P2.13 | MoPlayer performance and server/stream compatibility | Native ARM installed MPEG4 plays and advances 2.93→8.07 s (~447 MiB RSS), but exposed direct-file live controls. Independent fix accepts encoded Arabic file URIs, finite local/explicit movie URLs and no catalogue records; 258 Flutter tests/native ARM build pass. Native source bundle proves 20 s MPRIS length/CanSeek, paused +5 s seek and rendered frames/controls; restored all-live factory fails the new test. Final local image/9 hashes, all PR CI and signed .1034/.763 delivery pass. Oracle signed .763 native boot/installed small MPEG4/seek/frame journey pass; wider server/hardware/codec/endurance acceptance remains | Installed playback/reopen/stop and memory on real server kinds, MAC portal, HEVC/interlaced samples. |
| P2.14 | Remote input, recovery and mobile/WAN video | Nov9 main NVIDIA gate preserves a missing restarted-frame refusal. Packet-bound actual codec fixes the native withheld/stale-metadata class; old negative,51 portal/394 total assertions and six real encoded/transported/decoded frames pass. Full source/image/new signed and installed acceptance pending; earlier delivered input remains scoped | Held-input ownership, decoded pictures, browser recovery and owner iPhone/cellular endurance. |
| P2.15 | Mira face, speech/rest and original portrait identity | Capture policy integrated/promoted in .1022/.749; both hosts booted with matching delivered hashes. Source/private-helper boundary and muted real USB pass; physical unmuted speech and long capture remain open | Both portraits retained; single mouth, real voice/pause/idle/hidden/reduced-motion readback; 11 private-process boundary tests, 45 controller tests, real muted USB with zero captures/overruns and three synthetic unmute/mute cycles. Signed installed delivery passes on both hosts; physical unmuted voice/device acceptance remains open. |
| P2.16 | Shared login, lock and power experience | The V3 owner accepted the improved boot-to-login handoff on Nov25. The Nov21 private KWin review covered the selected look, splash ground, single password capsule and time-of-day greeting. Delivered within earlier recorded scope; private Arabic lock/power/wrong/correct-password controls pass, login buttons remain English. PR227 maintenance scoping is integrated through PR228 with both native PR image CIs, owner/greeter conditions, 17 theme tests and final local ARM/three unit hashes passing. Signed .1034/.763 delivery passes; Oracle native boot/bytes pass; ordinary-login/hardware acceptance remains; authentication stays upstream. Nov13 Arabic unlock21 native frames/18 tests remove measured prompt/bullet overlap while preserving the artwork. Encrypted cold-boot input and exact initramfs acceptance are separate checks | Native greeters 640×480–4K@2.5, password refusal, multi-user, save/logout and accessibility. |
| P2.17 | Mo PC Remote before account login after reboot | Greeter KDE environment and actual three-group EIS keymap correction is signed in .1044/.773 and retained in .1046/.775. Source/29 controls and actual device old/fixed proof pass; owner ordinary password login/account handoff passed on .1044, and .1046 now boots with 54 selfchecks/2 notes, 55 post-update/0 failures and 19 hashes/player. Temporary bundle retired after replacement/no-holder proof. Oracle pre-login remains off; repeated native wrong/correct PIN/password/cold-boot, phone/WAN/multi-account/endurance acceptance remains  Native1072 additionally measures first-owner localhost8765 binding before old greeter Remote stops, one SIGABRT/managed restart then active; bounded account-owned startup/handoff controls and qualified repair remain, not a reason to change PIN/PAM or steal another account listener. | Explicit opt-in, authenticated PIN/trusted-device/private TLS; native greeter capture/input with upstream PAM and no saved account password; real wrong/correct PIN/password, bounded handoff/logout/account isolation; default-disabled/native NVIDIA and ARM reboot evidence. |
| P2.18 | Windows that arrange themselves, with frames that fit | Nov29 owner steering: the person chooses the layout and the program for each section; memory repeats only their choices. Nasaq (moos-nasaq, declarative KWin script) adds the Meta+Z picker, a drag-to-top strip, Snap Assist, KWin custom tiles, remembered groups with automatic restore, Meta+Ctrl+Z and pinned Meta+Ctrl+1…9 groups that open missing programs, and the MoOS Glide effect; MoOS Arrange keeps the window menu (now with "Choose a layout…") and its every-window mode ships off. Private native KWin proof: scripts/review/nasaq-native.py (Nov30 review: only the window that brings a program back re-applies its group, automatic restores are not uses, an unfinished Snap Assist is forgotten, the strip follows the cursor to a second monitor; Glide leaves screen changes and in-place resizes alone, scripts/review/glide-native.py). Open: physical touch drag on the strip, physical multi-monitor and rotation, keyboard navigation inside the picker (KWin gives script windows no key focus), signed delivery and owner acceptance. Earlier: Nov23 source: MoOS Arrange splits the screen by itself on KWin's own signals: halves (portrait: rows), main and two, quarters, a floating fifth window, a lone survivor taking the area. Order follows position, so no reading direction is assumed. A window whose minSize cannot fit its cell refuses the layout, and dialogs never move. Meta+Alt+A, a checkable window-menu item and System Settings → KWin Scripts toggle it. The native KWin 6.8.3 and Node checks include exact halves/quarters, a forced-off negative and decorated client limits. Four applications on the active V3 output filled the quarters and returned to halves when two closed. Open: KWin native tile objects so neighbours resize together, a Snap-Layouts-style picker on the maximise button, frames (Aurorae corner, title-bar density) tuned to cells and scale, tablet rules (two cells at most, follow rotation), and physical multi-monitor/touch acceptance | Two/three/four real programs arrange on the installed V3 in landscape and portrait, with neighbours resizing together, keyboard and touch, and Arabic and English; no window is squeezed below its minimum. |

## P3 — Trustworthy assistant

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P3.1 | Make provider setup self-diagnosing | Nov14 recorded PC-voice key/config/model binding and offline-Echo input fixes retain original REST401/Live refusals; a later credential REST200/both Live setups and synthetic-text audio pass in the private receipt. Owner speech/recognition/audible reply is deferred, and clean-account quota/network/cancel plus signed installed acceptance remain open. Existing Brain diagnosis separates configured/answering state without exposing credentials; no new provider/key or auth policy is selected by this audit | Separate missing/invalid key, billing/quota, rate limit, outage and network failure without secrets. |
| P3.2 | Stream chat responses and show the answering model/provider in human language | Open / acceptance not complete | Streaming first-token/answer-model UI, cancellation/retry and real provider failure. |
| P3.3 | Native fixed tool schemas and measured action choice | Implemented/delivered within recorded scope; wider acceptance remains | Valid executor schemas, free action cases in Arabic/English on second model and machine. |
| P3.4 | Approval cards, cancellation and execution readback | Implemented/delivered within recorded scope; wider acceptance remains | Real owner approve/cancel, job end and subsystem readback; failed steps never become success. |
| P3.5 | Add free-provider health and bounded failover | Open / acceptance not complete | Zero-price policy, bounded cooldown/failover and no implicit billed route. |
| P3.6 | Add optional, redacted device context | Open / acceptance not complete | Opt-in redacted context with inspectable payload and no private paths/keys. |
| P3.7 | Make task completion evidence-based | Source93ea210d removes false completion: actual private bwrap exit0/Git then exit7 and pending requirements formerly became completed.13 runtime controls and3 executed old failures pass; finished turns now pause for review, concurrent cancel/failure authoritative. Full semantic step-evidence contract, native review/continue and signed delivery remain open | Task outcome tied to every required step; cancellation/failure cannot claim unexecuted work. |
| P3.8 | Read-only redacted inspection before actions | Implemented/delivered within recorded scope; wider acceptance remains | Closed read grammar, redaction/caps/timeouts and shared production inspector rules. |
| P3.9 | Owner decision on model-written host commands | Open / acceptance not complete | No product model-generated shell is added without a separate explicit product decision. |
| P3.10 | MoOS playbooks using existing tools | Implemented/delivered within recorded scope; wider acceptance remains | Every playbook names supported schema tools/arguments; no free command capability. |
| P3.11 | Keep the optional agent runtime free of known library flaws | Open / acceptance not complete | Dec16: `system_files/usr/share/moos/hermes/requirements.lock` still installs Pillow 12.3.0 (42 advisories, fixed in 13.0.0) because Hermes Agent v2026.9.11 pins `Pillow==12.3.0` exactly; it is opt-in (`moai-do install-hermes`) and not installed on Oracle. Move only with a Hermes release whose own pin allows Pillow ≥13.0.0, regenerate the lock with its recorded uv command and run the vision-tool resize path; never override the upstream pin with `--no-deps` alone. |

## P4 — Application lifecycle

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P4.1 | Unify every install/update/remove request behind Mo Store | Nov30 review: search lists the best 1,000 of the chosen platform with the true total (measured on the live 3,530-app index), kept data without a program folder is listed and deletable, and the empty state leads kept files. Nov29: My apps lists every installed kind on the V3 (70 apps from source; the signed 1198 index showed 44), names file-installed APKs from their program, resolves MoOS-symbol launcher pictures and lists files kept by removed Windows programs with explicit two-tap deletion; the curated catalogue has 427 entries. The [Arabic Store handoff](README-MO-STORE.ar.md) records the V3 large-receipt correction, unlisted Windows lifecycle and physical installation evidence. The Nov28 source catalogue has 363 curated entries and two installable AI collections. The V3 search review covers Arabic articles, bilingual queries and choosing an engine from a grouped product. Existing Store remains the single lifecycle owner. Nov18 independent App Drop removal reuses its bounded active-tree guard before any deletion; native old5 failures/fixed66 tests and six localized catalogue/indexed/file job controls pass. [Current proof](reviews/2026-11-18-appdrop-active-removal.json). Prior packet-order/updater/signal and Windows portable-data corrections remain in their receipts; the historical Remote block is resolved. Full App Drop lifetime lease, GUI/PR/image/signed acceptance, Code canonical identity durability, native Arabic Windows save and public API lifecycle acceptance remain open | One lifecycle authority, stable job IDs, data-preserving remove, cancelled/failed state and measured readback for every adapter; versioned API authorization/backward-compatibility controls. |
| P4.2 | Audit desktop-app permissions and prefer portals | Oct29 source correction: actual resolver selected Flatpak/sandboxed for AppImage; format-scoped adapters and App Drop sandboxed=false now agree with existing truthful Store labels/consent. Old failure,32 resolver tests and private native launcher/synthetic file-access proof pass. Complete source qualification, signed delivery and broader portal journeys remain open | Distinguish extraction isolation from running-app permissions; truthful capability readback and actual file/camera/screen/print allow/deny/cancel without broad grants. |
| P4.3 | Turn Windows compatibility into a per-app runner product | The source catalogue contains 40 publisher-pinned Windows recipes. The 12 Nov28 additions have verified AMD64 entry points and package digests. Earlier private rendering evidence applies to its recorded versions. The six unqualified local additions are preserved in Git history, not offered as proven apps. [Signed 1198 Windows games and CAD workloads on V3](reviews/2026-11-26-v3-windows-gaming.json) include measured Direct3D 11/12 rendering and a repeat STL export. On Nov 27 the V3 opened the Steam library from the native Games page and launched standalone Windows Xonotic through the KDE file action using a user-local copy. These desktop actions await signed delivery. Ten full native lifecycle journeys remain open. Nov4 V3 Notepad4 26.08r6282/Wine11.20 opens and edits Arabic/Latin; Arabic Save/close labels remain clipped while temporary English labels render. Save target/focus changed unexpectedly; keep the actual saved file and unknown cause, no further global input. Native full save/reopen/update/remove acceptance remains failed or untested. [Data and runtime scope](reviews/2026-11-04-windows-portable-data.json). | Ten Windows apps with isolated prefixes and install/launch/reopen/update/remove evidence. |
| P4.4 | Turn Android compatibility into a per-app product | Dec1 source (PR353): App Drop and the Store install XAPK files — the split APKs together through one verified `install-multiple`, and game data (OBB) under Android's own expansion name copied to /sdcard/Android/obb/<package>/ with size readback; data for another package, a declared but missing expansion and two expansions with one name are refused before consent, and editions without Waydroid refuse XAPK before consent. Android removal is decided by Android's own package list (V3 Waydroid 1.6 answered `-3` and exit 0 for file installs; a verified `pm uninstall` fallback removes them). V3 live: a fixture XAPK (base + language split + 300 KiB OBB with matching SHA-256) installed and was removed. Real third-party XAPK titles and the owner's failing apps remain unqualified. The source catalogue has 84 Android recipes. The 22 Nov28 additions have APK identity, launcher, SDK, ABI and signer checks; application journeys remain pending. [Nov27 physical V3 review](reviews/2026-11-27-v3-store-workloads.json) records five Store installs, Krita image editing, SuperTuxKart input and the Mindustry external-display sizing limitation. Earlier native boot/property and scoped Markor/calculator rendering evidence. Oct28 V3 calculator arithmetic/maximize passes. Oct29 normal Alt+F4 removes its actual window and the canonical desktop entry reopens a new one; full-desktop composition confirms its global1536x810 root is transparent around the portrait app. Native sizing, persistence, switching, cold-start endurance and ten complete journeys remain open. Nov3 installed1119 canonical cold launch, native keyboard7×8=56, Alt+Tab away/back and normal close/new-window reopen pass; pointer arithmetic remains unaccepted and APK version/history/resize/endurance remain open. The review restored its originally stopped session. | Ten version-pinned Android apps; visible content/input/switch/resize/reopen, files/clipboard/audio, on-demand lifecycle and separately measured GPU fallback. |
| P4.5 | Publish a generated compatibility matrix | Source generator uses the Store sanitization, architecture, engine and installability rules for all 264 entries. JSON and AR/EN text distinguish recipe availability from unassessed application testing, include pinned recipe versions and NVIDIA-only software graphics. Eleven controls pass; old generator fails all eleven. Nov24 a6577cd8 generator reports 266 recipes and marks application testing not assessed for every row. Signed delivery and published per-app lifecycle evidence remain separate. | Generated version/edition/architecture/GPU compatibility matrix, including unsupported, unavailable and untested cases; evidence for the ten-app Linux reference suite as well as Windows/Android, with tested versions and invalidation on relevant input changes. |
| P4.6 | Consent-based App Drop for files | Existing consent/extraction/launcher and active-update guard remain authoritative. Nov18 removal now refuses observed cwd/exe/argv/maps users or unavailable inventory before tree/launcher/receipt/menu mutation; exact old5 failures, fixed66 App Drop tests and six translated Store-route failures pass. [Current proof](reviews/2026-11-18-appdrop-active-removal.json). No owner app removed. Concurrent launch/open-only references, full lifetime lease, GUI/PR/image/signed/ARM acceptance and arbitrary in-tree personal-data retention remain separate | Real magic, sandbox extraction, default-No consent, safe launchers and all entry paths. |
| P4.7 | Native Store picker/drop through App Drop | Implemented/delivered within recorded scope; wider acceptance remains | Actual QML picker/drop delegates to App Drop, valid local files, refusal/cancel and Store job. |

## P5 — Hardware and performance

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P5.1 | Hardware qualification lab | Nov16 V3 installed1162 has actual bound SMOCF05 and SensorProxy accelerometer. Source successor avoids DDC on a validated connector-owned internal eDP backlight;22 controls retain external, malformed and missing-bus failures. V3’s native adapter now completes with a private runtime cache on mixed displays. SMBus/EFI warnings and earlier USB4/fingerprint faults remain explicit. Native luminance/hotplug/suspend and Home Assistant acceptance remain open; no reset or speculative firmware change | GPU/audio/network/Bluetooth/camera/storage/firmware records across actual hardware; distinguish host hardware from rootless home-hub integration faults. |
| P5.2 | Laptop policy | Nov18 V3 remains signed1162/stock7.3.3 with preserved rollback. Historical Nov11 balanced-battery/MoKernel and BIOS1.06 evidence is scoped to that workload, not fresh battery or suspend acceptance. Three-class policy, two suspend cycles each, endurance and repeated boots remain open; no profile or firmware changes in this audit | Three laptop classes, lid/battery/brightness/power and two suspend cycles each. |
| P5.3 | Touch/tablet policy | Dec1: desktop device tools belong in the existing Island by default. Keep the optional separate typing bar opt-in and the tablet row on the keys. V3 1212 reproduced mode 0 with a visible active panel, then confirmed that deactivation cleared it with the editor still focused. Nov24 owner steering: "when a keyboard is connected I don't want it to appear". Measured on V3 1187: KWin ran VirtualKeyboardMode 2 (any input, set at runtime with a live adaptive-keyboard copy) and tabletMode true from the cover switch while a USB keyboard was in use; the switch cannot see USB/Bluetooth keyboards. Source moos-keyboard-policy (user unit) follows KWin's device and tablet-mode signals and sets mode 0 while a real keyboard is usable (external always, internal only outside tablet mode, never ydotoold/uinput), restoring the replaced mode otherwise and never undoing a person's own Never; tests/test_keyboard_policy.py runs it against a fake KWin on a private bus. A recorded live copy runs on V3 (mode 0 with the Compx keyboard); a desktop-posture Touch Bar shown beside a physical keyboard is rejected. Nov24 source (feat/keyboard-touch-bar-20261124): the on-screen keyboard gains the MoOS Touch Bar — personal word completion with in-place replacement (plasma-keyboard 6.8.3 disables Qt VKB prediction), emoji for the word from Plasma's CLDR data, recents, an emoji sheet with categories and skin tones, cursor keys and settings; silent in password/sensitive fields and on the login screen. Private-KWin native journey and `tests/test_moos_keyboard_touchbar.py` (three refused mutants) pass; physical V3 touch, greeter, signed delivery and owner acceptance remain open, as do a reviewed frequency vocabulary (owner decision on CC-BY-SA data) and a German Hunspell dictionary. Nov24 implementation follows KWin TabletModeManager and the account visibility choice. An attached cover keeps the Touch Bar; an initially detached cover or a switch to tablet posture opens the full keyboard in a supported field. Resize the focused window rather than cover it, and hide the keyboard and return to the desktop when a keyboard is attached. Qualify each step on the V3's actual detach event before shipping a default. Nov16 recorded installed7.3.3 SMOCF05/accelerometer and owner-confirmed four-direction rotation at1.45 after exact temporary normalized-key alias/cache. User retains tablet-only; detached transition lacks native capture. Nov18 still boots signed1162 with eDP disabled and availability metadata unresolved. The source alias is merged; its old x86 cycle later refused picomatch, and current x86 refuses stock7.3.4 sensor input. Signed successor/live-copy retirement, module-key enrollment and physical touch/suspend/pen acceptance remain open. [Live proof](reviews/2026-11-16-v3-live-rotation.json) | Actual touch/tablet targets, keyboard/rotation/gestures/stylus and ≥44px controls. |
| P5.4 | Performance budgets per hardware tier | Historical active-workload samples and local index repairs are retained in PROJECT_STATE/evidence; they are not controlled current idle or comparative OS benchmarks. Establish comparable baselines before choosing optimization work | Record workload, power/thermal state, background work, sample count/duration and refresh rate; compare cold/warm launch p50/p95, frame misses, boot, PSS/CPU/wakeups, battery and mixed-engine load. Declare tolerances before the change, repeat against the same baseline and reject material regressions in another critical metric. |
| P5.5 | Cloud desktop efficiency | Implemented/delivered within recorded scope; wider acceptance remains | Efficient cloud desktop plus actual private files/photos/IDE access, phone background and off-host restore. |
| P5.6 | Storage lifecycle | Dec16 Oracle: a killed `balooctl6 status` left an LMDB reader slot that pinned the 3.0 GB filename index; during a full check it grew to 76 GB and left /var 0 bytes free (Chrome crashed). The derived index was deleted offline after a no-holder check, an exception to preserve-first because no space existed; it rebuilt to 17.7 MB. Source: `moos-index-policy --release-readers` and `moos-index-readers.timer` (PR #361) with a real-liblmdb old/fixed control; signed delivery and a native Baloo journey remain open. Earlier42GiB local OCI commit exhausted disk and crashed Chrome/ChatGPT; real failure/unsaved-state boundary preserved. Scoped build cleanup recovered owner app units without profile deletion. Oct18 owner-delegated retirement removes44,583,870,472 file/cache bytes after cold-success retirement of the1,913,401,344-byte old derived index; superseded generic image+2 exclusive parents yields separately observed3,677,118,464 writable bytes; Bazaar/Chess/temporaryNotepad4 removed with data/prefixes retained. Sources/dirty trees/full bundle/SDKs/databases/17 containers/current signed ISO/rollback survive. About83.5GiB free after new boot/readback. New guarded full image passes60GiB/5GiB preflight and8GiB/1GiB continuous floors. Private helper is not shipped low-space protection; durable build/cache retention/recovery and3 lint warnings remain open | Headroom, cache/log bounds, low-space recovery and cleanup that preserves owner data. Qualify removable media with open/copy/reopen/safe removal and restore an off-device backup of personal files in a separate test destination. |
| P5.7 | Qualify kernel policy and driver transitions | PR311 pins the exact composed-base7.3.4 vmlinuz66473624 while retaining original signed RPM95b80a8c and complete OCI layer/manifest evidence. Executable/vendor/core/transport invariants remain in its proof; production admission keeps exact complete bytes. V3 boots signed1162/stock7.3.3. Final aggregate native/image/signed/installed transition remains pending; no policy/performance claim. Dec16: push/dispatch builds use the reviewed Nov23 base (kernel 7.3.4). Since Dec12 the nightly `kinoite-main:44` carries 7.3.6, and compose admission correctly refuses the 7.3.4 RPM in every scheduled desktop/NVIDIA build; Cloud and ARM build. The refresh is one reviewed change: the new base digest, vendor kernel/core/transport hashes, a native old/fixed compile and a module signed with the protected key on x86 | Kernel/driver readback and measured frame/audio/CPU/RAM policy; actual daemon monitoring after signed boot; sustained frame/audio latency under bounded pressure on qualified weak tiers, never an uncontrolled OOM on the owner's workstation. |
| P5.8 | Qualify Wayland and compositor lifetime | Nov11 native control-launch old-dead/fixed-alive and actual immutable Arabic Settings journey pass through canonical app ownership; finite early0/7/refusal controls retained. Same30 display failures remain fatal with unavailable-journal refusal. Full source passes0/1058.893s with frozen inputs; signed acceptance pending. See docs/reviews/2026-11-11-control-launch-display-proof.json. Open / acceptance not complete; Oracle .752 retains bootupd metadata/accountsd SELinux warnings, while bootloader update returns success/latest and no unit fails | Portal consent/revocation/restart, output/scale/hotplug, clipboard/input and long session-return soak; review native SELinux warnings without disabling enforcement or guessing labels. |

## P6 — Long-term release trust

| ID | Outcome | Current boundary | Required acceptance |
| --- | --- | --- | --- |
| P6.1 | Resolve immutable base inputs once per release | x86 source pins the reviewed manifest for all three editions and records it in each candidate receipt. Signed matrix readback and ARM remain open. | Immutable base inputs recorded once and consumed consistently by all same-architecture editions. |
| P6.2 | Produce SBOM and provenance for each image | Open / acceptance not complete | Exact digest-linked SBOM/provenance on a separately budgeted workflow, not release-critical disk exhaustion. |
| P6.3 | Security-release cadence for all editions | Nov25 triage found one open medium [Dependabot alert #21](https://github.com/moalfarras-sys/moos-image/security/dependabot/21) for minimatch in the workstation analysis-tools lockfile. A fresh source-profile install resolves the optional caller to 11.0.1 and preserves the publisher archive. Verify the GitHub alert closes on main and the running workstation selects the repaired generation | The cadence of release cycles is the security cadence of MoOS: schedules only build candidates. Triage upstream advisories daily; target a qualified cycle weekly and start urgent affected-input qualification within24h. Publish affected editions, mitigation and delivery status; an unproven candidate never bypasses gates to meet a deadline. |
| P6.4 | Add staged rollout and release health | Open / acceptance not complete | Staged rings, halt/rollback criteria and actual field release health. |
| P6.5 | URL, Remote, AI and diagnostic security boundaries | Implemented/delivered within recorded scope; wider acceptance remains; the integrated audit cycle is signed/promoted. The Oct17 audit found zero open Dependabot/secret alerts and no Code Scanning analysis (404). See P6.3 for the Nov25 dependency alert. Static-analysis acceptance remains open | Auth/UID/URL/PIN/upload/secret boundaries and failure controls; native dependency advisories refuse release. |
| P6.6 | Establish support lifecycle and migration policy | Open / acceptance not complete | Published support/upgrade/rollback/EOL policy plus clear licences, attribution and official identity. |
| P6.7 | Reviewed Plasma seams before upstream transitions | Nov18 V3 boots signed1162 with Plasma/KWin6.8.3 and fixed native QtQuick6.11.2-3.1; earlier Qt/KWin old/fixed/seam/kernel controls remain in their receipts. Current build transition is stock7.3.4 plus composed-base EFI signature: PR308 must qualify exact bytes without widening gates. Canary libkgapi/kio-gdrive ABI refusal, physical hotplug/screen-removal and new-architecture/input acceptance remain separate | Actual matching stack, registered seams and native controls, complete native SDK/image, signed boot and installed acceptance on each architecture; unknown inputs refuse, never widen pins to bypass a failure. |
| P6.8 | Separate reviewed next-base transition lane | Open / acceptance not complete | Reviewed next-base packages, all native seams/boot/apps/identity gates and migration/support qualification. |
| P6.9 | Native user/developer participation | Beta integrated/promoted in .1022/.749; native launch/shutdown and ARM D-Bus controls pass, plus 34 API/11 native and actual Wayland/Oracle TLS flow. Both hosts boot delivered client bytes; actual .1022 native capture/shutdown passes and Oracle public health is ready. Capture retains Qt/portal-registration warnings; the recovered QApplication picker correction passes source native Arabic/English cancellation and physical Wayland readback; its signed installed selection/upload flow still needs acceptance. Branded DNS/onboarding/recovery/full moderation UI/preferences/endurance remain open | Real authenticated service/client, private image attachments, account isolation and bounded uploads, admin moderation, retry/offline and promoted-release notifications; no secrets or automatic screenshots. |

## Development-machine profile

The physical PC is a MoOS engineering station. Its setup must be reproducible,
not an undocumented pile of host changes.

The first slice is implemented: `just workstation-check` runs
`scripts/setup-development-machine.sh --check` on the host, including when
invoked from VS Code Flatpak. It reads signed-origin state, real `/var` space,
tool paths, native SDK availability, KVM access and redacted GitHub readiness.
It installs nothing and does not launch apps. A successful inventory is not a
successful SDK build. `.vscode/extensions.json` carries the shared editor
recommendations; machine-specific paths remain local.

The [October 14 workstation audit](WORKSTATION_20261014_AR.md) adds actual
QML old/fixed/live-startup evidence, .NET host/Flatpak Arabic execution,
C++/Go/Rust/Java builds, and native Flutter analyze/test/Linux-build evidence.
The same four MCP servers pass protocol/call checks; Codex and VS Code local
registration is recorded separately from active-session discovery. Preserve
the original failures, private backups and the compatible GitHub extension.
All optional extension flows, subscriptions/quotas and the complete auditable
cross-machine provisioning profile remain acceptance work, not green by inventory.
One existing live Island first-token probe timed out during a repeated native
gate; 15 private diagnostic trials passed. Component completion precedes model
readiness, but the failure's cause is unproven. Preserve the failed log and
investigate without weakening the gate or claiming a product correction.

The optional [analysis-tools profile](../scripts/workstation/analysis-tools/README.md) now preserves REA6.7/Ghidra12.1.4 with complete npm pins, official archive checks, existing SDK reuse and exact private launcher backups. Native canonical CLI/MCP fixture open/analyze/close and read-only installed checks pass. Fresh extraction/npm-ci, canonical function analysis and unchanged-file installer rerun pass, with temporary test payloads retired. Its earlier direct SDK protected-process cleanup refusal is retained as unqualified. Final maintained source gates remain required before integration. This adds no OS payload or client credentials.

The remaining provisioning slice must:

- install editor/SDK/debug tools in user sandboxes or Toolbx/Distrobox-style
  development containers where possible;
- configure Git and GitHub authentication interactively without storing tokens
  in the repository;
- install QEMU/KVM, image, accessibility, performance and network-debug tools
  through an auditable profile;
- verify Podman, `just`, Flutter/MoPlayer, .NET/MoRemote, QML and Python gates;
- keep the report free of credentials and private configuration;
- be idempotent and support `--check` without mutation.

Do not layer compilers onto the immutable host merely for convenience. Do not
put API keys in `.env`, committed config, shell history or test fixtures.

Performance work starts with repeated measurements, not RPM size guesses.
Oracle A1 and the NVIDIA workstation share the development source; boot totals
and autostart choices belong to the measured device. Read PROJECT_STATE.md and
the current audit for baseline, workload and exact evidence. P5.4 requires repeated cold
boots and an actual idle interval; P5.6 requires bytes/headroom and reverse
dependencies before payload removal. SDKs remain in development environments.

## Documentation policy

- `README.md`: stable entry point and repository workflow.
- `PROJECT_STATE.md`: current measured state, normally under 200 lines.
- `docs/DEVELOPMENT_PLAN.md`: this plan and task status.
- `RELEASE.md`: release contract.
- `docs/AGENT_GUIDE.md`: operational traps that remain true.
- Component-local documents: only live architecture or operating instructions.
- Git history: incident diaries, old plans, rejected visuals and screenshots.

No completed task is appended as a narrative. Replace the old state with the
new measured state. Evidence generated by CI belongs in the workflow artifact;
only a small canonical fixture belongs in Git when a test consumes it.

## Sources

1. KDE Community, [Plasma 6 release schedule](https://community.kde.org/Schedules/Plasma_6), accessed 2026-09-13.
2. KDE, [Plasma 6.7.5 release information](https://kde.org/info/plasma-6.7.5/), 2026-09-08.
3. bootc project, [Managing upgrades and rollback](https://bootc.dev/bootc/upgrades.html), accessed 2026-09-13.
4. systemd project, [Automatic Boot Assessment](https://systemd.io/AUTOMATIC_BOOT_ASSESSMENT/), accessed 2026-09-13.
5. Flatpak project, [Basic concepts: sandboxes and portals](https://docs.flatpak.org/en/latest/basic-concepts.html), accessed 2026-09-13.
6. Flatpak project, [Introduction and packaging boundaries](https://docs.flatpak.org/en/latest/introduction.html), accessed 2026-09-13.
7. Android Open Source Project, [Virtual A/B overview](https://source.android.com/docs/core/ota/virtual_ab), accessed 2026-09-13.
8. KDE Developer, [Plasma themes and plugins](https://develop.kde.org/docs/plasma/), accessed 2026-09-13.
9. Qt, [SpringAnimation](https://doc.qt.io/qt-6/qml-qtquick-springanimation.html) and [Behavior](https://doc.qt.io/qt-6/qml-qtquick-behavior.html), accessed 2026-09-13.
10. KDE, [KNotification configuration implementation](https://github.com/KDE/knotifications/blob/master/src/knotifyconfig.cpp), accessed 2026-09-13.
11. KDE Community, [Plasma 6 release schedule](https://community.kde.org/Schedules/Plasma_6) (6.8: beta 2 2026-09-24, release 2026-10-14; 6.9 release 2027-02-23), accessed 2026-09-24.
12. David Edmundson, [EX-11: Prepping for Plasma's last X11-supported release](https://blog.davidedmundson.co.uk/blog/596/), and Phoronix, [KDE Plasma 6.8 will go Wayland-exclusive](https://www.phoronix.com/news/KDE-Plasma-68-Wayland-Exclusive), accessed 2026-09-24.
13. Fedora Magazine, [Announcing Fedora Linux 45 Beta](https://fedoramagazine.org/announcing-fedora-linux-45-beta/) (final target 2026-10-20, Plasma 6.7), accessed 2026-09-24.
14. Plymouth, [`ply-boot-splash.c` on `main`](https://gitlab.freedesktop.org/plymouth/plymouth/-/blob/main/src/libply-splash-core/ply-boot-splash.c) (`ply_boot_splash_free()` still leaves `on_new_frame` armed), read 2026-09-24.


Primary-source decisions refreshed2026-10-28 are linked beside each recommendation
in [Upstream selection](../skills/moos-engineering/references/upstream-selection.md).
Older dated references above explain historical transitions, not current version
selection. Earlier Oct15–17 narratives remain in Git and their evidence receipts;
current status belongs only to the active batch and P-rows above.

Additional adapter sources retained from the Oct17 review:
[Flatpak lifecycle](https://docs.flatpak.org/en/latest/using-flatpak.html),
[F-Droid signed indexes](https://f-droid.org/docs/All_our_APIs/),
[F-Droid APK signing](https://f-droid.org/en/docs/Signing_Process/),
[Waydroid properties](https://docs.waydro.id/usage/waydroid-prop-options),
[systemd service lifetime](https://github.com/systemd/systemd/blob/main/man/systemd.service.xml)
and [transient services](https://github.com/systemd/systemd/blob/main/man/systemd-run.xml).

Nov8 primary-source comparison: [Plasma6.8.2 changes](https://kde.org/announcements/changelogs/plasma/6/6.8.1-6.8.2/),
[GNOME51](https://release.gnome.org/51/) and
[COSMIC epoch1.11.0](https://github.com/pop-os/cosmic-epoch/releases/tag/epoch-1.11.0).
Prioritize actual keyboard/modal focus, finite reduced motion, touch and
per-device GPU proof in MoOS's existing native owners. Release notes inform
selection; delivered MoOS behavior still requires its own installed evidence.
