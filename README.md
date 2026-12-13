# Zient OS

توزيعة لينكس مبنية على Ubuntu 26.04 LTS (Resolute Raccoon)، بواجهة GNOME 50، والوعد بتاعها إن المستخدم ميعملش حاجة: مفيش terminal، مفيش تركيب درايفر، ومفيش إعداد Wine. برامج ويندوز بتتثبت بزرار واحد.

الريبو ده هو الطبقة اللي فوق أوبنتو: إعداد الصورة، البراندنج، اكتشاف الهاردوير، ومحرك الـ Wine recipes. الكيرنل والـ shim والتحديثات الأمنية بتاعة Canonical زي ما اتقرر.

---

## 1. حالة الريبو

اللي شغال النهاردة:

- `mkosi.conf` وطبقات الحزم والـ repart: mkosi 27.1 بيقراها كلها من غير أي warning، و`mkosi summary` بيطلع الإعدادات الصح.
- كل أسماء الحزم في الطبقات التلاتة اتفحصت على فهرس أوبنتو 26.04 الحقيقي (main/restricted/universe/multiverse) النهاردة ١٣ ديسمبر ٢٠٢٦. مفيش اسم مخترع.
- البراندنج: خمس واجهات، كل واحدة مربوطة بملف حقيقي على الديسك، والصورة اللي بتترسم اتشافت بعيني.
- `zient-hwd`: بيقرا DMI وPCI وUSB والـ CPU، بيطلع device fingerprint ثابت، وبيحوّله لخطة من `devices.json`. اتشغّل على الجهاز اللي كتبت عليه الكود وطلع نتيجة صح.
- `zient-firstboot`: بيوصل الاكتشاف بالفعل (modules، kernel cmdline، باكيدجات الدرايفر) وبيعمل report. اتشغّل `--dry-run` كامل.
- `zient-wine`: schema + runner + تلات recipes. الـ install اتجرب end-to-end على wine مزيّف وwinetricks مزيّف، فالتوصيلات كلها متأكدة.
- **الترجمة**: كل نص المستخدم بيشوفه بيعدّي على gettext، والكاتالوج العربي كامل (١٠٥ رسالة في تلات domains). جرّبته بـ `LANGUAGE=ar` وطلع عربي، وبـ `LANGUAGE=en` ورجع إنجليزي.
- **معالج الملفات**: ضغطة مزدوجة على `.deb` أو `.exe` أو `.AppImage` أو `.flatpakref` أو `.apk` بتفتح نافذة، مش terminal. الـ APK بيتفحص بالـ ABI قبل أي حاجة، والـ .exe بيروح لمحرك الـ recipes.
- **معالج أول تشغيل**: اللغة، الشبكة، وشاشة بتقول نتيجة فحص الهاردوير بكلام عادي.
- **CI**: `.github/workflows/image.yml` بيبني الصورة على runner وبيقلعها في QEMU، وبيبعت الصورة والـ serial log كـ artifacts.
- ١١١ اختبار في `tests/` كلهم بيعدّوا.

اللي لسه مش شغال، ومش هقول عليه شغال:

- **مفيش build كامل اتعمل.** تفاصيل ليه في `docs/verification.md`. يعني الصورة نفسها ما اتولدتش ولا اتقلعت (booted).
- **مفيش live ISO ومفيش installer.** ملفات Calamares branding موجودة، لكن `settings.conf` وقايمة الـ modules لسه. `mkosi --profile=live` بيبني filesystem بيقلع، بس مش بيفتح المثبّت لوحده.
- **الـ plymouth theme وGRUB theme ما اتجربوش على شاشة حقيقية.** الملفات مكتوبة صح بالـ spec، بس من غير runtime حقيقي مش أقدر أقول إنهم بيظهروا صح.
- **Wine 11 مش موجود في أوبنتو.** أوبنتو 26.04 فيها Wine 10.0. الـ recipes اللي محتاجة 11 هتفشل في الـ version check بدل ما تركّب حاجة مش هتشتغل. لازم يبقى عندنا repo.
- **Neutron مش موصّل.** مفيش command ليه في `runtimes.json`، والـ runner بيرفض يثبّت recipe على runtime من غير command.
- **مفيش browser افتراضي.** ده قرار مفتوح، مش سهو. التفاصيل تحت.

---

## 2. الشجرة

```
zient/
├── mkosi.conf                     # إعداد الصورة الرئيسي
├── mkosi.version                  # ImageVersion من التاريخ
├── mkosi.conf.d/
│   ├── 10-packages-base.conf      # الطبقة ١: النظام الأساسي
│   ├── 20-packages-desktop.conf   # الطبقة ٢: GNOME
│   └── 30-packages-zero-config.conf  # الطبقة ٣: طبقة الـ zero-config
├── mkosi.repart/                  # ESP + BIOS boot + root
├── mkosi.profiles/live/           # mkosi --profile=live: casper + calamares
├── mkosi.postinst.chroot          # جوّه الصورة وقت البناء
├── mkosi.extra/                   # كل اللي بيتحط فوق الحزم
│   ├── usr/lib/os-release
│   ├── etc/{lsb-release,zient/release,plymouth,default/grub.d}
│   ├── usr/share/plymouth/themes/zient/
│   ├── usr/share/grub/themes/zient/
│   ├── usr/share/calamares/branding/zient/
│   ├── usr/share/{pixmaps,backgrounds,icons,glib-2.0}
│   ├── usr/lib/zient/hwd/zient-hwd          # اكتشاف الهاردوير
│   ├── usr/lib/zient/firstboot/zient-firstboot
│   ├── usr/lib/zient/wine/zient-wine        # محرك الـ recipes
│   ├── usr/share/zient/hardware/devices.json
│   ├── usr/share/zient/wine/{schema,recipes,runtimes.json}
│   └── usr/lib/systemd/system/zient-firstboot*.{service,timer}
├── mkosi.extra/usr/lib/zient/files/     # معالج الملفات (core + CLI + GUI)
├── mkosi.extra/usr/lib/zient/firstrun/  # معالج أول تشغيل
├── mkosi.extra/usr/share/applications/  # .desktop + mimeapps.list
├── mkosi.sandbox/etc/apt/         # repo Mozilla وقت البناء (قبل تركيب الحزم)
├── repo/                          # الريبو بتاعنا: aptly + مفتاح + sync + systemd
├── mkosi.extra/etc/apt/           # pinning: zient.pref + 80-zient-snapshot
├── mkosi.extra/usr/lib/zient/update/  # التحديث والـ snapshots والـ rollback
├── mkosi.extra/usr/lib/zient/store/   # متجر التطبيقات: catalog + CLI
├── mkosi.extra/usr/lib/zient/preview/ # المعاينة: المحرك + النافذة
├── mkosi.extra/usr/lib/zient/keys/    # بروفايلات الاختصارات + zient-keys
├── mkosi.extra/usr/lib/zient/launcher/ # البحث: المحرك + النافذة
├── mkosi.extra/usr/lib/zient/notes/   # الملاحظات والتذكيرات + المزامنة
├── mkosi.extra/usr/lib/zient/backup/  # واجهة النسخ الاحتياطي بكلام مفهوم
├── mkosi.extra/usr/lib/zient/shot/    # تصوير الشاشة + OCR عربي
├── mkosi.extra/usr/lib/zient/phone/   # ربط الهاتف فوق KDE Connect
├── mkosi.extra/usr/lib/zient/text/    # تفكيك العربي والاتجاه، مشترك
├── mkosi.extra/usr/share/zient/store/ # catalog.json + الـ schema
├── locale/ar/LC_MESSAGES/*.po     # الكاتالوج العربي (المصدر)
├── tools/po2mo.py                 # يترجم .po لـ .mo من غير gettext
├── tools/preflight.py             # إيه اللي هيمنع البناء، قبل البناء
├── tools/verify-repos.py          # سلاسل توقيع apt والـ pinning، بتتجرّب مش بتتقرا
├── .github/workflows/image.yml    # بناء + إقلاع على runner
├── branding/                      # مصادر التصميم + اللي لازم يتبدل
├── docs/{decisions,verification,roadmap}.md
├── tests/                         # ٤٠١ اختبار + fixtures
├── Makefile
└── README.md
```

