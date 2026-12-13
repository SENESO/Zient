# القرارات اللي الريبو ده مبني عليها

كل قرار هنا إما جه من Eslam في المحادثة، أو اتاخد في الكود ومسجّل عشان يبقى قابل للنقض. القرارات اللي جاية من المحادثة مكتوب جنبها إنها ليه.

---

## ١. الأساس: Ubuntu 26.04 LTS، ومش من الصفر

**القرار:** Zient مبنية على Ubuntu 26.04 LTS "Resolute Raccoon" (نزلت ٢٣ أبريل ٢٠٢٦: GNOME 50، kernel 7.0، Wayland بس).

**ليه:** خمس سنين تحديثات أمنية من Canonical لحد أبريل ٢٠٣١ مجانًا، وأوسع دعم هاردوير على لينكس، وكل التوزيعات الشبيهة في السوق (Zorin وelementary وغيرهم) أوبنتو تحتها، فأي مشكلة حد كتب عنها قبلك.

**التمن:** سياسة Canonical (IPRights Policy) بتطلب إزالة علاماتها من أي نسخة معدّلة قبل الـ redistribution. القايمة لسه متعملتش، وهي القرار المفتوح رقم ٣ في الـ README.

---

## ٢. الشل: GNOME 50، مش Plasma

**القرار:** GNOME.

**ليه:** GNOME في `main` يعني Canonical بترقّع الشل نفسه ٥ سنين. Plasma في `universe`، وKubuntu LTS دعمها ٣ سنين. الـ LTS بيقفل نسخة GNOME طول الدورة، فالإضافات اللي اتظبطت على 50 مش هتتكسر كل ٦ شهور. وDash to Dock وTiling Assistant وAppIndicators بيتصانوا جوّه أوبنتو نفسها في `gnome-shell-ubuntu-extensions`، مش extension لفرد بيقفل في أي وقت.

**الشكل:** الشكل الماك اتشال من الخطة. اللي فاضل: أزرار الشبابيك شمال (متطبق في `99_zient.gschema.override`)، دوك، وخط Inter.

---

## ٣. Secure Boot: السلسلة كلها من Canonical

**القرار:** shim موقّع من مايكروسوفت، grub موقّع من Canonical، kernel موقّع من Canonical. مفتاح Zient بيتستخدم للموديولات الإضافية بس.

**ليه:** المستخدم بياخد Secure Boot شغال من غير أي خطوة، ومن غير شهادة ومن غير كيان قانوني. ومفتاح خاص بينا للسلسلة كلها كان معناه شاشة زرقاء للمستخدم، أو كيان + شهادة + مراجعة shim-review.

**في mkosi:** `Bootloader=grub-signed` + `ShimBootloader=signed` + `UnifiedKernelImages=none`. لو `UnifiedKernelImages=auto`، mkosi هيبني UKI مش موقّعة والـ shim هيرفضها.

**التمن:** أي موديول out-of-tree محتاج MOK enrollment. ده مذكور في بروفايلات NVIDIA وBroadcom في `devices.json`.

---

## ٤. التحديثات: من repo بتاعنا، والإصلاح الأمني من Canonical

**القرار:** المستخدم بياخد التحديثات من `repo.zient.io` بمفتاح Zient، مش من أوبنتو مباشرة. إحنا بنسحب تحديثات Canonical، بنمر عليها، وبننشرها في repo بتاعنا، وبنقدر نأجلها.

**اللي مش بتاعنا:** كتابة الإصلاح الأمني نفسه. ده اللي Eslam قاله صريح: "التحديثات الامنيه عوزينها من شركه".

**حالة التنفيذ:** المستودع نفسه مش موجود. `etc/zient/release` فيه الـ URL، ومفيش apt source بيشاور عليه، لأن source لمستودع مش موجود بيكسر `apt update` على أي جهاز مثبّت.

---

## ٥. برامج ويندوز: تلات runtimes، مش Wine واحد

**القرار:**

- **Wine 11** للتطبيقات العادية (Office وأمثاله). أوبنتو 26.04 فيها Wine 10.0، فـ 11 لازم ييجي من repo بتاعنا.
- **Proton 11** للجيمز عن طريق Steam.
- **Neutron** لأدوبي. ده مشروع خارجي (LGPL، بيتا ٢، ديسمبر ٢٠٢٦) بيشغّل الـ Adobe suite كامل على Wine 11.10 بحوالي ٢٦٠ patch. بناه على إنه runtime، مش بنعيد كتابته.

**ليه مش Wine واحد:** كل واحد فيهم ليه patchset ومستوى نضج مختلف، وخلطهم في prefix واحد هو أسرع طريقة لتكسير التلاتة.

**التمن:** Neutron لسه بيتا، والـ CLI بتاعه مش موثّق عندنا، فـ `runtimes.json` فيه `command: null` والـ runner بيرفض يثبّت عليه.

---

## ٦. الـ zero-config: بصمة جهاز، مش اسم شيبسيت

