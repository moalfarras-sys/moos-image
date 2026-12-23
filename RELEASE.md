# MoOS release contract

هذا الملف يصف مسار الإصدار الحالي فقط. سجل الجلسات والـhandoffs ليس عقد نشر.

## القاعدة

لا يُنشر `latest` لأن container بُني بنجاح. المرشح المقبول هو digest موقّع من
revision واحد، ثم يُقلع artifact النهائي نفسه، ثم يُرقّى ذلك digest بعينه.

## دفعات الإصدار

بعد نجاح فحوص الطلب وبناء الصورة المحلية، احفظ SHA الكامل لدمج الدفعة
المراجعة. افحص المهام الجارية قبل بدء الإصدار. شغّل أمراً واحداً من شجرة
نظيفة واستبدل المتغير بقيمة الدمج التي سجلتها.

```bash
scripts/release-candidate.sh --expected-revision "$MERGE_SHA" --promote
```

- المسار الافتراضي `desktop` يحدّث `moos` لأجهزة x86 العامة. يتطلب توقيع
  الصورة وإقلاع قرصها مرتين وتثبيت ISO دون شبكة وإقلاع النظام المثبّت.
  يبقى ARM مستقلاً ويتحقق الأمر من مساره لنفس المصدر.
- استخدم `--full` عند نشر إصلاح أمني لكل القنوات أو تحديث أساس النظام أو
  النواة أو تعريف NVIDIA أو إعدادات Cloud. يضيف ذلك صورتي NVIDIA وCloud
  واختبار قرص مستقل لكل منهما. يلزم نجاح المجموعة كاملة قبل تحريك وسومها.
- أجهزة NVIDIA وخوادم Cloud تظل على آخر صورة موقعة لكل قناة حتى الإصدار
  الشامل. لا تغيّر قناة جهاز قسراً. يكشف `moos-device-plan` بطاقة NVIDIA
  على x86 ويعرض الانتقال إلى الصورة المتوافقة عند الحاجة. لا تثبّت تعريفاً
  منفرداً على النواة. Cloud يتضمن إعدادات خادم ودخول SSH.
- عند الدمج يفحص `build.yml` المصدر ولا يبني صور x86 مكررة. يبقى فحص صور
  طلبات الدمج قائماً. البناء الليلي يفحص الإصدارات الثلاثة في طابور منفصل
  ولا ينشرها. راجع تأخّر القنوات المتخصصة قبل كل دفعة أمنية.
- تتوقف عمليات الدمج أثناء تأهيل المرشح حتى نجاح الترقية أو فشل الدورة.
  أي تغيير في الشجرة يحتاج مرشحاً جديداً. سجلّ التشغيل وبصمة المرشح يحددان
  المجموعة المختارة. لا تخلط أدلة إصدار سطح المكتب مع أدلة الإصدار الشامل.


## x86

قراءات حالة GitHub في أمر الدفعة تُعاد فقط للأخطاء المؤقتة، بحد ثلاث محاولات
ومهلة 30 ثانية لكل واحدة ثم 5 ثوانٍ للإيقاف، وانتظار 2/4 ثوانٍ بين المحاولات.
يُطبع رقم run فور نجاح dispatch. تعذّر قراءة قائمة البناء يوقف الدفعة؛ لا يعني
أنها فارغة. أوامر dispatch والترقية لا تُعاد تلقائيًا، ومطابقة revision
والـdigests وattempt تبقى إلزامية.

1. ثبّت branch نظيفًا وشغّل البوابات المحلية (`just check`). لا تغيّر tree بعد
   بدء المرشح.
   عند تنسيق الدفعة بعد انتظار بناء سابق، مرّر
   `--expected-revision <full-40-character-sha>` إلى أمر الإصدار؛ يعيد جلب المرجع
   ويرفض تغيّره قبل أول قراءة Actions أو dispatch. احفظ SHA الناتج عن الدمج،
   ولا تسمح لانتظار CI باختيار `main` أحدث لم يخضع للمراجعة. هذا فحص دخول
   إضافي؛ تطابق الشجرة والتوقيع وrevision لكل run عند الترقية تبقى إلزامية.
   اقرأ مرجع أساس x86 بالأمر `python3 scripts/ci/x86-base-ref.py`. عند تحديثه
   تحقّق من توقيع الصورة وطبقة النواة، ثم حدّث مرجع `Containerfile` ومرجع
   اختبار Plasma وملف `build_files/smocf05/manifest.json` معاً. البناء الليلي
   يفحص أحدث مدخل على القناة، وبناء الإصدار يستخدم البصمة التي راجعتها.
2. شغّل **Build MoOS image** يدويًا على branch بنفس قيمة `scope`. تُدفع كل صورة مختارة بوسم
   `candidate-<run-id>-<sha12>` فقط، وتُوقّع، ويرفع كل matrix job ملف
   `moos-candidate-proof-<edition>/candidate.txt`.