---

## 3. إزاي تبني

محتاج mkosi 27 على الأقل (اتأكدت على 27.1). على أوبنتو 26.04 نفسه:

```sh
sudo apt install mkosi
make summary     # يعرض الإعدادات اللي mkosi فهمها، من غير بناء
make image       # يبني mkosi.output/zient.raw.zst
make live        # يبني الـ live filesystem بدل الصورة
make check       # الاختبارات كلها
```

البناء محتاج root أو unprivileged user namespaces. الحجم المتوقع للصورة النهائية: ٤ لـ ٦ جيجا مضغوطة، والـ root partition ١٥ جيجا minimum.

حاجتين بيوقفوا البناء على host مش أوبنتو، أو على أوبنتو من غير باكيدجات معينة:

- الـ tools tree الافتراضي بتاع mkosi هو Debian، وبيحتاج `debian-archive-keyring` على الـ host. لو مش موجود: `sudo apt install debian-archive-keyring ubuntu-keyring`.
- `-p` في mkosi معناها `--package` مش `--profile`. البروفايل بيتفعّل بـ `--profile=live` (الـ Makefile بيعمل كده).

`mkosi.conf` فيه `MinimumVersion=26` عشان أي حد على mkosi أقدم يفشل برسالة واضحة بدل ما يبني حاجة ناقصة.

---

## 4. طبقات الحزم

التقسيم مش شكلي، كل طبقة ليها سبب:

| الطبقة | الملف | فيها إيه |
|---|---|---|
| ١ | `10-packages-base.conf` | الكيرنل، الـ shim والـ grub، plymouth، الشبكة، أدوات النظام. مفيش أي حاجة المستخدم بيشوفها. |
| ٢ | `20-packages-desktop.conf` | `ubuntu-desktop-minimal` (GNOME 50 كامل) + الخطوط + اللغة العربية + الأدوات اللي Zient بيضيفها. |
| ٣ | `30-packages-zero-config.conf` | Wine، winetricks، Mesa/Vulkan، وأدوات الـ runner. |

**الصورة صغيرة عن قصد.** اللي بيتشحن فيها: GNOME، Firefox، Wine ومحرك الـ recipes، معالج الملفات، المتجر، ومسار التحديث. أي حاجة تانية بتتفتح بقصد، يعني المتجر: الآلة الحاسبة، مدير الأرشيف، Tweaks، مدير الإضافات، محرر النصوص، Steam، Waydroid، LibreOffice، GIMP، وكل تطبيقات ArtCraft. الحساب: ٦٧ اسم باكيدج في القوايم التلاتة (كان ٧٩ قبل التقليم)، وده بيقصّر التنزيل وبيقلل عدد الحزم اللي بتتحدث كل مرة.

حاجتين لازم تعرفهم عن الطبقة التالتة:

- **Steam مش في الصورة.** كان فيها، وطلع منها مع قرار الصورة الصغيرة. الـ Proton runtime في `runtimes.json` بيقول للمستخدم يركّب Steam من المتجر الأول، والـ runner بيرفض يشغّل لعبة قبل كده بدل ما يفشل بغموض.
- **Wine في أوبنتو 10.0، إحنا عايزين 11.** السطر موجود، بس الـ recipes بتاعتنا بتقول `minimum_version: 11.0`، فالـ runner بيرفض يثبّت لحد ما Wine 11 يبقى في repo بتاعنا. ده مقصود: الفشل الواضح أرحم من prefix بيتبني على نسخة غلط.
- **Firefox من repo Mozilla، وsnapd مش موجود خالص.** الحزمة `firefox` في أوبنتو 26.04 هي `1:1snap1-0ubuntu8`، يعني deb انتقالي بيقوم بتركيب الـ snap. ونسخة Mozilla هي `160.0.1~build1`، والـ epoch بتاع أوبنتو بيغلبها في المقارنة. عشان كده فيه pin في `/etc/apt/preferences.d/mozilla.pref`: repo Mozilla بأولوية ١٠٠٠، وfirefox من أوبنتو بـ ‎-1 (يعني مستحيل، مش "أولوية قليلة"). لو repo Mozilla وقع، apt بيفشل بدل ما يركّب الـ snap من ورا المستخدم.

---

## 5. البراندنج: خمس واجهات، كل واحدة بملف

| الواجهة | الملف | اللي لازم يتبدل |
|---|---|---|
| هوية النظام | `usr/lib/os-release` + `etc/lsb-release` + `etc/zient/release` | مفيش. القيم نهائية، بس `VERSION_CODENAME` بياخد كودنيم أوبنتو لحد ما Zient يبقى ليه كودنيم. |
| شاشة الإقلاع | `usr/share/plymouth/themes/zient/` | `logo.png` و`pulse.png` رسومات مؤقتة. الـ `.script` نفسه هو اللي بيتحكم في الحركة. |
| قايمة GRUB | `usr/share/grub/themes/zient/` + `usr/share/zient/boot/grub.cfg` | `background.png` (١٩٢٠×١٠٨٠) واللوجو المائي. الخط لسه Unifont؛ Inter محتاج `grub-mkfont`. |
| المثبّت | `usr/share/calamares/branding/zient/` | `productLogo.png` و`productIcon.png` و`wallpaper.png` + الـ strings في `branding.desc`. |
| About واللوجو | `usr/share/pixmaps/zient-logo.svg` + `icons/hicolor/scalable/apps/` | اللوجو ده placeholder هندسي (مربع بحرف Z). لازم يتصمم mark حقيقي. |

اللوجو الحالي مقصود إنه بسيط: `branding/logo/zient-logo.svg` هو المصدر، وكل الـ PNGs بتتولد منه. لما اللوجو الحقيقي ييجي، تتبدل الـ SVG وتتعاد الـ renders. تفاصيل أكتر في `branding/README.md`.

`mkosi.postinst.chroot` هو اللي بينسخ الـ GRUB theme والـ menu جوّه الـ ESP، لأن الـ grub الموقّع مش بيقرا من الـ root filesystem.

---

## 6. اكتشاف الهاردوير

`zient-hwd` بيقرا:

- **DMI**: الموديل نفسه (`product_name`, `board_name`, `sys_vendor`, `chassis_type`)، مش الشيبسيت.
- **PCI**: كل جهاز بـ vendor:device + الـ class. الـ class هو الفرق بين "فيه شريحة Intel" و"فيه كارت شاشة Intel".
- **USB** و**CPU flags** و**kernel** و**Secure Boot state**.

بيطلع `device_id` ثابت (١٦ حرف hex) من الموديل + IDs الأجهزة، مش من الـ driver ولا من الـ kernel. يعني نفس اللابتوب بيفضل نفس الـ id بعد تحديث الكيرنل.

بعد كده بيطابق `devices.json`:

```json
{"id": "nvidia", "priority": 80, "profile": "nvidia",
 "match": {"pci": [{"vendor": "10de", "class": "03"}]}}
```

القاعدة بتشتغل لما كل مفتاح في `match` يتحقق. جوّه المفتاح الواحد القايمة OR، وبين المفاتيح AND. ده اللي بيخلي "لابتوب فيه NVIDIA" قاعدتين بيتجمعوا، مش قاعدة واحدة بشرط مركّب.

الخطة الناتجة بتفصل بين حاجتين:

- `kernel_cmdline`: بيتطبق فعلًا.
- `suggested_cmdline`: بيتقال بس. مثال: `mem_sleep_default=deep` مقترح مش مطبق، لأن على أجهزة ٢٠٢٤+ ممكن s2idle هو الصح وdeep بيكسر الـ resume.

إضافة جهاز جديد: سطر في `devices.json` واختبار في `tests/test_hwd.py`. مفيش كود بيتغير.

---

## 7. محرك الـ Wine

فكرة الـ recipe مش إنها "إعدادات Wine"، إنها وصف كامل لبرنامج واحد:

```
schema (JSON Schema 2020-12) → recipes/*.json → zient-wine
```

الأوامر:

```sh
zient-wine list
zient-wine show office-2016
zient-wine check office-2016     # إيه اللي هيمنعه يشتغل هنا
zient-wine plan office-2016      # الأوامر بالحرف، من غير تنفيذ
zient-wine install office-2016 --yes
zient-wine run office-2016
zient-wine doctor
```