**القرار:** عند التثبيت وعند أول boot، Zient بتقرا DMI وPCI وUSB وبتطلع "بصمة جهاز" مفتاحها موديل الجهاز نفسه.

**ليه:** الشيبسيت بيقولك إن فيه شريحة Intel. الموديل هو اللي بيقولك إن اللابتوب ده شاشته OLED وواي فايه بتاعه MediaTek وكاميرته IPU6. الفرق ده هو كل الفرق لما تحاول تصلّح جهاز من غير ما تسأل صاحبه.

**التنفيذ:** `devices.json` بنفسه هو قاعدة البيانات، والـ rules بتتقري بالـ priority. الجهاز اللي مفيش له قاعدة بياخد `default` بدل ما يفشل.

---

## ٧. درايفرات: in-tree بس اللي نقدر عليه

**القرار:** أي درايفر out-of-tree معناه DKMS، معناه هيتكسر مع كل kernel، معناه شغل مستمر علينا. فالافتراضي in-tree.

**الاستثناءات المعروفة، وكلها مسجّلة في البروفايلات:**

| الحالة | الحل | التمن |
|---|---|---|
| NVIDIA | `nvidia-driver-590` من أرشيف أوبنتو | DKMS + MOK |
| Broadcom Wi-Fi | `broadcom-sta-dkms` | DKMS + MOK |
| DisplayLink | evdi + درايفر DisplayLink | مش حر تمامًا |
| كاميرات IPU6 | أربع repos من إنتل + firmware مغلق + DKMS | لسه بتتـ upstream |
| بصمات | `libfprint` بس | ٩٥ سينسور USB من غير درايفر ومفيش حل ليهم |

---

## ٨. قرارات اتاخدت في الكود

- **mkosi 27، ومش أقل من 26.** `MinimumVersion=26` عشان `KernelModules=` وأشكال الـ booleans.
- **Type 1 boot entries** مش UKIs. السبب في القرار ٣.
- **`mkosi.repart/` مكتوبة بالكامل** (ESP ١ جيجا، BIOS boot ١ ميجا، root ١٥ جيجا ext4) بدل الافتراضي، لأن الافتراضي ESP ٥١٢ ميجا ومش واضح منه إيه اللي بيتحط فين.
- **ملفات البيانات JSON مش YAML.** `devices.json` و`runtimes.json` و`recipes/*.json` كلهم JSON: `python3` القياسي بيقراه من غير أي dependency، فالسكربتات بتشتغل على أي صورة فيها python3.
- **الـ recipe engine بيرفض بدل ما يخمّن.** `draft` أو مفيش checksum أو runtime من غير command = رفض. `--allow-unverified` بيتخطى أول اتنين، ومش بيتخطى checksum mismatch أبدًا.
- **الـ plymouth theme بـ `script` مش `two-step`.** عشان يبقى فيه براندنج حقيقي، بس السكربت متعمّد إنه صغير جدًا (مفيش `Math.*`، مفيش خطوط) لأنه مش متجرب على runtime حقيقي.

---

## ٩. Firefox: deb من Mozilla، وsnapd مش موجود

**القرار:** Firefox هو الـ browser الافتراضي، بيتشحن كـ deb من مستودع Mozilla الرسمي (`packages.mozilla.org`)، مش snap.

**ليه محتاج pin:** نسخة أوبنتو من `firefox` هي `1:1snap1-0ubuntu8`، deb انتقالي وظيفته الوحيدة إنه يركّب الـ snap. نسخة Mozilla هي `160.0.1~build1` من غير epoch. بمقارنة النسخ لوحدها، أوبنتو تكسب. فالـ pin في `/etc/apt/preferences.d/mozilla.pref` هو اللي بيمنع ده: Mozilla بأولوية ١٠٠٠، وfirefox من أوبنتو بـ ‎-1.

**الملفات:** المستودع والمفتاح والـ pin موجودين مرتين: في `mkosi.sandbox/etc/apt/` (عشان apt بتاع mkosi يشوفهم وقت تركيب الحزم) وفي `mkosi.extra/etc/apt/` (عشان يفضلوا على الجهاز المثبّت).

**التمن:** إحنا معتمدين على مستودع طرف تالت للـ browser الافتراضي. لو وقع، التحديثات بتتأخر، وapt بيفشل بدل ما يركّب الـ snap.

## ١٠. الترجمة: gettext، والإنجليزي لغة المصدر

**القرار:** كل نص المستخدم بيشوفه بيعدّي على gettext بـ domains مستقلة، والإنجليزي هو الـ msgid، والعربي كاتالوج كامل. اللغة اللي مفيش لها كاتالوج بترجع إنجليزي.

**اللي مش مترجم عن قصد:** أسماء الحزم، المسارات، أوامر الشل، وأسطر الـ log. رسالة خطأ مترجمة بمسار متترجم مش قابلة للبحث.

