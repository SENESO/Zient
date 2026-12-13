# إيه اللي اتأكدت منه، وإزاي، وإيه اللي لأ

التاريخ: ١٣ ديسمبر ٢٠٢٦. البيئة: Ubuntu 22.04 container، من غير root، Python 3.10.

---

## اللي اتعمل فعلًا

### ١. إعداد mkosi

```
$ PYTHONPATH=<mkosi v27.1 source> python3 -m mkosi summary
exit=0, no output on stderr
```

النتيجة: `Release: resolute`، `Repositories: restricted universe multiverse`، `Bootloader: grub-signed`، `ShimBootloader: signed`، `UnifiedKernelImages: none`، `Initrd Profiles: plymouth`، `Image Version: 26.04.20261213` (من `mkosi.version`)، `Repart Directories: mkosi.repart`، `Checksum: yes`. مفيش أي warning عن setting مش معروف.

ده معناه إن الـ syntax صح بالنسبة لـ 27.1، ومش معناه إن البناء هينجح.

### ٢. أسماء الحزم

نزّلت فهارس أوبنتو 26.04 الحقيقية (main 1.8MB، restricted 188KB، universe 20MB، multiverse 352KB) وقرأت ٧٥٣١٧ اسم باكيدج. كل اسم في الطبقات التلاتة اتفحص واحد واحد. اللي طلع مش موجود واتشال:

| الاسم القديم | البديل |
|---|---|
| `p7zip-full` | `7zip` |
| `policykit-1` | `pkexec` + `polkitd` |
| `steam` | `steam-installer` |
| `bcmwl-kernel-source` | `broadcom-sta-dkms` |
| `umu-launcher` | مش موجود في أوبنتو خالص |
| `bottles` | مش موجود (Flatpak بس) |
| `fonts-noto-arabic` | العربي في `fonts-noto-core` |

### ٣. الـ recipes

```
$ python3 -c "jsonschema.Draft202012Validator.check_schema(schema)"
schema is valid draft 2020-12

$ zient-wine validate
adobe-photoshop-2021: ok
game-elden-ring: ok
office-2016: ok
```

`game-elden-ring` اتأكد من Steam store API: appid 1245620، الاسم `ELDEN RING`، Windows بس (مفيش Linux build)، ١٢ جيجا RAM، ٦٠ جيجا مساحة.

### ٤. الـ runner

`tests/test_wine.py` بيثبّت recipe كاملة على `wine` و`winetricks` مزيّفين (shell scripts بتسجّل الأوامر). اللي اتأكد:

- prefix بيتعمل تحت `--prefix-root`.
- `wineboot -u`، `reg add ... Version`، `DllOverrides`، `winetricks -q corefonts`، installer بالـ silent args، والـ registry step، كلهم بيتنفذوا بالترتيب.
- launcher `.desktop` بيتكتب بـ `Exec=zient-wine run test-app`.
- checksum mismatch بيرفض حتى مع `--allow-unverified`.
- recipe `draft` بيترفض.
- runtime بـ `command: null` بيترفض في `plan` وفي `install`.
- `plan` مش بيعمل أي حاجة على الديسك.

### ٥. اكتشاف الهاردوير

اتشغّل على الجهاز اللي اتكتب عليه الكود (VM): طلع `device id 58bf55c8d374a4fd`، `Cloud Hypervisor cloud-hypervisor`، مفيش GPU، والخطة `vm` بباكيدج `spice-vdagent`. اتأكدت إن جهاز إيثرنت Intel مش بيتحسب GPU (الـ class هو الفرق).

`tests/test_hwd.py` بيغطي: NVIDIA GPU، Intel GPU، Intel ethernet، Broadcom Wi-Fi مقابل تخزين Broadcom، chassis لابتوب، كشف VM، الـ fallback، ودمج بروفايلين للابتوب بـ NVIDIA.

### ٦. أول boot

```
$ zient-firstboot --dry-run --root /tmp/fbtest/root --state-dir /tmp/fbtest/state
planned 1 actions: package:spice-vdagent
report written to /tmp/fbtest/state/report.txt
dry run: no marker written
```

### ٧. البراندنج

الصور اترندرت بـ ImageMagick من الـ SVG واتشافت بعيني: اللوجو (مربع داكن بـ Z أزرق) والـ wallpaper (تدرّج داكن + اللوجو المائي بشفافية ١٠٪). أول render كان فيه مربع غامق باين حوالين اللوجو المائي، واتصلح بعمل نسخة من الـ mark من غير خلفية.

`tests/test_branding.py` بيتأكد إن كل صورة مذكورة في `theme.txt` أو `zient.script` أو `branding.desc` موجودة فعلًا، وإن `os-release` متسق مع `lsb-release`، وإن الـ gschema override بيتقرا.

### ٨. الترجمة وFirefox

- الكاتالوج العربي اتجرب فعلًا: `LANGUAGE=ar` طلّع مخرجات عربية من `zient-hwd` و`zient-firstboot` و`zient-wine`، و`LANGUAGE=en` رجّع الإنجليزي. الأعمدة في التقارير بتتحسب من طول الكلمة المترجمة، فمش بتتكسر.
- `.mo` بتتبني بـ `tools/po2mo.py` (مكتبة قياسية بس) وبتتحمّل بـ `gettext.translation` في الاختبارات.
- اختبار بيمنع ترجمة بتفقد `%s` أو بتغيّر `--installer`.
- Firefox: المستودع والمفتاح والـ pin موجودين في `mkosi.sandbox/` و`mkosi.extra/`، و`mkosi summary` لسه نضيف بعد الإضافة.
- `firefox` في أوبنتو هو `1:1snap1-0ubuntu8` (انتقالي للـ snap)، وMozilla عندها `160.0.1~build1`. من غير الـ pin، apt بيختار الـ snap.