الـ runner بيرفض يثبّت لو:

- الـ recipe `draft` أو `broken`،
- مفيش `sha256` للمثبّت،
- المثبّت licensed ومش موجود في `--source-dir`،
- الـ runtime ليه `command: null`،
- نسخة Wine أقل من المطلوب،
- الـ checksum مش مطابق (ده مش بيتخطى بـ `--allow-unverified`، لأن معناه الملف مش اللي الـ recipe بتتكلم عنه).

التلات recipes الموجودة:

| الـ recipe | Runtime | الحالة | ملاحظة |
|---|---|---|---|
| `game-elden-ring` | Proton (Steam) | testing | appid 1245620 متأكد من Steam API. الـ anti-cheat بيشتغل عبر Steam runtime. |
| `office-2016` | Wine 11 | draft | Office 2016 هو آخر Office بيركب على Wine. 2019 و2021 Click-to-Run ومش بيركبوا. |
| `adobe-photoshop-2021` | Neutron | draft | Neutron هو اللي بيملك الـ prefix والـ patches. إحنا بنملك التحميل والزرار. |

`runtimes.json` هو المكان اللي بيتغير فيه الـ runtime من غير ما تلمس ١٠٠ recipe. `neutron` فيه `command: null` عن قصد: مش عارف الـ CLI بتاعه، ومش هخمّنه.

---

## 8. أول boot

`zient-firstboot.service` بيشتغل مرة واحدة، قبل أي login:

1. بيشغّل `zient-hwd` ويحفظ البصمة في `/var/lib/zient/hardware.json`.
2. بيحوّل البروفايلات لخطوات.
3. بينفّذ: modules، kernel cmdline quirks، وباكيدجات الدرايفر.
4. بيكتب `/var/lib/zient/report.txt` اللي بيتقرا بالعين.
5. لو الباكيدجات مش راضية تتركب (شبكة مقطوعة مثلًا)، بيسيب marker ويفعّل `zient-firstboot-retry.timer` كل ٣٠ دقيقة. ما بيسيبش لابتوب من غير Wi-Fi وهو ساكت.

`--dry-run` بيطبع كل خطوة من غير ما يلمس حاجة، وده اللي بيتجرب في الـ CI.

---

## 9. Secure Boot

السلسلة كلها من Canonical، زي ما اتقرر:

```
shim (Microsoft-signed) → grub (Canonical-signed) → kernel (Canonical-signed)
```

في mkosi ده معناه:

```ini
Bootloader=grub-signed
ShimBootloader=signed
UnifiedKernelImages=none
```

`UnifiedKernelImages=none` مش تفصيلة صغيرة: لو خليتها `auto`، mkosi هيبني UKI بنفسه، والـ UKI دي مش موقّعة، والـ shim الموقّع هيرفضها. فبنستخدم Type 1 entries: الـ vmlinuz الموقّع من Canonical + initrd، والـ grub بيعملهم تحميل.

اللي بيكسر السلسلة دي: أي موديول out-of-tree (NVIDIA، Broadcom). ده محتاج MOK enrollment، يعني شاشة زرقاء مرة واحدة وباسورد. `devices.json` بيقول ده صريح في ملاحظات البروفايلات دي، و`zient-firstboot` بيسجّل فشل تحميل الموديول بدل ما يسيبه صامت.

---

## 10. اللي اتأكدت منه واللي لأ

اتأكدت:

- mkosi 27.1 بيقرا الإعدادات كلها، `mkosi summary` نضيف من غير warnings.
- كل أسماء الحزم موجودة فعلًا في أوبنتو 26.04 amd64 (٧٥٣١٧ باكيدج اتقرا الفهرس بتاعهم).
- إصدارات: `gnome-shell` 50.1، `linux-generic` 7.0.0-14.14، `calamares` 3.3.14، `wine64` 10.0، `steam-installer` 1.0.0.85.
- الـ recipes التلاتة بيعدّوا على الـ JSON Schema (draft 2020-12).
- الـ runner بيثبّت recipe كاملة على wine وwinetricks مزيّفين: prefix، overrides، installer args، launcher `.desktop`.
- `zient-hwd` اشتغل على جهاز حقيقي وطلع بصمة وخطة.
- الـ branding: الصور rendered واتشافت، والـ YAML والـ INI والـ plymouth script اتفحصوا.
- سكربت مفتاح الريبو اشتغل من الأول لآخر مرة بـ gpg حقيقي: طلع مفتاح، صدّر الـ keyring، ورفض يعمل مفتاح تاني.
- `zient-repo-sync` بيطلع الـ mirror والـ snapshot والـ publish صح في dry-run.
- `zient-rollback` و`zient-snapshot` اشتغلوا على مجلد snapshots مزيّف: list، use، normal، واسم مش موجود.
- `zientupdate.py` بيقرا `apt-get -s dist-upgrade` الحقيقي (fixture) وبيطلع الحجم والوقت وقائمة اللي هيتثبت.
- كل الـ ١٧ تطبيق بتاعة ArtCraft: الـ release asset موجود على GitHub، والـ sha256 اللي في الـ catalog مطابق للـ digest المنشور، والـ flatpakref بيرجع `ai.storyteller.<name>` على branch `stable`.
- نزّلت AppImage حقيقي (AniCraft، ٣٢ ميجا) وsha256 طابق، و`zientfiles.inspect_appimage` قال `appimage` و`amd64` من غير أي blocking.

ما اتأكدتش:

- **البناء الكامل.** السبب والتفاصيل في `docs/verification.md`.
- إن الصورة بتقلع على جهاز حقيقي، أو إن Secure Boot بيقبلها.
- إن شاشة plymouth أو قايمة GRUB بتظهر صح.
- إن Calamares بيقرا الـ branding (محتاج installer كامل).
- إن الـ snapshot بيتعمل فعلًا على btrfs، وإن GRUB بيقلع من snapshot. الاتنين محتاجين تركيب حقيقي.
- إن الـ update بيخلص من أول لآخر مرة على نظام شغال.
- إن أي تطبيق من ArtCraft بيفتح على Zient. مفيش واحد منهم اتشغّل هنا.
- إن `flatpak install` من الـ OCI remote بينجح من جوّه الصورة.

---

## 11. معالج الملفات

ضغطة مزدوجة على ملف، ومفيش terminal في أي خطوة. الـ MIME types مربوطة في `io.zient.Files.desktop` و`mimeapps.list`، والنافذة (`zient-files-gui`) بتستدعي `zientfiles.py` اللي فيه كل القرارات.

| النوع | اللي بيحصل |
|---|---|
| `.deb` | بيقرا `control` من الأرشيف، وبيعرض الاسم والإصدار والمعمارية والمشرف والحجم والاعتماديات، وبيقول إيه الناقص على الجهاز. المعمارية الغلط = رفض. |
| `.exe` | بيدوّر على recipe بالمطابقة على اسم ملف المثبّت. مفيش recipe = رفض، لأن التثبيت العشوائي بيحط ملفات في prefix محدش فحصه. |
| `.AppImage` | بيتأكد إن العلامة `AI\x01/\x02` موجودة وإن المعمارية مناسبة، وبعدين بيشغّله. |
| `.flatpakref` | بيقرا الـ ref ويوريك اسم التطبيق ومصدره، ويثبّته بـ flatpak. |
| `.apk` | بيقرا مجلدات `lib/<abi>/` من الـ zip. لو مفيش ABI تشتغل على الجهاز ده، بيرفض ويقول السبب في جملة واحدة. |

الـ APK فيه نقطة مهمة: تطبيقات أندرويد مش بتشتغل على لينكس لوحدها، محتاجة Waydroid. فالرفض مش بسبب المعمارية بس، كمان لأن Waydroid مش في الصورة. الرسالة بتقول الاتنين.

الأوامر موجودة كمان من غير واجهة: `zient-files inspect FILE` و`zient-files install FILE --yes`.

## 12. معالج أول تشغيل

بيشتغل مرة واحدة لكل مستخدم (بعلامة في `~/.config/zient/firstrun.done`)، وتلات شاشات:

1. **اللغة**: اللغات اللي الصورة فيها كاتالوج فعلًا، إنجليزي الأول.
2. **الشبكة**: حالة الاتصال، وزرار "تحقق مرة أخرى"، ولو مفيش شبكة بيقول إن التحديثات هتنتظر بدل ما يمنعك.
3. **الهاردوير**: نتيجة `zient-hwd` بكلام عادي. "بطاقة NVIDIA تحتاج التعريف الخاص، وهذا يتطلب إعادة تشغيل واحدة مع كلمة مرور" بدل "support: partial".

## 13. اللغة والترجمة

كل نص المستخدم بيشوفه بيعدّي على gettext، والإنجليزي هو لغة المصدر:

| Domain | الملف | فيه إيه |
|---|---|---|
| `zient-hwd` | `usr/lib/zient/hwd/zient-hwd` | مخرجات البصمة والخطة |
| `zient-firstboot` | `usr/lib/zient/firstboot/zient-firstboot` | تقرير أول تشغيل |
| `zient-wine` | `usr/lib/zient/wine/zient-wine` | الأخطاء والرسائل وخطوات الخطة |
| `zient-files` | `usr/lib/zient/files/zientfiles.py` + `zient-files` | معالج الملفات: الأنواع، الخطوات، الأخطاء |
| `zient-firstrun` | `usr/lib/zient/firstrun/zientfirstrun.py` + `zient-firstrun` | معالج أول تشغيل |
| `zient-update` | `usr/lib/zient/update/zient*.py` + `zient-update*` | التحديث والـ snapshots والـ rollback |
| `zient-store` | `usr/lib/zient/store/zientstore.py` + `zient-store` | المتجر: الحالة، الأسباب، الأخطاء |

الكاتالوج العربي كامل: ٥٧٥ رسالة في ١٤ domains، والاختبارات بتفشل لو رسالة واحدة فاضية أو لو `%s` ضاعت في الترجمة.

اللي **مش** مترجم عن قصد: أسماء الحزم، مسارات الملفات، أوامر الشل (`$ ...`)، وأسطر الـ log. رسالة خطأ مترجمة بمسار ملف متترجم هي رسالة مش قابلة للبحث.

إضافة لغة تالتة:

```sh
mkdir -p locale/de/LC_MESSAGES
cp locale/ar/LC_MESSAGES/zient-wine.po locale/de/LC_MESSAGES/zient-wine.po
# ترجم الـ msgstr، وغيّر Language: في الهيدر
make messages        # يبني .mo من غير ما يكون gettext متثبت
```

الـ `.mo` بتتحط في `mkosi.extra/usr/share/locale/<lang>/LC_MESSAGES/` وبتتشحن في الصورة. اللغة اللي مفيش لها كاتالوج بترجع إنجليزي، مش بتطلع فاضية.

Calamares شغّال بـ Qt، فترجمته `.ts` مش `.po`: `usr/share/calamares/branding/zient/lang/ar.ts`.

## 14. البناء في CI

`.github/workflows/image.yml` بيشتغل على `ubuntu-latest`، وبعد ما يخلص بيعمل job تاني بيقلع الصورة في QEMU.

اللي runner بيوفره فعلًا، متقاس مش مفترض:

| | private repo | public repo |
|---|---|---|
| CPU / RAM | 2 / 8 جيجا | 4 / 16 جيجا |
| القرص | ٧٥ جيجا | ١٥٠ جيجا |
| المتاح في الأول | ١٤ لـ ١٦ جيجا | ٩٠ جيجا تقريبًا |

الـ docs بتضمن ١٤ جيجا بس. و`/mnt` مش قرص منفصل على الـ runners القياسية (‏`/` و`/mnt` على نفس الـ `/dev/root`)، فالـ workflow بيقيس `stat -c %d` للاتنين ويختار، مش بيفترض. وبيحرر حوالي ٣٠ جيجا بحذف toolchains مش مستخدمة (Android SDK، .NET، Swift، Haskell، CodeQL) قبل البناء.

الـ build بيطلع صورة غير مضغوطة، والتحقق بيمسك:

- جدول الـ partitions بالكامل.
- محتويات الـ ESP.
- `sbverify --list` على `BOOTX64.EFI` (shim) و`grubx64.EFI` (grub) والكيرنل: لازم يطلعوا موقّعين، والـ workflow بيفشل لو الـ Secure Boot chain ناقصة.
- `grub.cfg` والـ menu entry.
- `/usr/lib/os-release` والثيمات وسكربتات Zient من جوّه الـ root partition.

الـ boot job:

- بيفعّل `/dev/kvm` بقاعدة udev (`99-kvm4all.rules`)، لأن مستخدم الـ runner مش في مجموعة `kvm`. لو مفيش KVM، بيرجع لـ TCG وبيكتب warning، مش بيفشل بصمت.
- بيقلع بـ `console=ttyS0` وبيستنى علامة إقلاع في الـ serial log.
- **الـ serial console هو الدليل، مش الصورة.** الـ screenshot بيتاخد بـ QMP screendump لو ينفع، وبيرفع لو اتاخد. لو ما اتاخدش، الـ workflow بيقول كده بصراحة بدل ما يدّعي إنه صوّر.
- لو الصورة ما وصلتش لعلامة إقلاع، الـ job بيفشل ويطبع آخر ٨٠ سطر من الـ serial.

اللي الـ CI مش بيثبته: إن Secure Boot بيقبل الصورة على firmware حقيقي. الـ job بيقلع بـ OVMF بدون Secure Boot، والتحقق من التوقيعات بيتم ثابتًا بـ `sbverify`. الاثنين مع بعض دليل قوي، مش نفس الحاجة.

## 15. التحديثات: ريبو بتاعنا، snapshots، وشاشة تحديث

التحديث في Zient مش `apt upgrade` وخلاص. فيه تلات حاجات متركبة على بعض.

### الريبو

`repo/` فيه كل حاجة الـ infra:

- `repo/aptly/aptly.conf` — الإعداد. الـ pool على `/srv/zient-repo`، الـ publish على `repo.zient.io`.
- `repo/policy/mirror-filter.txt` — أسماء الحزم اللي بتتنقل من أوبنتو للريبو بتاعنا (Wine 11، وأي حاجة أوبنتو مش هتوصّلها).
- `repo/scripts/zient-repo-key.sh` — بيعمل مفتاح التوقيع. **المفتاح نفسه مش في الريبو ولا بيتعمله commit.** السكربت بيكتبه في `/srv/zient-repo/keys`، وبيصدّر `zient-archive-keyring.gpg`، ولو لقى مفتاح موجود بيرفض يعمل تاني (عشان مايتغيرش الـ fingerprint على الأجهزة اللي مركّبة).
- `repo/scripts/zient-repo-sync.sh` — mirror ← snapshot ← merge ← publish. بيقبل `-gpg-key` و`--dry-run`. الـ publish بيوقّع بـ `Release.gpg`، ومفيش publish من غير توقيع.
- `repo/systemd/zient-repo-sync.{service,timer}` — يوميًا.

على الجهاز: `mkosi.extra/etc/apt/preferences.d/zient.pref` بيثبّت الأولويات.

| المصدر | pin | يعني إيه |
|---|---|---|
| `repo.zient.io` | 1000 | لو الحزمة موجودة عندنا، هي اللي بتتركب |
| أوبنتو | 500 | الافتراضي |
| `firefox*`، `linux-image-*`، `linux-headers-*` من أوبنتو | -1 | apt مايجيبهمش من أوبنتو حتى لو نسخة أعلى |

الـ `-1` على Firefox مش تفصيلة: أوبنتو بتحط `1:1snap1-0ubuntu8` (epoch ١) كـ transitional deb بيوديك للـ snap. من غير الـ pin ده apt هيفضّل الـ deb بتاع أوبنتو على نسخة Mozilla الحقيقية.

الريبو مش متفعّل غير لما المفتاح يكون مركّب و`Release` بيترد عليه. `zient-repo-enable` بيفحص الاتنين وبيرفض يقفل بـ exit 2 ورسالة واضحة لو لسه مفيش مفتاح. القالب `usr/share/zient/apt/zient.list` مش بيتحط في `/etc/apt/sources.list.d` وقت البناء، عشان الصورة تشتغل من غير ريبو لحد ما يتفعّل.

