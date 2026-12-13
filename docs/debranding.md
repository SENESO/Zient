# قايمة إزالة العلامات

المستخدم مش المفروض يشوف حاجة تقوله إن دي أوبنتو من جوه. وده كمان اللي سياسة
Canonical (IPRights Policy) بتطلبه من أي نسخة معدّلة بتتوزّع، فالموضوع مش شكلي بس.

القايمة دي هي اللي `tests/test_debranding.py` بيفحصها. أي سطح هنا لازم يكون
متغطّي باختبار، وأي سطح جديد بيتضاف هنا الأول.

| السطح | الملف | اللي اتعمل |
|---|---|---|
| اسم النظام | `usr/lib/os-release` | `NAME=Zient`، `ID=zient`، `PRETTY_NAME=Zient 26.04 LTS`، `LOGO=zient-logo` |
| `lsb_release` | `etc/lsb-release` | `DISTRIB_ID=Zient` |
| شاشة الترحيب النصية | `etc/issue`، `etc/issue.net` | نص Zient |
| رسالة الدخول | `etc/motd` | فاضي |
| سكريبتات رسالة الدخول | `etc/update-motd.d/` | بتتشال في الـ postinst، ومعاها إعدادات motd-news في apt |
| قائمة GRUB | `usr/share/zient/boot/grub.cfg` | عنوان Zient، مفيش Ubuntu |
| Plymouth | `usr/share/plymouth/themes/zient/zient.script` و`zient.plymouth` | ثيم Zient، والموديول مش بيطبع اسم حاجة |
| شاشة الدخول | `usr/share/glib-2.0/schemas/99_zient.gschema.override` → `org.gnome.login-screen logo` | لوجو Zient |
| About في الإعدادات | `usr/lib/os-release` + `distributor-logo.svg` | بيقرا الاسم من os-release، واللوجو بتاعنا |
| أيقونة التوزيعة | `usr/share/icons/hicolor/scalable/apps/distributor-logo*.svg` | موجودة، فأي حاجة بتدور على `distributor-logo` بتلاقينا |
| خلفية الشاشة | `usr/share/backgrounds/zient/` | بتاعتنا |
| المتجر | `usr/share/zient/store/catalog.json` | "Zient's archive" بدل "Ubuntu archive" في النصوص اللي بتتعرض |
| رسايل التحديث | `usr/lib/zient/update/` | النصوص بتاعة Zient، والأرشيف بيتسمى باسمه |
| التطبيقات | `usr/share/applications/*.desktop` | أسماء Zient |
| برامج Canonical | `mkosi.conf` → `RemovePackages` | `ubuntu-pro-client` و`ubuntu-report` و`ubuntu-advantage-tools` بيتشالوا |
| إعدادات apt | `etc/apt/preferences.d/*.pref` | بتذكر "Ubuntu" في تعليق وفي `Pin: release o=Ubuntu`، وده اسم أرشيف بيتقرا بالكود، مش علامة بتتعرض |

## الاستثناءات، ومكتوبة عشان متتنسيش

**`ID_LIKE="ubuntu debian"` في os-release.** سايبينها بقصد. باكدجات الطرف التالت
وسكريبتات `postinst` بتقراها، ولو شيلناها حاجات كتير هتبطّل تشتغل على Zient.
هي مش ظاهرة للمستخدم في أي مكان.

**`UBUNTU_CODENAME=resolute`.** نفس السبب: أدوات أوبنتو (ومنها `do-release-upgrade`
وبعض مثبّتات الـ .deb) بتقراها.

**`uname -a` بيقول Canonical.** الـ kernel اللي بنشحنه kernel أوبنتو موقّع، وده
قرار مقصود (القرار ٣ في `decisions.md`): إحنا بناخد إصلاحات الأمان من شركة بتصانها،
والتمن إن سلسلة النواة بتبان في `uname`. مفيش طريقة نشيلها من غير ما نبني kernel
بنفسنا ونوقّعه، وساعتها الإصلاحات مش هتكون من Canonical.

**أسماء الباكدجات.** نسخ زي `1:50.0-1ubuntu1` هي أسماء النسخ اللي أوبنتو نشرتها.
تغييرها معناه إن الباكدج مش هو الباكدج. الاختبار بيسمح بيها في حقل النسخة بس.