### ٩. معالج الملفات ومعالج أول تشغيل

اتأكدت من غير desktop:

- `.deb`: اتبنى أرشيف ar حقيقي في الاختبار، والـ control اتقرا (اسم، إصدار، معمارية، اعتماديات). حزمة arm64 على amd64 بتترفض. الاعتماديات الناقصة بتتقال ومش بتمنع. البدائل `a | b` بتتحسب صح.
- `.apk`: zip حقيقي فيه `lib/arm64-v8a/`، والرفض بيذكر الـ ABI والجهاز وWaydroid في نفس الرسالة. ملف APK بمعمارية الجهاز مش بيترفض بسبب الـ ABI.
- `.AppImage`: ELF بعلامة `AI\x02` بيتعرف عليه، وELF بدون العلامة بيترفض، ومعمارية مختلفة بتترفض.
- `.flatpakref`: اتبنى INI واتقرا الاسم والمصدر.
- `.exe`: من غير recipe بيترفض، ومع recipe بيوجّه لـ `zient-wine install`.
- ملف عشوائي وملف مش موجود: رفض برسالة واضحة.
- معالج أول تشغيل: اللغات، حالة الشبكة (بـ nmcli مزيّف وsysfs مزيّف)، وتحويل نتيجة الهاردوير لكلام. رسالة NVIDIA بتذكر إعادة التشغيل، والجهاز الافتراضي بيقول إنه افتراضي.

ما اتأكدتش: النافذتين نفسهم. GTK4 وlibadwaita مش موجودين هنا، فالكود بيتحقق منه بـ py_compile بس. لازم desktop حقيقي.

### ١٠. الـ CI

- الـ workflow بيتقرا كـ YAML، والـ jobs والاعتماديات صح.
- كل بلوك `run:` بيتحقق بـ `bash -n`، وسكربت QMP المدمج بيتحقق بـ `compile()`.
- الأعلام اللي الـ workflow بيستخدمها اتجربت فعلًا على mkosi 27.1 بـ `mkosi summary`:
  - `--compress-output=no` بيطلّع `Compression: none`.
  - `--kernel-command-line=console=ttyS0 loglevel=5` بيضيف على سطر الأوامر الموجود.
  - **لقيت مشكلة**: الشكل `--kernel-command-line "value"` (بمسافة) بيتبلع بصمت ومش بيتطبق. لو كان فضي كده، الـ serial log كان هيطلع فاضي والـ boot job كان هيفشل من غير سبب واضح. اتصلح للشكل بـ `=`.
- الـ workflow ما اشتغلش على GitHub لسه، لأن مفيش repo. كل اللي فوق تحقق محلي.

### ١١. الاختبارات كلها

```
$ ./tests/run.sh
111 tests, OK
```

---

## اللي ما اتعملش، وليه

### البناء الكامل

اتجرب فعلًا، واتوقف لأسباب في البيئة مش في الريبو:

1. `mkosi build` الأول فشل بـ `ToolsTree=none` (قيمة مش موجودة؛ mkosi بيقرا الـ ToolsTree كمسار).
2. مع `ToolsTree=default` فشل لأن الـ tools tree بتاع Debian محتاج `debian-archive-keyring` على الـ host، والملف مش موجود (`/usr/share/keyrings/debian-archive-keyring.gpg` غايب)، ومفيش root لتركيبه.
3. مع `ToolsTreeDistribution=ubuntu` + `ToolsTreeRelease=resolute` البناء بدأ فعلًا ونزّل حزم الـ tools tree من أرشيف أوبنتو، بس الجلسة قُتلت لأن الـ container بيقتل العمليات المنفصلة بعد كل أمر، ومفيش وقت كفاية لبناء كامل جوّه الجلسة.

يعني: **الصورة ما اتولدتش**. الافتراض الأساسي (إن mkosi بيطلّع صورة bootable بالسلسلة الموقّعة) لسه افتراض.

### بناء جزئي نجح (بعد ما التقرير الأول اتكتب)

بعد ما التقرير ده اتكتب، اتعمل بناء مصغّر: `Format=directory`، حزم `ubuntu-minimal` + `linux-generic` + `shim-signed` + `grub-efi-amd64-signed` + `plymouth`، مع `ToolsTreeDistribution=ubuntu`. البناء وصل لآخره وطلع شجرة ٣.١ جيجا، والجلسة قتلته في خطوة الـ normalize الأخيرة، فمفيش `.raw` اتعمل.

المهم إن ده اتأكد فعلًا:

```
efi/EFI/BOOT/BOOTX64.EFI     <- shim
efi/EFI/BOOT/grubx64.EFI     <- grub الموقّع
efi/EFI/BOOT/mmx64.efi       <- MokManager
efi/EFI/ubuntu/grub.cfg      <- redirect
efi/grub/grub.cfg            <- Type 1: linux /ubuntu/<kver>/vmlinuz + initrd
efi/grub/fonts/unicode.pf2
```

يعني سلسلة Secure Boot بتترتب زي ما هي مكتوبة في `mkosi.conf`، والـ Type 1 entries بتتولد بالكيرنل الموقّع. اللي لسه مش متأكد منه: إن الصورة بتقلع، وإن الـ GNOME desktop كامل بيتبني.

### إعداد مقترح لأول بناء حقيقي

على أوبنتو 26.04 بـ root:

```sh
sudo apt install mkosi
make image
```