### الـ snapshots

`mkosi.repart/10-root.conf` بقى `Format=btrfs`. و`etc/apt/apt.conf.d/80-zient-snapshot` بيعلّق snapshot على `DPkg::Pre-Invoke`:

```
DPkg::Pre-Invoke { "/usr/lib/zient/update/zient-snapshot --auto || exit 1"; };
```

`|| exit 1` مقصودة. لو الـ snapshot فشل، عملية الحزم كلها ما تكملش. تحديث من غير نقطة رجوع أسوأ من مفيش تحديث.

- `zient-snapshot` بيعمل subvolume جديد باسم `zient-<timestamp>-<سبب>`، وبيحتفظ بآخر ٥، وبيحدّث `/grub/snapshots.cfg`.
- `zient-rollback` بيعرض القايمة، وبـ `use <name>` أو `--latest` بيحدّث `/grub/grubenv` (`zient_default`) عشان الإقلاع الجاي يبدأ من الـ snapshot، و`normal` بيرجّع الافتراضي.
- `mkosi.extra/usr/share/zient/boot/grub.cfg` بيقرا `/grub/grubenv`، وبيحترم `zient_default`، وبيضمّن `snapshots.cfg` كـ submenu.
- **الرجوع مش بيمسح حاجة.** النظام الحالي بيفضل على القرص زي ما هو. لو الـ snapshot مش عاجبك، `zient-rollback normal` وبترجع.

### شاشة التحديث

`io.zient.Update.desktop` — نافذة GTK4/libadwaita (`zient-update-gui`)، و`zient-update` في الـ terminal لنفس الحاجة.

1. بتقرا `apt-get -s dist-upgrade` (simulate، من غير ما تغيّر حاجة) وبتقول: كام تحديث، حجم التنزيل، الوقت المتوقع.
2. بتعرض اللي هيتثبت بالاسم.
3. زرار واحد: «تثبيت الآن». الـ snapshot بياخد قبلها لوحده من الـ apt hook.
4. بعد الخلاص: «أعد التشغيل لإكمال التحديث» لو فيه حاجة محتاجة reboot.
5. لو فشل: بتقول فشل إيه وبتعرض «الرجوع إلى ما قبل التحديث».

الوقت المتوقع تقدير من الحجم وعدد الحزم، مش وعد. والنافذة بتشتغل من غير `sudo` في العرض، وبتطلب التصريح وقت التثبيت بس.

اللي **مش** متأكد منه: إن الـ btrfs snapshot بيشتغل على الصورة النهائية، وإن GRUB بيقلع من subvolume تاني. الكود بيتبني والـ CLI بيشتغل، بس التنفيذ الحقيقي محتاج تركيب على جهاز أو VM.

---

## 16. المتجر: كل حاجة مش في الصورة

الصورة فيها GNOME وFirefox وWine والمتجر. المتجر فيه ٣٦ تطبيق، وكل واحد له `catalog.json` بيقول راكّب إزاي وحالته إيه.

### المسارات، وليه كل واحد في مكانه

| المسار | امتى | ليه |
|---|---|---|
| Flatpak | الأول دايمًا لو التطبيق عنده Flatpak | sandboxed، موقّع، وبيتحدث لوحده من غير ما يلمس النظام |
| apt | أدوات GNOME الصغيرة، وبديل لما flatpak مش موجود | أدوات سطح المكتب عايزة تبقى جزء من النظام، وحجمها صغير |
| AppImage | لما flatpak مش موجود والتطبيق عنده AppImage | بيتحقق من الـ sha256 قبل التشغيل |
| deb | آخر اختيار | بيحط ملفات مش متدارة في `/usr` |

```sh
zient-store list                 # ٣٦ تطبيق، حالتهم، والمحجوب
zient-store show steam           # بيعمل إيه، وبيتحتاج إيه، ورايح فين
zient-store install steam        # Flatpak من Flathub
zient-store install gnome-calculator   # apt، مع pkexec
zient-store defaults             # يخلي المثبّت هو الافتراضي للصور وSVG وPDF
zient-store sources              # مين المصادر وإمضاناتها
zient-store doctor               # flatpak وapt وxdg-mime موجودين؟
```

`--dry-run` في كل حاجة بيطبع الأوامر بدل ما ينفّذها.

**إيه اللي متأكد منه في مسار التركيب:** مسار apt اشتغل من الأول لآخر مرة بمستودع محلي حقيقي وبـ apt وdpkg حقيقيين: الاعتمادية اتحلت، الباكيدج اتركب، والفشل (اعتمادية مش موجودة) رجع 100 برسالة واضحة. مسار flatpak اتأكد بـ stub بيرد على نفس الأوامر، مش بـ flatpak حقيقي (مفيش root هنا). الحالات اللي المستخدم بيشوفها لما التنزيل يفشل، لما مفيش مساحة، ولما الاعتمادية مش متحققة، كلها مكتوبة ومختبرة. التفاصيل في `docs/verification.md` ١٠.

### المصادر التلاتة

| المصدر | النوع | الإمضاء |
|---|---|---|
| `artcraft-oci` | Flatpak OCI (`oci+https://getartcraft.com`) | `ArtCraft Linux Release Signing Key`، `2B76 741B 414A AD6C D33E 6312 13A0 05C0 B9D7 C3ED` |
| `flathub` | Flatpak | `Flathub Repo Signing Key`، `6E5C 05D9 79C6 DAF9 3C08 1354 184D D4D9 07A7 CAE` (كامل في الـ catalog) |
| `ubuntu` | apt | أرشيف أوبنتو 26.04، موقّع بمفاتيح أوبنتو اللي في الصورة |

الـ ArtCraft apps بتحتاج Flathub كمان كـ runtime repo، لأن الـ OCI remote فيه التطبيقات بس مش الـ freedesktop runtime. الـ catalog بيعمل ده تلقائيًا.

### ArtCraft: ١٧ تطبيق، مفيش واحد stable

| التطبيق | الإصدار | الحالة (كلامهم) | الاستخدام |
|---|---|---|---|
| PhotoCraft | 0.24.6 | early alpha | تحرير صور وملفات PSD بطبقات |
| PdfCraft | 0.23.2 | early alpha | قراءة ودمج وتقسيم وOCR للـ PDF |
| AniCraft | 0.3.0 | early alpha | أنيميشن 2D |
| FigCraft | 0.20.0 | early alpha | تصميم واجهات وprototype |
| Craft Anything | 0.7.0 | early alpha | استكشاف كود وبناء نسخة منه |
| VectorCraft | 0.25.3 | in development | رسم vector وفتح SVG |
| FilmCraft | 0.21.1 | in development | مونتاج فيديو |
| LightCraft | 0.22.0 | in development | مكتبة صور وraw developer |
| EffectCraft | 0.26.0 | in development | موشن جرافيك وVFX |
| DesignCraft | 0.22.0 | in development | تصميم صفحات ونشر |
| TextureCraft | 0.7.3 | in development | رسم textures على 3D |
| MaterialCraft | 0.5.0 | in development | مواد إجرائية بالـ nodes |
| SoundCraft | 0.21.0 | in development | تسجيل ومكساج صوت |
| WordCraft | 0.21.0 | in development | معالجة نصوص |
| DeckCraft | 0.20.0 | in development | عروض تقديمية |
| CADCraft | 0.21.0 | in development | رسم هندسي 2D |
| GridCraft | 0.20.0 | in development | جداول بيانات |

### اللي كان في الصورة وبقى في المتجر

الآلة الحاسبة، Disks، System Monitor، Sushi، مدير الأرشيف، Tweaks، مدير الإضافات، Passwords and Keys، محرر النصوص: كلهم من أرشيف أوبنتو بـ apt.

وفيه كمان: Steam (Flatpak من Flathub، و`steam-installer` + `gamemode` + `mangohud` كبديل apt)، LibreOffice، GIMP، Inkscape، Krita، Blender، OBS Studio، VLC، Thunderbird.

### Waydroid: محجوب، وده مكتوب