**اللغة:** عربي فصحى مبسّطة، جمل قصيرة، ومن غير روابط أدبية. المصطلح التقني اللي ليه مقابل عربي واضح بيتترجم (kernel → النواة، gpu → بطاقة الرسوميات)، واللي مفيش له مقابل مستقر بيفضل إنجليزي (checksum، prefix، runtime، recipe). السبب: البيع في مصر والخليج، والعامية المصرية بتقرا غلط عند مستخدم خليجي، والفصحى بتتقرا عند الاتنين.

**Calamares:** Qt، فترجمته `.ts` مش `.po`.

---

## ١١. برامج الإبداع: ArtCraft، من OCI remote موقّع مش من Flathub

**القرار:** المتجر بياخد تطبيقات ArtCraft من OCI Flatpak remote بتاعهم (`oci+https://getartcraft.com`)، والـ AppImage هو البديل لما flatpak مش موجود، والـ deb آخر اختيار.

**ليه:** ده أكتر مسار متحقق منه عندهم: الـ descriptor بيقول `Title=ArtCraft OCI`، وفيه مفتاح GPG (`ArtCraft Linux Release Signing Key`، fingerprint `2B76 741B 414A AD6C D33E 6312 13A0 05C0 B9D7 C3ED`)، و`SignatureLookaside` للتحقق. كل الـ 17 تطبيق لها `flatpakref` شغال على `ai.storyteller.<name>`، branch `stable`. الـ Flatpak كمان بيتحدّث مع `flatpak update`، فمش محتاجين نعيد بناء صورة عشان نسخة جديدة. الـ AppImage كبديل لأن flatpak مش موجود في كل تركيب، والـ deb آخر اختيار لأنه بيحط ملفات مش متدارة في `/usr`.

**التمن:** التطبيقات دي كلها early alpha أو in development. مفيش واحد منها stable، فمش بنحطها افتراضي في الصورة: المستخدم بيركّبها من المتجر، والمعالجات الافتراضية للصور وSVG وPDF بتتحول لها وقت التركيب بس. الـ AppImage بياخد 1.86 جيجا لو ركّبت الـ 17 كلهم.

**اللي مش بنعمله:** مش بناخد من مواقع تانية بتعمل "how to install ArtCraft": في نتايج بحث كتير على domains مش بتاعتهم (craftsuite.net، flatpark.org، craftingapps.org، artcraftwiki.com، إلخ). المصدر الوحيد اللي بنثق فيه هو getartcraft.com وgithub.com/storytold.

---

## ١٢. الصورة صغيرة، وكل حاجة تانية في المتجر

**القرار:** اللي بيتشحن في الصورة: GNOME، Firefox، Wine ومحرك الـ recipes، معالج الملفات، المتجر، ومسار التحديث. مفيش غير كده. الآلة الحاسبة، مدير الأرشيف، Tweaks، مدير الإضافات، محرر النصوص، Disks، System Monitor، Sushi، Passwords and Keys، Steam/Proton، Waydroid، LibreOffice، GIMP، Inkscape، Krita، Blender، OBS، VLC، Thunderbird، وتطبيقات ArtCraft: كلهم في `catalog.json` ومش في الصورة.

**ليه:** تلات أسباب، بالترتيب اللي قالهم Eslam: صورة أصغر، تحديثات أخف، وتنزيل أسرع على الاتصال البطيء. الصورة الصغيرة كمان معناها إن تحديث نظام مش بيلمس تطبيقات المستخدم: تطبيق من Flathub بيتحدث لوحده، والتطبيقات من apt بتدخل في نفس snapshot/rollback اللي بنبنيه.

**التمن:** أول تشغيل مش فيه آلة حاسبة ولا مدير أرشيف. المستخدم لازم المتجر، والمتجر محتاج إنترنت. عشان كده سايبين في الصورة: الطرفية (المتجر والـ updater بيعيشوا فيها)، وLoupe كمعالج افتراضي للصور لحد ما المتجر يركّب PhotoCraft، و`flatpak` نفسه، وMesa/Vulkan لأن الشل محتاجهم.

**الأرقام:** ٦٧ اسم باكيدج في القوايم التلاتة بعد التقليم، كان ٧٩. ١٢ باكيدج طلعوا (file-roller، gamemode، gnome-calculator، gnome-disk-utility، gnome-shell-extension-manager، gnome-sushi، gnome-system-monitor، gnome-text-editor، gnome-tweaks، mangohud، seahorse، steam-installer) وواحد دخل (flatpak). ده عدد أسماء في القوايم، مش عدد حزم مثبّتة: عدد الحزم المثبّتة بيطلع من `dpkg-query` بعد بناء حقيقي، والبناء لسه ما اتعملش هنا.

**Waydroid:** محجوب بصراحة، مش موعود. مش في أرشيف 26.04، وتعليمات Waydroid نفسها بتحيل على المستودعات الرسمية من Debian 14 وUbuntu 26.10.