ولو الـ host مش أوبنتو، أو الـ tools tree فشل في الـ keyring، ضيف لـ `mkosi.conf`:

```ini
[Build]
ToolsTreePackages=debian-archive-keyring ubuntu-keyring
```

### حاجة اتصلحت أثناء التحقق

الـ Makefile كان بيكتب `mkosi -p live`، و`-p` في mkosi معناها `--package` مش `--profile`، فكانت بتضيف باكيدج اسمه `live` بدل ما تفعّل البروفايل. اتأكدت من ده بـ `mkosi summary` (البروفايل ماكانش بيتحمّل و`calamares` مش في القايمة)، واتصلحت لـ `--profile=live` واتأكدت إن `calamares` بقى موجود.

### ٧. مسار التحديث

اتجرب فعلًا:

- `repo/scripts/zient-repo-key.sh` — اشتغل من الأول لآخر مرة بـ `gpg` حقيقي: طلع مفتاح ed25519، صدّر `zient-archive-keyring.gpg`، وطلع نفس الـ fingerprint في التاني. لما اتنفّذ تاني رفض يعمل مفتاح جديد وخرج بـ exit 1.
- `repo/scripts/zient-repo-sync.sh --dry-run` — طلع نفس ترتيب aptly (mirror، snapshot، merge، publish) من غير ما يلمس حاجة، ورفض يـ publish من غير `-gpg-key`.
- `zient-repo-enable` — على جهاز من غير keyring: خرج بـ exit 2 وقال `the Zient keyring is not installed yet` وما كتبش `/etc/apt/sources.list.d/zient.list`.
- `zient-snapshot` / `zient-rollback` — على مجلد snapshots مزيّف: list فاضي، list بعد snapshotين، `use --latest`، `use <name>`، `normal`، واسم مش موجود → exit 2. الـ grubenv اتكتب ١٠٢٤ بايت بالظبط زي ما GRUB متوقع.
- `zientupdate.py` — على fixture لـ `apt-get -s dist-upgrade` حقيقي: قرا الحزم، حسب حجم التنزيل، قدّر الوقت، وطلع رسالة الفشل الصح لكل نوع خطأ.

ما اتجربش، ومحتاج تركيب حقيقي:

- إن الـ `DPkg::Pre-Invoke` hook بيعمل btrfs subvolume فعلًا جوه الصورة. الـ hook اتأكد إنه في المكان الصح وفي الـ syntax الصح، بس مفيش btrfs هنا.
- إن GRUB بيقلع من الـ snapshot. `snapshots.cfg` اتولد من سطور `grub.cfg` حقيقية من mkosi، بس مفيش إقلاع.
- إن الـ aptly publish بيتقرا من جهاز فيه المفتاح (`repo.zient.io` مش موجود لسه).
- إن التحديث بيكمل من الأول لآخر مرة على نظام شغال.

### ٨. المتجر (ArtCraft)

اتجرب فعلًا، من getartcraft.com وGitHub بس:

- `https://getartcraft.com/artcraft-oci.flatpakrepo` — رجع `application/x-flatpak-repo`، فيه `Url=oci+https://getartcraft.com`، و`GPGKey` لمفتاح `ArtCraft Linux Release Signing Key` (fingerprint `2B76741B414AAD6CD33E631213A005C0B9D7C3ED`)، و`SignatureLookaside`.
- الـ ١٧ `flatpakref` (`/apps/<name>/<name>-oci.flatpakref`) كلهم رجعوا 200 وكلهم `Name=ai.storyteller.<name>`، `Branch=stable`.
- GitHub API: الـ ١٧ repo موجودين تحت `storytold`، رخصة Apache-2.0 (والـ READMEs بتقول MIT OR Apache-2.0)، وآخر release لكل واحد فيه `linux-x86_64` assets. الـ digests اللي في الـ catalog هي الـ digests المنشورة نفسها.
- نزّلت `anicraft-0.3.0-linux-x86_64.AppImage` (٣٢.٤ ميجا): الـ sha256 المحلي = `2f6ed01e0e4ffa17c5d771227836113e0323a806ee0a7d8be3530a000322c911` = الـ digest المنشور. و`zientfiles.inspect_appimage` عليه رجع `kind=appimage`, `architecture=amd64`, `blocking=[]`.
- ١٨١ اختبار بيمشوا، منهم ٣٩ للمتجر: الـ catalog بيطابق الـ schema، الأسماء والأرقام والإصدارات متسقة، والـ route بيتغير حسب وجود flatpak، والـ handler plan بيدي الـ mime الصح للتطبيق المثبّت بس.

ما اتجربش:

- `flatpak remote-add` و`flatpak install` من الـ OCI remote. مفيش flatpak في بيئة البناء، والـ catalog بيبني الأوامر بس.
- إن أي تطبيق بيفتح. مفيش واحد منهم اتشغّل.
- إن الـ OCI remote بيقبل التثبيت من غير Flathub runtime repo (الـ flatpakref نفسه بيقول `RuntimeRepo=https://dl.flathub.org/repo/flathub.flatpakrepo`).

### ٩. الصورة الصغيرة

اتجرب فعلًا:

- كل اسم باكيدج في القوايم التلاتة اتفحص ضد فهرس أوبنتو 26.04 الكامل (٧٥٣١٧ اسم من main وrestricted وuniverse وmultiverse، بتاريخ ١٣ ديسمبر ٢٠٢٦).
- الإصدارات اللي في الـ catalog للتطبيقات اللي بتيجي من أوبنتو مأخوذة من نفس الفهرس، مش من الذاكرة: `gnome-calculator 1:50.0-1ubuntu1`، `file-roller 44.6-3`، `steam-installer 1:1.0.0.85~ds-2build1`، وهكذا.
- `waydroid` مش موجود في الفهرس خالص، وده أساس قرار الحجب.
- `thunderbird` في أوبنتو هو `2:1snap1-0ubuntu5`، يعني deb انتقالي للـ snap زي Firefox، فالمتجر بيعرضه من Flathub بس.
- ١٩٣ اختبار بيمشوا، منهم ٥١ للمتجر.