Waydroid مش في أرشيف أوبنتو 26.04 خالص (اتفحص الفهرس كله، ٧٥٣١٧ باكيدج). وتعليمات Waydroid نفسها بتقول إنه في المستودعات الرسمية من Debian 14 وUbuntu 26.10، وأي إصدار أقدم محتاج المستودع بتاعهم اللي مش فيه `resolute`. فالمتجر بيعرضه، بيقول السبب، وبيرفض يركّب (`exit 3`) بدل ما يودّي المستخدم في طريق مسدود.

### المعالجات الافتراضية

| النوع | التطبيق |
|---|---|
| `image/png`, `image/jpeg`, `image/tiff`, `image/webp`, `image/gif`, `image/bmp`, PSD, XCF, KRA, EXR, HEIC | PhotoCraft |
| `image/svg+xml` | VectorCraft |
| `application/pdf` | PdfCraft |

المعالجات بتتحول وقت التركيب، ومش قبل كده. default handler لتطبيق مش مثبّت معناه إن الصورة مش بتفتح خالص، وده أسوأ من إنها تفتح في Loupe.

### حالة التوافق لكل تطبيق

`catalog.json` فيه لكل تطبيق `compat`: `usable_for` (يصلح لإيه)، `gaps` (اللي مش جاهز بكلامهم هم)، `verified` (اللي اتأكدت منه أنا وبتاريخه)، `not_tested` (اللي متأكدش). مثلًا PhotoCraft: مفيش AI، ١٥ أداة ناقصة، مفيش plug-ins. FilmCraft: مفيش camera RAW ولا E-AC-3. LightCraft: بعض ملفات CR3 وNEF بترجع لصورة JPEG المدمجة. SoundCraft: pre-alpha وحوالي ٤٠٪ من المسافة.

اللي مش بنعمله: مش بناخد من مواقع بتعمل "طريقة تركيب ArtCraft" لأن في domains كتير مش بتاعتهم (craftsuite.net، flatpark.org، craftingapps.org، artcraftwiki.com). المصدر هو getartcraft.com وgithub.com/storytold وflathub.org بس.

**التمن:** لو ركّبت الـ ١٧ بالـ AppImage، ده ١.٨٦ جيجا. الـ Flatpak أقل لأن الـ runtime مشترك.

---

## 17. المعاينة (Preview) والاختصارات

### Preview

`zient-preview` بيفتح الصور وPDF، وبيعدّل الصور فعليًا. هو الـ handler الافتراضي للصور وSVG وPDF في الصورة، ولما المتجر يركّب PhotoCraft أو VectorCraft أو PdfCraft بياخدوا المكان.

اللي بيعمله على الصور: قص، تدوير بأي زاوية، قلب، تغيير حجم، تعليق (تظليل، إطار، سهم، ملاحظة نصية، توقيع من صورة)، تحويل بين PNG/JPEG/WEBP/TIFF/BMP، وحفظ نسخة. التعديلات كلها على نسخة: الملف الأصلي ما بيتلمسش، وفيه Undo.

اللي بيعمله على PDF: عرض الصفحات، تدوير صفحات، استخراج صفحات، دمج ملفين، وتحويل صفحة لصورة. **اللي مش بيعمله:** التعليق على PDF نفسه. التعليق بيفلطح الصورة، ونص الـ PDF مش هيفضل قابل للبحث، فمش بنعمله ونقول إنه شغال.

```sh
zient-preview photo.jpg                    # النافذة
zient-preview info photo.jpg               # إيه ده بالظبط
zient-preview crop photo.jpg out.png --box 10,10,400,300
zient-preview annotate photo.jpg out.png --highlight 10,10,400,60 --text "بص هنا"
zient-preview sign photo.jpg out.png --signature sig.png --position bottom-right
zient-preview pdf-extract doc.pdf two.pdf --pages 2
```

**القوائم:** File، Edit، View، Tools، Help، بالترتيب الويندوزي، والاختصارات جنب كل بند بتتغير مع بروفايل الاختصارات.

### الاختصارات

بروفايلين في `/usr/share/zient/keys/profiles`، والويندوز هو الافتراضي:

| الفعل | ويندوز (افتراضي) | ماك |
|---|---|---|
| سطح المكتب | `Super+D` | `Super+D` |
| الملفات | `Super+E` | `Super+E` |
| القفل | `Super+L` | `Super+L` |
| مراقب النظام | `Ctrl+Shift+Esc` | `Ctrl+Shift+Esc` |
| نافذة التشغيل | `Super+R` | `Super+R` |
| ترتيب الشبابيك | `Super+Left/Right/Up/Down` | نفسه |
| نسخ/لصق/قص/تراجع | `Ctrl+C/V/X/Z` | `Cmd+C/V/X/Z` |
| تبديل التطبيقات، إغلاق | `Alt+Tab`, `Alt+F4` | `Alt+Tab`, `Alt+F4` |
| تصوير الشاشة | `Print` | `Print` |

```sh
zient-keys list              # البروفايل الشغال
zient-keys show              # كل الاختصارات
zient-keys use mac           # بدّل، وطبّق على dconf
zient-keys use mac --dry-run # شوف اللي هيتكتب قبل ما يتكتب
```

سطح المكتب بياخد اختصاراته من `/etc/dconf/db/local.d/00-zient-keys`، والملف ده بيتولّد من بروفايل ويندوز، وفيه اختبار بيتأكد إن الملف والبروفايل متطابقين. `Ctrl+Shift+Esc` بينادي `zient-system-monitor`، اللي بيفتح المراقب لو موجود أو بيعرضه من المتجر لو مش موجود.

تطبيقاتنا بتقرا اختصاراتها من نفس المكان، فتبديل البروفايل بيغيّرها كلها مرة واحدة. التطبيقات اللي مش بتاعتنا مش بنحاول نركّب عليها شريط قوائم: ليها اختصار، والاختصار مكتوب في مكان واحد.

---

## 18. البحث (Launcher)

`zient-launcher`: خانة واحدة، ونتايج تحتها. بتدوّر على التطبيقات والملفات، وبتحسب، وبتحوّل وحدات وعملات، وكل ده في نفس الخانة.

```sh
zient-launcher                              # النافذة
zient-launcher query "الالة الحاسبة"        # نفس النتايج في الطرفية
zient-launcher query "12 km to miles"
zient-launcher query "2+2*3"
zient-launcher query "100 usd to egp"
zient-launcher rates update                 # أسعار الصرف (محتاج إنترنت)
```

### البحث العربي

ده السبب إننا بنينا لانشر بدل ما ناخد واحد جاهز. النص بيتفكك قبل المطابقة:

| اللي بتكتبه | بيتطابق مع |
|---|---|
| `الالة الحاسبة` | `الآلة الحاسبة` (الهمزة بتتشال) |
| `الآله الحاسبه` | نفسه (التاء المربوطة = هاء) |
| `مصطفي` | `مصطفى` (الألف المقصورة = ياء) |
| `كِتَاب` / `كــتاب` | `كتاب` (التشكيل والتطويل بيتشالوا) |
| `١٢٣` | `123` (الأرقام العربية والفارسية) |

والنتيجة بتتعرض من اليمين لليسار لو أول حرف قوي عربي، حتى لو النافذة نفسها إنجليزي.

### الحساب والتحويل

- **حساب:** `2+2*3`، `(3+4)/2`، `2^10`، `sqrt(16)`. المحرك بيقرا التعبير كشجرة أرقام وعمليات، مش `eval`، فمفيش أي حاجة تتنفذ من نص.
- **وحدات:** طول، وزن، حجم، حرارة، بيانات، وقت، مساحة، سرعة. `12 km to miles`، `72 f to c`، `1.5 gb to mb`، و`إلى` شغالة زي `to`.
- **عملات:** `100 usd to egp`. الأسعار بتتخزن في `/var/lib/zient/rates.json` بتاريخها، والنتيجة بتقول تاريخها. لو أقدم من أسبوع، بتقول كده.

### الاختصارات

`Super+Space` بيفتح اللانشر. `Super` لوحده بيسيب GNOME Overview زي ما هو.

---

## 19. الملاحظات والتذكيرات

`zient-notes`: مخزن واحد محلي، مفيش حساب ومفيش سيرفر. ملاحظة تبقى تذكير، والتذكير بيفضل شايف الملاحظة اللي جاي منها.