3. استخرج المراجع الدقيقة لكل editions من proofs وشغّل على **نفس revision**:

   - **Build MoOS disk image (qcow2)** مرة للصورة العامة، ومرة لكل من
     `moos-nvidia` و`moos-cloud` في الإصدار الشامل، مع `image-ref=<exact edition ref>`؛ يجب أن ينجح sealing وUEFI
     والإقلاع وإعادة الإقلاع والإطفاء ورفع proof لكل واحدة.
   - **Build MoOS Live ISO** مرة واحدة مع `image_ref=<exact moos ref>`؛ يجب أن
     يقلع ISO النهائي read-only إلى live desktop، يرى offline image بالدجست نفسه،
     يثبتها، يقلع النظام المثبت، ثم يطفئ نظيفًا.

4. لا تستخدم **Re-run jobs** لهذه runs؛ promotion يقبل `run_attempt == 1` فقط.
   أصلح السبب وشغّل workflow_dispatch جديدًا كي لا تختلط artifacts بين attempts.
   إذا فشل إثبات **واحد** لسبب خارجي لا علاقة له بالمرشح (مثال 2026-09-17: تعذّر وصول
   runner إلى مرايا التوزيعة أثناء بناء ISO، run `35275716160`)، شغّل ذلك الـworkflow
   وحده من جديد على `main` بالمرجع نفسه (`image_ref`/`image-ref`)، ثم شغّل الترقية يدويًا
   بالـrun id الجديد مع بقية الـIDs. `scripts/release-candidate.sh --promote` لن يرقّي
   في هذه الحالة، وهذا صحيح: لقد سجّل فشل أحد إثباتاته.
5. ادمج branch بطريقة تحفظ candidate commit كـancestor وتجعل tree النهائي على
   `main` مطابقًا له (merge commit مناسب). أي تغيير source بعد الأدلة يفرض مرشحًا
   جديدًا.
6. من `main` شغّل **Promote boot-proven MoOS x86 release** وأدخل candidate
   revision و`scope` ومعرّفات البناء وقرص النسخة العامة وISO. أضف معرّفي
   قرصي NVIDIA وCloud فقط مع `full`. يتحقق المسار من الآتي

   - تطابق candidate tree مع tree الجاري على `main` لحظة الترقية؛
   - نجاح المهام المختارة ومساراتها وSHA وattempt؛
   - تطابق نطاق الإصدار في كل manifest؛
   - signed OSTree origin في إقلاعي QCOW2؛
   - live/offline digest وإطفاء ISO؛
   - cosign والـOCI revision لكل digest.

   بعدها يجهز ويفحص وسوم التاريخ للنسخ المختارة، ثم يحرّك `latest` لها وحدها.
   عند فشل التحقق يعيد وسوم القنوات المختارة إلى البصمات السابقة.

الـQCOW2 x86 اسمه `moos-ci-verified-disk-qcow2` وهو CI fixture بلا credential
قابل للاستعمال البشري. ملف التثبيت العام لنسخة سطح المكتب هو `moos-live-iso`.
لتثبيت Cloud x86‑64 على قرص فارغ، استخدم [دليل MoOS Cloud](docs/MOOS_CLOUD_INSTALL.md)
الذي يتحقق من الصورة الموقّعة ويهيّئ مفتاح SSH للمستخدم على القرص الجديد.

إثبات ISO في CI لا يثبت أن رابط التحميل العام يعمل. بعد الترقية، اتبع
[`docs/PUBLIC_DOWNLOADS.md`](docs/PUBLIC_DOWNLOADS.md) لحفظ الملف الموقّع نفسه،
ورفعه إلى مضيف ملفات كبيرة، وفحص التحميل الكامل قبل تفعيل صفحة الموقع.

## ARM

`build-arm.yml` هو pipeline واحد: native aarch64 candidate → cosign → QCOW2 →
sealing إلى signed origin → UEFI/runtime/reboot/poweroff proof → artifact →
promotion. Job `promote` يحتاج نجاح `[build, disk]`، ولا يعمل على PR أو branch
dispatch. أمر دفعة الإصدار يعيد استخدام pipeline مطابق للـSHA والفرع في محاولته
الأولى، سواء اكتمل بنجاح أو ما زال جاريًا؛ يقبل push على main أو workflow_dispatch
فقط، ويعيد قراءة بياناته قبل اعتماده. لا يعتمد scheduled أو PR أو محاولة معادة،
ولا يعتبر البناء وحده إثبات إقلاع: ينتظر نتيجة pipeline الكامل.
تعليمات Oracle وUTM وfirst boot في
[`docs/MOOS_ARM_ORACLE.md`](docs/MOOS_ARM_ORACLE.md).

## الجهاز الحقيقي

قبل stage أو reboot:

- أثبت وجود deployment rollback موقّع وصالح.
- سجّل digest الجاري والوحدات الفاشلة وboot timing.
- لا تستخدم tag غير مثبت؛ update backend يحل `latest` ثم يثبت exact signed digest.

بعد تطبيق الإصدار: راقب الإقلاع بصريًا، ثم شغّل `moos-selfcheck` و
`tests/post-update-check.sh`، وافحص system/user failed units وkernel warnings،
واختبر تطبيقات MoOS والـGPU والصوت والشبكة وBluetooth وsuspend/resume وإعادة
الإقلاع والإطفاء. أي بند لم يُختبر فعليًا يُذكر صراحة ولا يُستنتج من الكود.