ما اتجربش:

- عدد الحزم المثبّتة بعد التقليم. اللي عندي هو ٦٧ اسم في القوايم (كان ٧٩)، والفرق الحقيقي في الحجم محتاج بناء.
- إن المتجر بيركّب من Flathub أو من apt فعليًا. الاتنين محتاجين نظام شغال.

### ١٠. مسار التركيب: apt حقيقي، flatpak بديل شكلي

**اللي اشتغل فعلًا (apt):** بنيت ٣ باكيدجات حقيقية بـ `dpkg-deb` (`zient-test-lib`، `zient-test-app` بيعتمد عليها، و`zient-test-broken` بيعتمد على باكيدج مش موجود)، عملت منهم repo محلي بـ `dpkg-scanpackages`، و`apt-get update` قراه. بعدين `zient-store install zient-test-app` نفّذ `pkexec apt-get install --yes zient-test-app`، وapt حلّ الاعتمادية لوحده وثبّت الاتنين في root مؤقت. النتيجة: `/usr/share/zient-test-app/version` موجود، و`dpkg status` بيقول `Status: install ok installed` للاتنين. الـ pkexec اتستبدل بـ stub بيعمل `exec "$@"`، والباقي كله حقيقي: apt 2.4، dpkg 1.21، والمستودع.

**فشل الاعتمادية:** `zient-store install zient-test-broken` رجع 100، وطبع رسالة apt نفسها (`Depends: does-not-exist-anywhere but it is not installable`) وبعدها سطر واحد بلغة واضحة: `apt-get returned 100` + `apt could not satisfy the dependencies, so nothing was installed`. مفيش ملف اتركب.

**اللي اشتغل بـ stub (flatpak):** مفيش flatpak في البيئة دي ومينفعش يتركب من غير root، فكتبت بديل بيرد على نفس الـ argv (remote-add، install، list، remotes، uninstall) وبيطبع نفس شكل المخرجات. اللي اتأكد: الترتيب (`remote-add` للـ remote، بعدين `remote-add` للـ runtime، بعدين `install` بالـ app id)، إن المعالجات الافتراضية بتتظبط بعد نجاح التركيب بس، وإن فشل التركيب بيطبع رسالة flatpak نفسها + `flatpak stopped; the message above says why` وما بيلمسش أي handler. **ده مش دليل إن flatpak الحقيقي هيعمل كده.**

**الـ AppImage:** نزّل بديل لـ curl بيغطي الحالات: تنزيل سليم (اتحفظ واتعمل executable)، sha256 مش مطابق (الملف بيتحذف، exit 3)، فشل شبكة (exit 6 + `the download could not reach the server`)، ومساحة مش كافية (فحص `shutil.disk_usage` قبل التنزيل، exit 4، ومفيش تنزيل أصلًا).

ما اتجربش: flatpak حقيقي، وتركيب على نظام شغال، و`pkexec` الحقيقي (polkit).

### ١١. المعاينة (Preview) والاختصارات

اتجرب فعلًا، على ملفات حقيقية:

- الصور: بنيت صور PNG وقرأت البكسل بعد كل عملية. التدوير ٩٠ بيقلب الأبعاد، ١٨٠ بيسيبها، ٤٥ بيوسّع الكانفس. القص بيرجع المقاس المطلوب، والقص اللي بره الصورة بيترفض وبيقول الأبعاد. التغيير بالحفاظ على النسبة، والقلب بيحرّك البكسل فعلًا.
- التعليقات: التظليل بيلوّن المنطقة وبيسيب الباقي أبيض، الإطار بيرسم الحافة وبيسيب النص أبيض، السهم بيوصل لآخره، النص بيتكتب في مكانه، والتوقيع بيتحط في الخمس مواضع المطلوبة (اتفحص البكسل في كل موضع).
- الحفظ: PNG بيرجع شفاف، JPEG بيرجّع الأبيض للأجزاء الشفافة، وكل صيغة من PNG/JPEG/WEBP/TIFF/BMP بتتكتب فعلًا. HEIC بيترفض برسالة بتقول احفظ PNG أو JPEG.
- PDF: بنيت ملف ٣ صفحات بـ pypdf. العدّ صح، نطاقات الصفحات (1-3، 2، 1,3) بتتقرا صح، والصفحة اللي مش موجودة بتترفض. الاستخراج بيسيب صفحة واحدة، الدمج بيدي ٦ صفحات، والتدوير بيحط `/Rotate 90` على الصفحة الأولى بس وبيسيب التانية. ورسم صفحة لصورة بـ `pdftoppm` اشتغل.
- الاختصارات: البروفايلين ليهم نفس الأفعال، مفيش اختصار متكرر جوه بروفايل، بروفايل ويندوز فيه كل الاختصارات المطلوبة، والماك بيستخدم Command في التطبيقات. ملف dconf اللي بيتشحن في الصورة اتطابق مع `dconf_text("windows")` حرفيًا. القوائم الخمسة موجودة بترتيب File/Edit/View/Tools/Help، وكل بند له اختصار، والـ XML اللي بيتولد منها well-formed.
- ٢٥٩ اختبار بيمشوا.

ما اتجربش:

- النافذة نفسها (GTK4 + libadwaita). مفيش شاشة هنا، والاختبار الوحيد الممكن هو إن `zient-preview` بيقول للمستخدم يستخدم الـ CLI بدل ما يقع لما GTK مش موجود، وده بيحصل فعلًا (exit 2 برسالة).
- تطبيق الاختصارات على سطح مكتب حقيقي بـ dconf. الملف بيتولد صح، بس `dconf update` محتاج نظام شغال.
- إن `Super+E` و`Ctrl+Shift+Esc` بيفتحوا الحاجات فعلًا على GNOME. الملف بيعرّفهم، والتجربة محتاجة سطح مكتب.

### ١٢. البحث (Launcher)

اتجرب فعلًا:

- البحث العربي: ملفات `.desktop` حقيقية فيها `Name[ar]`، وبحث بـ `الآلة الحاسبة` و`الالة الحاسبة` و`الآله الحاسبه` و`الآلةُ الحاسبة` و`الة حاسبة` و`الحاسبة`، وكلهم رجّعوا نفس التطبيق. والبحث الإنجليزي والكلمة المفتاحية العربية اشتغلوا.
- التفكيك: `أحمد`=`احمد`، `إبراهيم`=`ابراهيم`، `مصطفى`=`مصطفي`، `كلية`=`كليه`، التشكيل والتطويل بيتشالوا، `١٢٣`=`123`.
- الاتجاه: `الآلة الحاسبة` → rtl، `Calculator` → ltr، `123` → ltr، `Notes ملاحظات` → ltr (أول حرف قوي).
- الحساب: `2+2*3`=8، `(3+4)/2`=3.5، `2^10`=1024، `sqrt(16)`=4، `١٢+٣`=15، و`7/0` و`2+` و`open('/etc/passwd')` كلهم بيرجعوا None (مش بيحاولوا ينفذوا).
- الوحدات: `12 km to miles`=7.456454، `72 f to c`=22.2222، `0 c to f`=32، `1.5 gb to mb`=1500، `5 km إلى mi`، و`5 km to kg` بيترفض.
- العملات: بأسعار fixture، `100 usd to egp` حسبت صح، `$100 to EGP` اتقرأت، وملف مش موجود بيقول يشتغل `rates update`. الأسعار الأقدم من أسبوع بتتعلم كـ stale.
- ٢٩٥ اختبار بيمشوا.

ما اتجربش:

- النافذة (GTK4). مفيش شاشة هنا؛ اللي اتأكد إن `zient-launcher` بيقول للمستخدم يستخدم `query` بدل ما يقع لما GTK مش موجود (exit 2).
- جلب أسعار الصرف من الإنترنت. الكود بيستخدم `api.frankfurter.app`، والـ dry-run بيطبع الطلب، بس الجلب الحقيقي ما اتنفذش هنا.
- عرض RTL على شاشة حقيقية. اللي اتأكد إن الاتجاه بيتحدد صح لكل نص، وإن النافذة بتضبط اتجاه الـ label عليه.

### ١٣. الملاحظات والتذكيرات

اتجرب فعلًا على قواعد SQLite حقيقية:

- الـ CRUD: إضافة، قراءة، تعديل بيرفع الـ rev، حذف بيخفي الملاحظة وتذكيراتها، والقايمة مرتبة بالأحدث.
- العربي: العنوان والنص بيتخزنوا ويرجعوا بالحرف، بالتشكيل (`خُبز` فضلت `خُبز`). الاتجاه rtl للملاحظة العربية وltr للاتينية. البحث بـ `التسوق` و`التسوّق` و`قائمه التسوق` كلهم لقوا نفس الملاحظة، والبحث جوّه النص اشتغل.
- الربط: الملاحظة بقت تذكير بنفس العنوان و`note_uuid`، والتذكير من غير عنوان بياخد أول سطر من الملاحظة، و`note-of` رجّع الملاحظة.
- الأوقات: `2026-12-14 09:00`، `2026-12-14`، `+2h`، `+30m` كلهم اتحولوا صح، و`next tuesday-ish` اترفض برسالة فيها النص.
- المزامنة: bundle من جهاز لجهاز نقل الملاحظة والتذكير مع بعض؛ نفس الـ bundle مرتين تاني مرة `added 0`؛ تعديل على الجهازين — الأحدث كسب والاتنين اتفقوا بعد التبادل (اتجرب في الاتجاهين)؛ الحذف ما رجعش بعد مزامنة الجهاز التاني؛ تعديل أقدم من الحذف فضل محذوف؛ ومزامنة فولدر بين جهازين وصلت لنفس المحتوى.
- ٣٢٧ اختبار بيمشوا.

ما اتجربش:

- النافذة (GTK4). مفيش شاشة؛ اللي اتأكد إن `zient-notes view` بيقول للمستخدم يستخدم `list` بدل ما يقع (exit 2).
- مزامنة بين جهازين حقيقيين على الشبكة. اللي اتجرب نسختين على نفس الجهاز بيتبادلوا ملفات، وده نفس الكود.

### ١٤. واجهة النسخ الاحتياطي

اتجرب فعلًا، بمجلد snapshots حقيقي وgrubenv حقيقي:

- الكلام: `today at 9:15 in the morning`، `yesterday at 21:00 in the evening`، وتاريخ كامل للأقدم من أسبوع. السبب بيتترجم (`before-upgrade` → before an update).
- الحالة المطلوبة: snapshot الساعة 9:15 وملف اتعدّل 10:30 → `1 files in your folders changed`، والملف بالاسم، وجملة إن الحالة الحالية محفوظة كنسخة أمان.
- الصدق: الجملة اللي بتقول إن العدّ من أوقات الملفات مش مقارنة كاملة موجودة في المخرجات.
- الرجوع من غير `--yes`: خرج بـ exit 3، طبع الخطوات، وما كتبش grubenv وما سجّلش حالة.
- الرجوع بـ `--yes`: نادى `zient-snapshot --auto --reason before-restore`، كتب grubenv بـ ١٠٢٤ بايت فيها `zient_default=<snapshot>`، سجّل آخر رجوع، وطبع `systemctl reboot` بدون ما ينفذه.
- `undo --yes` كتب اسم نسخة الأمان في grubenv. و`undo` من غير رجوع سابق قال `no restore to undo`.
- اسم مش checkpoint اترفض، و`doctor` بيقول btrfs مش موجود هنا.
- ٣٥٢ اختبار بيمشوا.

ما اتجربش:

- الرجوع على btrfs حقيقي، والإقلاع من snapshot. الاتنين محتاجين تركيب حقيقي.
- النافذة (GTK4). مفيش شاشة؛ اللي اتأكد إن `zient-backup view` بيقول للمستخدم يستخدم `list` (exit 2).
- عدّ الملفات مش دقيق بطبيعته: بيستخدم أوقات التعديل، ومكتوب في الواجهة نفسها.

### ١٥. تصوير الشاشة وOCR العربي

اتجرب فعلًا. النص العربي اترسم بـ Pango/Cairo بخط Noto Sans Arabic (حروف متصلة زي الشاشة)، واتقرا بـ tesseract 4.1 ونموذج ara من tessdata_fast:

| الحالة | CER |
|---|---|
| سطر قصير، أحجام ١٢/١٤/١٦/٢٠ | 0.00 (والأربعة كلهم تحت 0.1) |
| جملة ٦٥ حرف | 0.00 |
| خلفية 0.94 ونص 0.25 (شكل شاشة) | 0.00 |
| ٤ أسطر، ترتيب القراءة | مطابق تمامًا سطر بسطر |
| `قائمة التسوق: حليب، خبز، زيت` | 0.07 (الفاصلة العربية بترجع لاتينية) |
| `البطارية 80%` | 0.25 (`9680`) |
| `Wi-Fi متصل` | 0.40 (`Wi-Fi Juco`) |
| `الملف saved بنجاح` | 0.35–0.71 |
| `التاريخ 13/12/2026` | 0.00 |
| المتوسط على ٨ حالات (fast) | 0.212 |
| المتوسط نفسه (tessdata_best) | 0.159 |

اللي اتعمل في الكود: `zient-shot` بياخد الأمر الصح لكل أداة (gnome-screenshot للاختيار، grim للمنطقة)، بيعلّق بنفس محرك المعاينة، بيقرا بـ `ara+eng`، بيشيل علامات الاتجاه الخفية قبل النسخ، وبيحذّر لما السطر فيه عربي ولاتيني مع بعض. الاختبارات فيها حالة بتفشل لو الحالة المخلوطة بقت كويسة (يعني التحذير بقى مش لازم).

ما اتجربش:

- تصوير شاشة حقيقي. مفيش `gnome-screenshot` ولا `grim` ولا `wl-copy` هنا؛ الأوامر بتتبني وبتتطبع في dry-run، والحافظة اتجربت بـ stub بيقرا الـ stdin.
- OCR على سكرين شوت حقيقي بخطوط واجهة وأحجام مختلفة. اللي اتقاس نص مرسوم، وده أقرب حاجة ممكنة هنا.
- أن print في GNOME بيفتح أداتنا. الـ dconf بيتولد ويقول كده، والتجربة محتاجة سطح مكتب.

### ١٦. ربط الهاتف

اتجرب فعلًا:

- قراءة مخرجات `kdeconnect-cli --list-devices`: الصيغة مأخوذة من سورس KDE (`- <name>: <id> (paired and reachable) via <addr>`)، والحالات التلاتة (متصل، مقترن بعيد، في المدى بس) بتتقري صح، والسطور اللي مش أجهزة بتتطنش.
- اختيار الجهاز: واحد متصل → يتختار، مفيش → رسالة بتقول افتح KDE Connect، اتنين → بيرفض يخمّن ويسمّيهم.
- الأوامر: `--pair`, `--share`, `--ping`, `--ring` بالشكل اللي kdeconnect-cli بيقبله، وأسماء البلاجنز (`share`, `notifications`, `mousepad`, `remotekeyboard`) مأخوذة من قايمة البلاجنز في سورس KDE.
- الإشعارات: عربي → rtl، إنجليزي → ltr، علامة الاتجاه موجودة في العربي بس، والتقسيم على أسطر شغال.
- ٤٠١ اختبار بيمشوا.

ما اتجربش:

- KDE Connect نفسه: مش مثبّت هنا، ومفيش daemon ولا DBus ولا هاتف. اللي اتجرب إن الأوامر بتتبني صح وبتتنفذ على stub بيرد زي الحقيقي.
- عرض الإشعارات الحقيقي عبر DBus (الكود موجود، ومحتاج جلسة شغالة).
- إن الهاتف بيظهر على نفس الشبكة.

### ١٧. Preflight: أقرب حاجة للبناء من غير بناء

شغّلت `tools/preflight.py` على الريبو والجهاز. النتيجة:

| الفحص | النتيجة |
|---|---|
| ملفات الـ config موجودة | ok |
| كل أوامر Zient موجودة وقابلة للتنفيذ (١٧ أمر) | ok |
| `.desktop` بـ `desktop-file-validate` | ok |
| units بـ `systemd-analyze verify` | ok |
| `glib-compile-schemas --strict` للـ override | ok |
| كل ملف Python بيترجم | ok |
| grub.cfg بيفتح grubenv وsnapshots.cfg | ok |
| أسماء الحزم (٧٧) في فهرس أوبنتو 26.04 | ok، ٧٥٣١٧ اسم اتقرا |
| الوصول لأرشيف أوبنتو وrepo Mozilla | ok |
| mkosi ٢٦+ | **فشل**: مش مثبّت هنا |
| keyrings بتاعة دبيان | **فشل**: مش موجودة هنا |
| مساحة ٤٠ جيجا | ok، ٥٢٧ جيجا |
| `mkosi summary` على mkosi v27.1 | ok، مفيش stderr |

الفحص لقى حاجتين حقيقيتين وأنا بظبطه: `systemd-analyze` بيفشل على units بتشاور على برامج جوّه الصورة (ودي مش مشكلة، فاتظبط الفحص)، ومسار Release بتاع Mozilla في الفحص كان غلط (`dists/firefox` بدل `dists/mozilla`) والاتنين اتراجعوا. كمان الـ YAML بتاع الـ CI كان بيقع بسبب `:` في اسم خطوة، واتصلح.

**اللي لسه بيمنع البناء هنا:** مفيش mkosi، ومفيش keyring بتاع دبيان، ومفيش root. التلاتة بيتحلوا بأمرين على host أوبنتو، وهما مكتوبين في المخرجات نفسها.

### ١٨. سلاسل التوقيع: Mozilla وZient، والـ pinning

`tools/verify-repos.py` مش بيقرا الإعداد، بيبني الحالة ويجرّبها. النتيجة على الشبكة الحقيقية وفي أرشيفات محلية:

| الفحص | النتيجة |
|---|---|
| مفتاح Mozilla: مفتاح واحد، وبصمته هي المكتوبة | ok، `35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3` |
| المفتاح بيوقّع ومش منتهي | ok، capabilities `scSC` |
| توقيع `InRelease` بـ `gpgv` على المفتاح بتاعنا | ok، Good signature |
| اللي وقّع هو نفس المفتاح | ok |
| هاش `main/binary-amd64/Packages` جوه الملف الموقّع | ok، `1011908b…` |
| نسخة Firefox عند Mozilla | `160.0.1~build1` |
| نسخة Firefox عند أوبنتو | `1:1snap1-0ubuntu8` (resolute)، `1:1snap1-0ubuntu9.1` (resolute-updates) |
| المقارنة بـ `dpkg --compare-versions` | أوبنتو أكبر، فالـ pin هو اللي بيمنع السناب |
| مفتاح Zient من السكريبت بتاعنا | ok، 4096-bit RSA، signing only |
| سكريبت المفتاح بيرفض يعمل مفتاح تاني | ok |
| `InRelease` بيتحقق بالمفتاح المصدَّر | ok |
| توقيع من مفتاح تاني | مرفوض، gpgv exit 2 |
| `apt update` على repo وقّعناه | ok، candidate `2.0+zient1` |
| `Packages` معدّل بعد التوقيع | apt رفض، exit 100 |
| `InRelease` موقّع بمفتاح تاني | apt رفض، `NO_PUBKEY` |
| keyring بصيغة `.asc` في `signed-by` | apt قبله |
| pinning: Firefox من Mozilla | `160.0.1~build1` |
| pinning: باكدجات Zient من repo بتاعنا | `2.0+zient1`، `2.10+zient1` |
| pinning: `wine` من أوبنتو | مرفوض، `-1` يعني أبدًا |
| pinning: نفس النسخة في الأرشيفين | **مفيش candidate خالص** |
| pinning: من غير ملفات الـ preferences | أوبنتو بتفوز، يعني الـ pins هي اللي شغالة |

**الغلطة اللي الفحص طلّعها:** apt بياخد أقل pin بين كل مصادر النسخة الواحدة. فلو نفس النسخة موجودة عندنا وعند أوبنتو، `zient.pref` بتحط `-1` على نسخة أوبنتو، والنسخة كلها تبقى مش قابلة للتثبيت من أي حتة. القاعدة الأولى في الملف نفسه كانت بتقول "same version, same bits as Canonical's"، ودي بالظبط الحالة اللي بتكسر. الحل: أي باكدج بنعيد نشره بياخد `+zientN`، وده بقى مكتوب في `zient.pref` وفي القرار ٤ في `decisions.md`، والفحص بيمسك الحالة لو رجعت.

**حاجة تانية اتصلحت هنا:** الـ CI كان بيشغّل الـ preflight الكامل قبل ما يثبّت mkosi، يعني كان هيفشل في كل مرة قبل ما يبني. بقى فيه `--repository-only` بيشتغل في أي مكان، والفحص الكامل بقى بعد تثبيت mkosi وقبل البناء.

**اللي ما اتجربش:** `apt install` حقيقي (تنزيل وتفكيك باكدج في root). اللي اتجرب هو `apt update` والـ policy resolution، لأن dpkg محتاج root. الـ `dpkg-deb --build` اشتغل، فالباكدج نفسه سليم.

### ١٩. الـ post-install script: اشتغل فعلًا، على root مزيف

`mkosi.postinst.chroot` هو المكان الوحيد اللي فيه وعود الصورة بتتربط ببعضها: الثيم لازم يوصل للـ ESP، والأوامر السبعتاشر لازم تظهر على PATH وتشاور على حاجة موجودة، ووحدات أول إقلاع لازم تتفعّل. مفيش حاجة من دي بتتأكد بقراية السكريبت، والصورة نفسها ما اتبنتش.