```sh
zient-notes add "قائمة التسوق" --body "حليب وخبز"
zient-notes list
zient-notes remind <id> --due +2h          # الملاحظة بقت تذكير
zient-notes reminders                      # اللي مستني
zient-notes due                            # اللي وقته جه
zient-notes note-of <reminder-id>          # التذكير ده جاي من أنهي ملاحظة
zient-notes done <reminder-id>
zient-notes search "التسوق"
```

### المزامنة: ملفات، مش سحابة

```sh
zient-notes export notes.json              # خد الملف على الجهاز التاني
zient-notes import notes.json              # ادمجه هناك
zient-notes sync ~/Nextcloud/zient-notes   # أو تبادلوا bundles في فولدر
```

كل سجل عنده `uuid` و`updated` و`rev`. الدمج بيحصل لكل سجل لوحده: الأحدث بيكسب، وبعدين الـ rev الأعلى، وبعدين الـ uuid — فأي جهازين بيوصلوا لنفس النتيجة. الحذف بيبقى tombstone، عشان اللي اتحذف مايرجعش مع أول مزامنة من الجهاز التاني. الدمج idempotent: نفس الملف مرتين مش بيغيّر حاجة تانية.

**اللي مش موجود:** مزامنة تلقائية، وحساب، وسيرفر. أي حاجة من دول كانت هتبقى وعد مش قادرين نختبره هنا.

### العربي

النص بيتخزن زي ما اتكتب بالظبط، بالتشكيل، ويرجع زي ما هو. البحث بيفكك زي اللانشر (`التسوق` و`التسوّق` و`قائمه` كلهم بيلاقوا `قائمة التسوق`)، والقايمة والمحرر بيتعرضوا RTL لو أول حرف قوي عربي.

---

## 20. النسخ الاحتياطية: الرجوع بكلام مفهوم

`zient-backup` واجهة على نفس الـ snapshots اللي مسار التحديث بيستخدمها. الهدف إن حد ما يعرفش يعني إيه snapshot يقدر يرجّع جهازه.

```sh
zient-backup list                          # اللحظات المحفوظة، بكلام عادي
zient-backup show 20261213T091500Z-before-upgrade
zient-backup restore 20261213T091500Z-before-upgrade          # بيسأل، مش بيعمل
zient-backup restore 20261213T091500Z-before-upgrade --yes    # بيعمل
zient-backup save --reason "قبل ما أجرّب حاجة"
zient-backup undo --yes                    # رجع في كلامك
```

اللي المستخدم بيقراه قبل أي حاجة:

```
today at 9:15 in the morning, before an update

You are going back to today at 9:15 in the morning, before an update.
Your files are not deleted. Everything you have now is kept as a separate copy
you can start instead: 20261213T094654Z-before-restore-safety.
1 files in your folders changed after that point, so they will look the way
they did then.
  /home/eslam/Desktop/settings.conf
That count comes from file times, not from a full comparison, so it is close
rather than exact.
Programs you installed after that point will not be there until you install
them again.
The machine restarts to finish. Nothing is changed until you confirm.
```

الحالة اللي المطلوبة: بوّظت حاجة من ساعة وراجع لصبح النهاردة. `list` بيقول `today at 9:15 in the morning`، و`show` بيقول الملفات اللي اتغيرت من ساعتها، وإن الحالة الحالية محفوظة كنسخة أمان، وإن البرامج اللي اتثبتت بعدها هتختفي.

**الرجوع فعل واحد مؤكد:** نسخة أمان للحالة الحالية، بعدين grubenv بيتوجّه للـ snapshot، بعدين إعادة تشغيل. مفيش حذف ومفيش كتابة فوق حاجة، ومفيش إعادة تشغيل من غير `--reboot` أو من غير ما المستخدم يضغط الزرار.

**اللي مش متأكد منه:** عدّ الملفات اللي اتغيرت مبني على أوقات التعديل، مش على `btrfs subvolume find-new`، والكلام بيقول كده. والرجوع نفسه ما اتجربش على btrfs حقيقي.

---

## 21. تصوير الشاشة وOCR

`zient-shot`: صوّر، علّق، واقرأ النص. `Print` بيفتح اختيار منطقة، والنص المستخرج بيتنسخ على الحافظة.

```sh
zient-shot region                  # اختيار منطقة وحفظها
zient-shot grab --ocr --copy       # صوّر، اقرا النص، وضعه في الحافظة
zient-shot ocr shot.png --copy     # نص من صورة عندك
zient-shot annotate in.png out.png --box 10,10,200,80
```

### العربي: الأرقام الحقيقية، مقاسة هنا

Tesseract 4.1 مع نموذج العربي (tessdata_fast)، على نص مرسوم بـ Pango/Noto Sans Arabic (يعني حروف متصلة زي الشاشة):

| الحالة | CER | الحكم |
|---|---|---|
| سطر واجهة قصير، ١٢–٢٤ بكسل | 0.00 | يشتغل |
| جملة كاملة (٦٥ حرف) | 0.00 | يشتغل |
| خلفية رمادية ونص رمادي (شكل شاشة) | 0.00 | يشتغل |
| أربعة أسطر متتالية | 0.00 | **الترتيب صح**، سطر بسطر |
| أرقام عربية في سياق | 0.25 | `80%` رجعت `9680` |
| علامات ترقيم | 0.07 | الفاصلة العربية `،` بترجع `,` |
| **عربي ولاتيني في نفس السطر** | **0.35–1.10** | **مش موثوق** |

الخلاصة: العربي الخالص على شاشة نظيفة بيتقرا صح، وترتيب القراءة سليم. الحالة اللي بتفشل هي السطر المخلوط (`Wi-Fi متصل` رجعت `Wi-Fi Juco`)، والأرقام الملزوقة بعربي. عشان كده الأداة بتحذّر لما النص الناتج فيه عربي ولاتيني في نفس السطر: «read it before you paste it». مفيش تحذير لما العربي يضيع بالكامل، لأن ساعتها مفيش حاجة نتحقق منها.

النموذج الأكبر (`tessdata_best`) اتقاس كمان: 0.159 مقابل 0.212 في المتوسط على ٨ حالات، يعني أحسن شوية ومش بيحل الحالة المخلوطة. فالصورة بتشحن `tesseract-ocr-ara` العادي.

---

## 22. ربط الهاتف

النقل هو KDE Connect، لأنه موجود وبيشتغل. مفيش تطبيق Zient للهاتف ومش بنقول إن فيه. اللي بنضيفه واجهة نظيفة فوقه.

```sh
zient-phone status                 # مين متصل، والخدمة شغالة ولا لأ
zient-phone devices                # المقترن، واللي في المدى
zient-phone pair "Pixel 7"
zient-phone send report.pdf        # بيختار الهاتف المتصل لوحده
zient-phone ring "Pixel 7"         # لما تضيع منك
zient-phone remote "Pixel 7"       # يوضّح البلاجنز اللي تخلي الهاتف ريموت
zient-phone notifications          # إشعارات الهاتف على الشاشة
```

اللي الهاتف محتاجه: تطبيق KDE Connect من F-Droid أو Play، ونفس الشبكة، والاقتران مرة واحدة.

### العربي في الإشعارات

ده الجزء اللي بيبوظ عادةً: إشعار عربي في نافذة إنجليزي بيطلع وعلامات الترقيم في النهاية الغلط. كل إشعار بياخد اتجاهه من أول حرف قوي، والسطور بتاخد علامة اتجاه (U+200F) عشان الترتيب يفضل صح. الاختبارات بتغطي: إشعار عربي (rtl)، إنجليزي (ltr)، وجود العلامة في العربي وغيابها في الإنجليزي، والتقسيم على أسطر لعرض طويل.

**اللي مش موجود:** مزامنة تلقائية للصور، وإرسال SMS من الجهاز، وأي حاجة محتاجة تطبيق على الهاتف غير KDE Connect.

---

## 22b. الاختصارات: بروفايلين كاملين، ومفيش اختصار بيكدب

`zient-keys show` بيطبع كل اختصار في البروفايل اللي شغال، و`zient-keys check` بيفشل لو اختصار اتعارض مع تاني في نفس النطاق أو لو اختصار مكتوب إنه غير متاح من غير سبب. الاختصارات اللي سطح المكتب مبيقدرش ينفذها مكتوبة في `unavailable` في ملف البروفايل بسببها، وبتظهر في `show` تحت "named but not available on this desktop" بدل ما تختفي.

---

## 23. Preflight: إيه اللي هيمنع البناء قبل ما تبدأ

`tools/preflight.py` بيجاوب سؤال واحد: لو بنيت دلوقتي، إيه اللي هيفشل وليه. من غير ما يبني حاجة.

```sh
./tools/preflight.py                  # كل حاجة، مع الشبكة وفهرس الحزم
./tools/preflight.py --offline        # من غير شبكة، لكن بيفحص الجهاز كمان
./tools/preflight.py --repository-only  # الريبو بس، بيشتغل في أي مكان
./tools/preflight.py --json
```

اللي بيفحصه في الريبو: كل ملف الـ config بيشاور عليه، كل أمر Zient موجود وقابل للتنفيذ، كل `.desktop` بيعدي `desktop-file-validate`، كل unit بيعدي `systemd-analyze verify`، الـ gschema override بيتصرّف بـ `glib-compile-schemas --strict`، كل ملف Python بيترجم، والـ grub.cfg بيفتح الـ grubenv والـ snapshots.

وفي الجهاز: mkosi ٢٦ أو أحدث، القدرة على root (أو user namespaces)، ٤٠ جيجا فاضية، keyrings بتاعة أرشيف دبيان وأوبنتو، والوصول لأرشيف أوبنتو وrepo Mozilla. وبعدين بيقرا فهرس أوبنتو 26.04 الحقيقي ويتأكد إن كل اسم باكيدج في القوايم موجود (٧٧ اسم دلوقتي).

`tests/run.sh` بيشغّل الجزء الخاص بالريبو في كل مرة، والـ CI بيشغّل الكل قبل البناء.

### `tools/verify-repos.py`: السلاسل التوقيع بتتجرّب، مش بتتقرا

الـ preflight بيتأكد إن الريبو متماسك، لكنه مش بيثبت إن apt هيقبل اللي إحنا بنوقّعه. ده اللي بيعمله `tools/verify-repos.py`، وبيبني الحاجة ويجرّبها بدل ما يقرا الإعداد ويفترض إنه شغال:

- **Mozilla، على الشبكة:** بيجيب `InRelease`، ويتحقق من التوقيع بـ `gpgv` على المفتاح اللي إحنا شايلينه، ويتأكد إن البصمة هي المكتوبة في `sources.list.d/mozilla.list`، وبعدين بياخد الهاش من جوه الملف الموقّع ويتحقق بيه من `Packages`، ويقرا منه نسخة Firefox، ويقارنها بنسخة أوبنتو بـ `dpkg --compare-versions`. المقارنة دي بتطلع لصالح أوبنتو (`1:1snap1-0ubuntu9.1` أكبر من `160.0.1~build1`)، يعني الـ pin هو اللي بيمنع السناب، مش ترتيب النسخ.
- **Zient، محليًا:** بيعمل مفتاح بالسكريبت بتاعنا نفسه (`repo/scripts/zient-repo-key.sh`)، ويبني repo ويوقّعه، ويتأكد إن `gpgv` بيقبله، وإن توقيع من مفتاح تاني بيترفض. وبعدين بيوجّه **apt الحقيقي** على الـ repo ده: `apt update` بينجح، وبعدها بيعدّل `Packages` فـ apt بيرفض، وبيوقّع `InRelease` بمفتاح تاني فـ apt بيرفض بـ `NO_PUBKEY`. فحص مش قادر يفشل مش بيثبت حاجة.
- **الـ pinning:** تلات أرشيفات محلية على loopback، واحد بيسمّي نفسه Ubuntu وواحد Zient وواحد Mozilla، وفيهم أرقام النسخ الحقيقية، وملفات `/etc/apt/preferences.d` الحقيقية متطبّقة. apt لازم يختار الأرشيف الصح، ويرفض اللي الـ preferences بتمنعه.

كل ده من غير root: apt بيشتغل على مجلد بتاعه بـ `-o Dir=`، والأرشيفات بتتقدم على loopback.

```sh
./tools/verify-repos.py            # كله، مع سلسلة Mozilla على الشبكة
./tools/verify-repos.py --offline  # النص المحلي بس
```

### `tests/test_postinst.py`: الـ post-install script بيشتغل على root مزيف

`mkosi.postinst.chroot` بيقرا `ZIENT_ROOT`، ولو فاضي (زي جوّه الصورة) بيمشي على المسارات المطلقة زي ما هو. لو اتحط مسار، نفس الخطوات بتتنفّذ على الشجرة دي. الاختبار بيبني شجرة فيها كل حاجة `mkosi.extra` بيشحنها، وبيشغّل السكريبت كله، وبيتأكد إن الثيم وصل للـ ESP، والـ ١٧ أمر بيشاوروا على برامج موجودة، ووحدات أول إقلاع اتفعّلت، وقايمة الملفات اللي السكريبت نفسه بيتوقعها كلها موجودة.

`systemctl` و`dconf` و`fc-cache` و`glib-compile-schemas` بدائل بتسجّل اللي اتطلب منها. الباقي — النسخ والروابط وقاعدة الـ desktop — بيشتغل بجد.

**اللي طلع منه، وهو غلطة حقيقية:** apt بياخد أقل pin بين كل مصادر النسخة الواحدة. فلو نفس النسخة موجودة عندنا وعند أوبنتو، القاعدة التانية في `zient.pref` بتحط `-1` على نسخة أوبنتو، والنسخة كلها تبقى من غير candidate خالص: مش بتتثبت من أي حتة. عشان كده أي باكدج بنعيد نشره بياخد `+zientN` في نهاية النسخة، والفحص ده بيمسك الحالة لو حصلت.

---

## 24. أول حاجة تتصلح

**بناء الصورة نفسها مرة واحدة، على جهاز حقيقي، والتأكد إنها بتقلع.**

كل حاجة تانية في الريبو ده مبنية على افتراضات mkosi، والافتراض الوحيد اللي بيوقف كل حاجة تانية هو إن الصورة بتطلع bootable. الخطوات:

1. على جهاز فيه أوبنتو 26.04 وroot: `sudo apt install mkosi && make image`.
2. `qemu-system-x86_64` بالصورة، مع OVMF عشان Secure Boot يبقى مضبوط فعلًا.
3. لو قلعت: بص على `/efi` جوّه الصورة، لازم تلاقي `EFI/BOOT/BOOTX64.EFI` (shim)، `EFI/BOOT/grubx64.EFI` (grub موقّع)، `EFI/ubuntu/grub.cfg`، `grub/grub.cfg`، `grub/themes/zient/`.
4. لو ما قلعتش: أول log هو `mkosi.output/`، وأغلب الاحتمال إن mkosi مش لاقي الـ signed grub أو الـ kernel مش موقّع بالطريقة اللي بيفهمها.

بعد كده، بالترتيب: installer (Calamares settings + modules)، بعدها repo الحزم ومفتاحه، بعدها Wine 11، بعدها لوحة اكتشاف الهاردوير الحقيقية.

---

## 25. قرارات لسه مفتوحة

1. كودنيم Zient نفسه (`VERSION_CODENAME` بياخد `resolute` مؤقتًا).
2. قايمة إزالة علامات Canonical: `ubuntu-pro-client`، `ubuntu-report`، plymouth theme بتاع أوبنتو، وأيقونات. Canonical IPRights Policy بتطلب الإزالة قبل أي redistribution، والقايمة دي محتاجة مراجعة بند بند.
3. `InitrdProfiles=plymouth` بيحط plymouth في الـ initrd، بس الثيم جوّه الـ initrd لسه stock. الحل: `zient-plymouth-theme` كـ .deb في `InitrdPackages`.
4. `update-grub` مش بيحدّث قايمة الـ ESP.
5. Waydroid مش في الصورة، فتطبيقات أندرويد بتترفض برسالة واضحة. لو دخل، لازم يبقى في قرار عن حجم الصورة وأداء البطارية. تغيير الـ kernel cmdline بعد التثبيت محتاج أداة `zient-boot sync` لسه مش موجودة.