فاتعمل حاجة تالتة: السكريبت بقى بيقرا `ZIENT_ROOT` (زي `DPKG_ROOT` في سكريبتات دبيان)، و`tests/test_postinst.py` بيبني مجلد شبه نظام الملفات بتاع الصورة (كل حاجة في `mkosi.extra`)، ويشاور `ZIENT_ROOT` عليه، ويشغّل السكريبت كله.

| الفحص | النتيجة |
|---|---|
| السكريبت بيخلص من غير أي WARNING | ok |
| `/etc/os-release` سيملينك على `../usr/lib/os-release` | ok |
| `grub.cfg` وصل لـ `/efi/grub/` بنفس البايتات | ok |
| الثيم وصل للـ ESP مع `background.png` | ok، الحجم أكبر من صفر |
| كل أمر على PATH بيشاور على برنامج موجود | ok، ١٧ أمر |
| كل تطبيق في الصورة ليه طريقة تتشغّل | ok، على PATH أو في `.desktop` |
| `zient-firstboot.service` و`-retry.timer` اتفعّلوا | ok، مع `--root=` |
| `set-default graphical.target` | ok |
| `dconf update` اتنفّذ | ok |
| `update-desktop-database` بنى `mimeinfo.cache` | ok، بـ Preview.desktop جواه |
| كل ملف في قايمة السكريبت موجود في الشجرة | ok |
| تشغيل تاني مبيغيّرش حاجة | ok |

`systemctl` و`dconf` و`fc-cache` و`glib-compile-schemas` بدائل بتسجّل اللي اتطلب منها، لأنهم مش بيقدروا يشتغلوا على شجرة مش النظام الشغّال. الباقي كله اشتغل بجد: النسخ، والروابط، و`update-desktop-database`.

**اللي الفحص طلّعه:** `zient-files-gui` موجود ومش مربوط بأي حاجة على PATH، وده صح لأنه بيتنادى من `Exec=` في `io.zient.Files.desktop`، فالفحص بقى بيقبل أي من الاتنين. وكمان لقى إن `__pycache__` بتتكتب جوّه `mkosi.extra` من تشغيل الاختبارات، وmkosi بينسخ `mkosi.extra` بايت بايت، يعني كانت هتتشحن للمستخدم في كل صورة. اتصلح بـ `PYTHONPYCACHEPREFIX` في `tests/run.sh`، وبقى فيه فحص في الـ preflight بيمنع أي زبالة build من إنها تدخل `mkosi.extra`.

**اللي ما اتجربش:** إن systemd وdconf وfontconfig بيعملوا الصح جوّه صورة حقيقية. اللي اتجرب هو اللي اتطلب منهم، وده الجزء اللي الريبو ده بيقرره.

### حاجات تانية ما اتجربتش

- plymouth: مفيش plymouth runtime في البيئة. الـ `.script` مكتوب بالـ spec بس مش متأكد ١٠٠٪ من الـ syntax.
- GRUB theme: مفيش grub. الـ `theme.txt` متأكد من شكله بس مش من إنه بيترندر.
- Calamares: الـ `branding.desc` اتقرا بـ PyYAML، بس Calamares نفسه مش موجود.
- boot على جهاز حقيقي: مفيش.

---

## الحالة دلوقتي: الصورة عمرها ما اقلعت

كل اللي فوق اتعمل على جهاز مالوش root ولا KVM، فالصورة ما اتبنتش ولا اقلعت ولا
مرة. الشغل البصري كله (الثيم، الزجاج، الحالات، الخلفيات، العربي) اتعمل على rig
لـ GTK 4.6.9، وده بيثبت إن الـ CSS بيتحلل وبيتحوّل لصورة، ومش بيثبت إن الشل
بيحمّل الامتداد أو إن النافذة شكلها كده على نظام شغال.

البناء اتحوّل لـ GitHub Actions (`.github/workflows/build-image.yml`،
والتفاصيل في `docs/building.md` القسم ٥). كل تشغيل بيكتب نفسه على فرع
`ci-results`:

```sh
git fetch origin ci-results
git show origin/ci-results:STATUS.md
git show origin/ci-results:latest/report.md
```

**اللي هيبقى متأكد أول تشغيل بينجح:** إن الصورة بتتبني على runner عادي، وإن
القرص كفى (والرقم الحقيقي مكتوب في التقرير)، وإن الشل حمّل امتداد الضبابية، وإن
الأربع صور طلعت من نظام شغال مش من rig.

**اللي هيفضل مش متأكد بعد كده:** الإقلاع على هاردوير حقيقي، والسكون والصحيان،
والقفل والفتح، والتركيب من الـ installer على جهاز، وأي رقم أداء. الصور بتثبت
الشكل، مش الاستقرار.

## إزاي تعيد اللي اتعمل

```sh
./tests/run.sh                 # الاختبارات + validate + shell syntax
mkosi summary                  # إعداد mkosi
zient-hwd --explain            # البصمة والخطة على جهازك
zient-wine doctor              # حالة الـ Wine stack
```

لفحص أسماء الحزم تاني بعد أي تعديل:

```sh
for c in main restricted universe multiverse; do
  curl -sO "http://archive.ubuntu.com/ubuntu/dists/resolute/$c/binary-amd64/Packages.gz"
  zcat "Packages.gz" | grep '^Package: ' | sed 's/^Package: //'
done | sort -u > /tmp/allpkgs.txt
grep -vxFf /tmp/allpkgs.txt <(grep -rh '^    ' mkosi.conf.d/*.conf | tr -d ' ')
```
