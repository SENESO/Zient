# The decisions this repo is built on

Every decision here either came from Eslam in conversation, or was taken in the code
and recorded so it can be argued with. Decisions that came from conversation say so
next to them.

---

## 1. The base: Ubuntu 26.04 LTS, not from scratch

**Decision:** Zient is built on Ubuntu 26.04 LTS "Resolute Raccoon" (released 23
April 2026: GNOME 50, kernel 7.0, Wayland only).

**Why:** five years of security updates from Canonical free until April 2031, the
widest hardware support on Linux, and every similar distribution on the market
(Zorin, elementary and the rest) is Ubuntu underneath, so any problem someone wrote
about was written about before you hit it.

**The cost:** Canonical's IPRights Policy requires removing its marks from any
modified copy before redistribution. That list is not done yet, and it is open
decision 3 in the README.

---

## 2. The shell: GNOME 50, not Plasma

**Decision:** GNOME.

**Why:** GNOME is in `main`, which means Canonical patches the shell itself for five
years. Plasma is in `universe`, and Kubuntu LTS support is three years. The LTS
freezes a GNOME version for the cycle, so extensions tuned for 50 do not break every
six months. And Dash to Dock, Tiling Assistant and AppIndicators are maintained
inside Ubuntu itself in `gnome-shell-ubuntu-extensions`, not by one person whose
extension can disappear at any time.

**The look:** the Mac shape came off the plan. What is left: window buttons on the
left (applied in `99_zient.gschema.override`), a dock, and the Inter font.

---

## 3. Secure Boot: the whole chain is Canonical's

**Decision:** shim signed by Microsoft, grub signed by Canonical, kernel signed by
Canonical. Zient's key is used for extra modules only.

**Why:** the user gets Secure Boot working with no step, no certificate and no legal
entity. Our own key for the whole chain would have meant a blue screen for the user,
or an entity plus a certificate plus a shim-review.

**In mkosi:** `Bootloader=grub-signed` + `ShimBootloader=signed` +
`UnifiedKernelImages=none`. With `UnifiedKernelImages=auto`, mkosi builds an unsigned
UKI and the shim rejects it.

**The cost:** any out-of-tree module needs MOK enrollment. That is stated in the
NVIDIA and Broadcom profiles in `devices.json`.

---

## 4. Updates: from our own repo, and the security fix from Canonical

**Decision:** the user takes updates from `repo.zient.io` with Zient's key, not
directly from Ubuntu. We pull Canonical's updates, pass them through, publish them in
our repo, and we can hold them back.

**What is not ours:** writing the security fix itself. That is what Eslam said
plainly: "we want the security updates from a company".

**Implementation state:** the repository itself does not exist.
`etc/zient/release` holds the URL, and no apt source points at it, because a source
for a repository that does not exist breaks `apt update` on any installed machine.

**The versioning rule:** any package we republish takes `+zientN` at the end of its
version (`1.2.3+zient1`). The reason is not preference: apt takes the lowest pin
across every source that has the same version, so if the same version exists in ours
and in Canonical's, the second rule puts `-1` on Ubuntu's copy, and that version has
no candidate at all: it installs from nowhere. `tools/verify-repos.py` builds that
case and shows apt refusing it, so the checker catches this mistake before a release.

---

## 5. Windows programs: three runtimes, not one Wine

**Decision:**

- **Wine 11** for ordinary applications (Office and the like). Ubuntu 26.04 has Wine
  10.0, so 11 has to come from our repo.
- **Proton 11** for games through Steam.
- **Neutron** for Adobe. It is an external project (LGPL, beta 2, December 2026) that
  runs the whole Adobe suite on Wine 11.10 with about 260 patches. We build on it as
  a runtime; we do not rewrite it.

**Why not one Wine:** each of them has a different patchset and maturity level, and
mixing them in one prefix is the fastest way to break all three.

**The cost:** Neutron is still beta, and its CLI is not documented for us, so
`runtimes.json` has `command: null` and the runner refuses to install on it.

---

## 6. Zero-config: a device fingerprint, not a chipset name

**Decision:** at install time and at first boot, Zient reads DMI, PCI and USB and
produces a "device fingerprint" keyed on the machine's own model.

**Why:** the chipset tells you there is an Intel chip. The model tells you this
laptop's screen is OLED, its Wi-Fi is MediaTek and its camera is IPU6. That
difference is the whole difference when you are trying to fix a machine without
asking its owner.

**Implementation:** `devices.json` is the database itself, and the rules are read by
priority. A machine with no rule takes `default` instead of failing.

---

## 7. Drivers: in-tree only, as far as we can

**Decision:** any out-of-tree driver means DKMS, which means it breaks with every
kernel, which means ongoing work for us. So the default is in-tree.

**The known exceptions, all recorded in the profiles:**

| Case | Fix | Cost |
|---|---|---|
| NVIDIA | `nvidia-driver-590` from the Ubuntu archive | DKMS + MOK |
| Broadcom Wi-Fi | `broadcom-sta-dkms` | DKMS + MOK |
| DisplayLink | evdi + the DisplayLink driver | Not entirely free |
| IPU6 cameras | four Intel repos + closed firmware + DKMS | Still going upstream |
| Fingerprints | `libfprint` only | 95 USB sensors have no driver and no answer |

---

## 8. Decisions taken in the code

- **mkosi 27, and not below 26.** `MinimumVersion=26` because of `KernelModules=`
  and the boolean forms.
- **Type 1 boot entries**, not UKIs. The reason is in decision 3.
- **`mkosi.repart/` written in full** (ESP 1 GB, BIOS boot 1 MB, root 15 GB ext4)
  instead of the default, because the default ESP is 512 MB and it is not clear what
  goes where.
- **Data files are JSON, not YAML.** `devices.json`, `runtimes.json` and
  `recipes/*.json` are all JSON: standard `python3` reads them with no dependency, so
  the scripts work on any image that has python3.
- **The recipe engine refuses rather than guesses.** `draft`, or no checksum, or a
  runtime with no command = refusal. `--allow-unverified` bypasses the first two, and
  never bypasses a checksum mismatch.
- **The plymouth theme uses `script`, not `two-step`.** So there is real branding,
  but the script is deliberately very small (no `Math.*`, no fonts) because it has
  not been tried on a real runtime.

---

## 9. Firefox: a deb from Mozilla, and no snapd at all

**Decision:** Firefox is the default browser, shipped as a deb from Mozilla's
official repository (`packages.mozilla.org`), not as a snap.

**Why it needs a pin:** Ubuntu's `firefox` is `1:1snap1-0ubuntu8`, a transitional deb
whose only job is to install the snap. Mozilla's is `160.0.1~build1` with no epoch.
Comparing versions alone, Ubuntu wins. So the pin in
`/etc/apt/preferences.d/mozilla.pref` is what prevents it: Mozilla at priority 1000,
and Ubuntu's firefox at -1.

**The files:** the repository, the key and the pin exist twice: in
`mkosi.sandbox/etc/apt/` (so mkosi's own apt sees them while installing packages) and
in `mkosi.extra/etc/apt/` (so they stay on the installed machine).

**The cost:** we depend on a third-party repository for the default browser. If it
goes down, updates are delayed, and apt fails rather than installing the snap.

## 10. Translation: gettext, and English is the source language

**Decision:** every string the user sees goes through gettext in separate domains,
English is the msgid, and Arabic is a complete catalog. A language with no catalog
falls back to English.

**What is not translated, on purpose:** package names, paths, shell commands, and log
lines. A translated error message carrying a translated path is not searchable.

**The language:** Modern Standard Arabic, simplified, short sentences, no literary
links. A technical term with a clear Arabic equivalent is translated (kernel, GPU),
and one with no settled equivalent stays English (checksum, prefix, runtime, recipe).
The reason: sales in Egypt and the Gulf, Egyptian dialect reads wrong to a Gulf user,
and Modern Standard reads for both.

**Calamares:** it is Qt, so its translation is `.ts`, not `.po`.

---

## 11. Creative apps: ArtCraft, from a signed OCI remote rather than Flathub

**Decision:** the store takes ArtCraft apps from their own OCI Flatpak remote
(`oci+https://getartcraft.com`), the AppImage is the alternative when flatpak is not
present, and the deb is the last resort.

**Why:** it is the most verified path they have: the descriptor says
`Title=ArtCraft OCI`, carries a GPG key (`ArtCraft Linux Release Signing Key`,
fingerprint `2B76 741B 414A AD6C D33E 6312 13A0 05C0 B9D7 C3ED`), and a
`SignatureLookaside` for verification. All 17 apps have a working `flatpakref` on
`ai.storyteller.<name>`, branch `stable`. Flatpak also updates with `flatpak update`,
so a new version does not need an image rebuild. The AppImage is the alternative
because flatpak is not present in every install, and the deb is last because it puts
unmanaged files in `/usr`.

**The cost:** these apps are all early alpha or in development. Not one is stable, so
we do not put them in the image by default: the user installs them from the store,
and the default handlers for images, SVG and PDF switch to them only at install time.
The AppImages come to 1.86 GB if you install all 17.

**What we do not do:** we do not take from other sites that publish "how to install
ArtCraft": search results land on domains that are not theirs (craftsuite.net,
flatpark.org, craftingapps.org, artcraftwiki.com, and so on). The only sources we
trust are getartcraft.com and github.com/storytold.

---

## 12. The image is small, and everything else is in the store

**Decision:** what ships in the image: GNOME, Firefox, Wine and the recipe engine,
the file handler, the store, and the update path. Nothing else. Calculator, Archive
Manager, Tweaks, Extension Manager, Text Editor, Disks, System Monitor, Sushi,
Passwords and Keys, Steam/Proton, Waydroid, LibreOffice, GIMP, Inkscape, Krita,
Blender, OBS, VLC, Thunderbird and the ArtCraft apps are all in `catalog.json` and
not in the image.

**Why:** three reasons, in the order Eslam gave them: a smaller image, lighter
updates, and a faster download on a slow connection. A small image also means a
system update does not touch the user's apps: a Flathub app updates itself, and the
apt apps go into the same snapshot/rollback we are building.

**The cost:** a first boot has no calculator and no archive manager. The user needs
the store, and the store needs the internet. That is why these stay in the image: the
terminal (the store and the updater live in it), Loupe as the default image handler
until the store installs PhotoCraft, `flatpak` itself, and Mesa/Vulkan because the
shell needs them.

**The numbers:** 67 package names in the three lists after trimming, from 79. Twelve
came out (file-roller, gamemode, gnome-calculator, gnome-disk-utility,
gnome-shell-extension-manager, gnome-sushi, gnome-system-monitor, gnome-text-editor,
gnome-tweaks, mangohud, seahorse, steam-installer) and one went in (flatpak). That is
a count of names in the lists, not a count of installed packages: the installed count
comes out of `dpkg-query` after a real build, and the build has not been done here.

**Waydroid:** blocked plainly, not promised. It is not in the 26.04 archive, and
Waydroid's own instructions point at the official repositories from Debian 14 and
Ubuntu 26.10.

**Correction (15 December 2026): five of them are in the image, and that is right.**
Calculator, Disks, Text Editor, Passwords and Keys, and Game Mode are now part of the
image rather than the store. Not because someone changed their mind about size, and
not because the list was forgotten: `ubuntu-desktop-minimal` Recommends them, and apt
installs Recommends by default, so when we checked the installed set (1892 packages
computed from the archive indexes) they were there. We left them because the target
is Mac: the Mac has Calculator, Disk Utility, TextEdit, Keychain Access and Game Mode
from the start. Pinning them out with -1 would have made the image match a sentence
in a file rather than match the product. What stays in the store is what the system
does not carry: Archive Manager, Tweaks, Extension Manager, System Monitor, mangohud,
Steam, and the rest.

**What changed in the files:** the sentence in
`mkosi.conf.d/20-packages-desktop.conf` that said Calculator, Archive Manager,
Tweaks, Extension Manager and Passwords are "one click in the store" now says the
truth. And Recommends is not a guarantee: any Ubuntu package that adds a new
recommendation enters the image without anyone noticing, which is why there is a pin
for snapd in `mkosi.sandbox/etc/apt/preferences.d/no-snapd.pref`, because decision 9
says it is not present and it had come in through exactly that door (84 MB).

**A difference worth recording:** `ubuntu-pro-client` and `ubuntu-report` also reach
the image, the first as a Depends of `ubuntu-minimal` and the second as a Recommends
of `ubuntu-desktop-minimal`, and are removed after install with `RemovePackages`. So
they are not absent, they are removed. The final image looks the same either way, and
the difference is that the pin prevents from the start and `RemovePackages` deletes
after the fact - and a silent deletion can hide a new drift, so it is written down
here.

---

## 13. Keyboard shortcuts: two profiles, and Windows is the default

**Decision:** there are two shortcut profiles in `/usr/share/zient/keys/profiles`:
`windows` (default) and `command`. Switching is `zient-keys use command`, and the profile
applies to the desktop (dconf) and to our own apps (which read it at runtime).

**Why:** most people coming to Zient come from Windows, and a shortcut that is not
there is the first thing felt. The default has to be the one they know, with the
alternative there for whoever wants it.

**In the Windows profile:** `Super+D` desktop, `Super+E` files, `Super+L` lock,
`Ctrl+Shift+Esc` System Monitor, `Super+R` the run window, `Super+Left/Right/Up/Down`
window snapping, and `Ctrl+C/V/X/Z`, `Alt+Tab`, `Alt+F4` and `Print` as they are. The
Mac profile turns application shortcuts into Command and leaves desktop shortcuts on
Super, because converting them would collide with the shell.

**The cost:** `Ctrl+Shift+Esc` calls `zient-system-monitor`, which opens System
Monitor if it is installed, and offers it from the store if it is not. A shortcut
that does something beats a silent shortcut.

**Addendum (from Eslam in conversation):** both profiles are complete, not just the
essentials. In Windows: Super for search, Super+D for the desktop, Super+E for files,
Super+I for Settings, Super+L to lock, Super+R to run, Super+Tab for task view,
Super+arrows to snap, Super+Ctrl+arrows to switch workspace, Super+number for a
pinned app, Super+P for displays, Super+Shift+S to capture a region, Alt+Tab, Alt+F4,
Ctrl+Shift+Esc, F2, F5. And Mac: Command where Control was, Command+Space,
Command+Tab, Command+Q/W/N, Command+comma, Command+backtick, Command+M, Control+Up.

**And the rule that prevents empty promises:** every shortcut in any profile is
either really applied or written down as unavailable with the reason, and the list is
in `unavailable` in the profile file. `zient-keys check` fails if a shortcut collides
with another in the same scope, or if a shortcut is available with no reason. The
test also fails if a profile advertises a desktop shortcut and no `DESKTOP_BINDINGS`
connects it to something.

**What is unavailable right now, and why:** Super+V for clipboard history (GNOME has
no clipboard manager; it needs a level-2 extension), Super+X for quick links (nothing
like it in GNOME), Super+Ctrl+D for a new workspace (GNOME creates workspaces on
demand, and pinning the shortcut needs fixed workspaces), Super+. for emoji (there is
no system-wide emoji picker; what exists inside GTK apps is Ctrl+Period), and
Command+H to hide (GNOME's window manager minimises and does not know how to hide).

---

## 14. Menus: a full menu bar for our apps, shortcuts for everyone else's

**Decision:** every app of ours has a menu bar in the Windows order: File, Edit, View,
Tools, Help, with the shortcut next to each item, changing with the profile. For apps
that are not ours (GTK, Flathub and the rest) we do not try to bolt on a menu bar they
do not export: we reach the same thing with a keyboard shortcut, and the shortcut is
written down in one place.

**Why:** a menu bar forced onto an app that does not expect one looks broken, and
injected menus fork with every app update. A shortcut does the work without touching
the app.

**The cost:** a user looking for "File" in a third-party app will not find it. We
made up for it with `Ctrl+Shift+?` in our apps, and with the shortcut table in
Settings.

## 15. Roadmap: six essentials, then the Windows and Mac fingerprints

**Decision:** the order is in `docs/roadmap.md`. The first six: Preview, then the
Launcher, then Notes and Reminders, then the backup interface, then Screenshot with
OCR, then the phone link interface. After them the Windows fingerprints (Snap
Layouts, clipboard history on `Super+V`, the PowerToys set, Task View and Alt+Tab with
previews, face unlock), then Mac (Stage Manager, on top of Spotlight, Quick Look and
Time Machine which are already in the six).

**What we will not do, written in the roadmap:** Continuity, Handoff, iMessage and
AirDrop with Apple devices. Those need Apple itself, not code we are missing.
LocalSend covers moving files.

---

## 16. Arabic search: letter normalisation, not text matching

**Decision:** `zient-launcher` normalises the text before matching: it strips
diacritics and kashida, folds the hamza forms of alef to bare alef, alef maqsura and
yaa-hamza to yaa, taa marbuta to haa, and waw-hamza to waw, and converts Arabic-Indic
and Persian digits to Latin digits. The result list is displayed RTL when the first
strong character is Arabic.

**Why:** people write the same word in different shapes, and a search that matches the
text literally is "not working" as far as they are concerned. The word for
"calculator" written with the hamza, without it, and with taa marbuta for haa is one
word, and a search engine that does not know that is a broken search engine. That is
the reason building a launcher beat adopting one.

**The cost:** normalisation widens the match, so a word can find something unintended.
We made up for it with ordering: exact match, then prefix, then word start, then
anywhere, then subsequence. And the first result is what Enter opens.

**The shortcut:** `Super+Space` opens the launcher in both profiles. `Super` alone
leaves the GNOME Overview, because taking the shortcut off the shell means breaking
the behaviour a current user has.

---

## 17. Notes and reminders: one local store, and sync is files

**Decision:** notes and reminders in a local SQLite database
(`~/.local/share/zient/notes/notes.db`). No server and no account. Syncing between two
machines = exchanging a JSON bundle in a folder (or a file moved any way you like).
The merge is per record: the newer `updated` wins, and on a tie the higher `rev`, then
the uuid - so any two machines reach the same result without talking. A deletion is a
tombstone, not a deleted row.

**Why:** any promise of cloud sync we cannot run here is an empty promise, and a sync
that resolves a conflict wrongly loses the user's work. Deterministic merging and
tombstones are cheaper and more honest, and they work offline.

**The cost:** no automatic sync between machines. The user has to run
`zient-notes sync <folder>` (or export/import). If a real conflict happens (same
moment, same rev), the uuid decides - which is not "smart", but is predictable.

**The link:** a note can become a reminder (`remind`), and the reminder keeps seeing
its note (`note_uuid`), and the reminder shows you the note (`note-of`). Deleting the
note deletes its reminders with it.

---

## 18. The shell: we extend GNOME, we do not write a shell from scratch

**Decision:** the shell workstream (a dock with the Mac shape and Windows behaviour,
Snap Layouts, a top bar, Mission Control, window buttons on the right by default with
a switch to the left tied to the shortcut profile) is built as extensions and add-ons
on top of GNOME. We do not write a compositor and we do not write a shell from
scratch.

**Why:** a shell from scratch means years of work: input, output, devices,
accessibility, HiDPI, settings, shortcuts, compatibility with every app. GNOME gives
us all of that, plus five years of Canonical's security updates on top. We add what is
missing; we do not redo what works.

**The cost:** some things will not be exactly like Windows or Mac, because they will be
built on GNOME's rules. Snap Layouts in particular needs a patch in mutter or an
extension that plays with the compositor, and is not guaranteed to feel as smooth as
Windows 11.

**The order:** after the six apps and the Windows and Mac fingerprints. Not started
yet.

---

## 19. Backup: an interface over the snapshots, not a second system

**Decision:** `zient-backup` is an interface over the same snapshots the update path
uses. Going back = a safety copy of the current state, then pointing grubenv, then a
restart. No deletion and nothing written over.

**Why:** a second backup system would mean two sources of truth, and the first time
they disagree, which one is right? The snapshots already exist and are taken before
every update, so what was needed was understandable language and one confirmed action,
not a new engine.

**Counting the changed files:** from modification times, not from
`btrfs subvolume find-new`. The interface says so plainly, because an exact number that
lies is more dangerous than a stated estimate.

---

## 20. OCR: tesseract with Arabic, and the limits written into the interface

**Decision:** `zient-shot` uses tesseract with `ara+eng`, and the text is copied to the
clipboard. The tool warns when the text contains Arabic and Latin on the same line.

**Why:** this is what the Ubuntu archive has, and it was measured: pure Arabic at CER
0.00 at sizes 12-24 px, and the order is right across four lines. What fails is the
mixed line (0.35-1.10), and digits glued to Arabic (0.25). `tessdata_best` is a little
better on average (0.159 against 0.212) and does not solve the mixed case, so it is not
worth 12 MB more in the image.

**The cost:** the mixed line is not reliable, and the warning appears after the read,
not before it. If the text is lost entirely (Arabic read as Latin), no warning is
possible, and the user sees it with their own eyes.

---

## 21. The shell in three levels, and no extensions from the web

**Decision:** the work has three levels: (1) settings, themes and defaults (days), (2)
extensions for the dock, Snap Layouts, motion, blur and menus (weeks), (3) patches to
gnome-shell and mutter for motion, gestures, the overview and the micro-interactions
(months, and after the image boots).

**And the most important decision:** any extension we depend on is forked, pinned to
GNOME 50, and maintained by us. We do not depend on an extension installed from the
web.

**Why:** a GNOME update switches off extensions that are not updated, and the user
wakes up to a broken screen having done nothing. That is the fastest way to lose
someone's trust. A pinned fork means our own update decides when it moves, not GNOME's.

**The cost:** permanent maintenance work with every GNOME release. Acceptable, because
it is cheaper than supporting users whose screen is broken.

**And the rule is general, not just about extensions:** take an existing library, fork
it and change it - that beats a library we depend on that is not in our hands, and it
beats writing it from scratch. A fork we maintain is the default. The only exception:
if the library is wrong at the core, not in need of a small change, then rewriting is
cheaper than maintaining. (This rule comes from Eslam in conversation.)

---

## 22. Phone: KDE Connect, and no app of our own

**Decision:** the transport is KDE Connect, and what we make is an interface
(`zient-phone`) on top of it. There is no Zient phone app.

**Why:** KDE Connect exists, is open, runs on Android and iOS, and pairs over the local
network. An app of our own would have meant Android code + a store + updates + a
security review, for the same function.

**The cost:** the experience is limited to what KDE Connect does, and the phone app
does not look like Zient. Acceptable: function matters more than looks here.

---

## 23. Language: English is the original, and Arabic is built in the image

**Decision (from Eslam in conversation):** the system is not Arabic-only. English is
genuinely the first language: every string starts English in the code, Arabic is a
translation beside it, and the desktop is never forced into Arabic. The first run asks
the user which language they want, and does not infer it from the region. If the region
says Arabic, the choice is preselected on Arabic, but the decision is theirs.

**Why:** the market we are aiming at is Arabic, but a distribution that comes up in
Arabic to someone who does not read English is the same mistake the other way round: it
shuts out the people who work in English, which is most developers and company owners.
An explicit choice at first run is cheaper than guessing right once and wrong once.

**In the code:**
- `Locale=en_US.UTF-8` in `mkosi.conf`, so the machine comes up in English until
  someone says otherwise.
- Every msgid is English. The test fails if it finds a msgid containing Arabic, meaning
  an Arabic string with no English original.
- The test also fails if it finds Arabic in the code outside `_()`, except in three
  files that state the Arabic is data rather than a string: the letter normalisation
  table, the words the calculator accepts, and the Arabic language's own name written
  in Arabic.
- `zientfirstrun.suggested_language()` reads the timezone and returns `ar` or `en` for
  the preselection only. Nothing is applied until the user presses Continue.
- `/etc/locale.gen` has `en_US.UTF-8` and `ar_EG.UTF-8`, and the postinst runs
  `locale-gen`. Without that, choosing Arabic writes `LANG=ar_EG.UTF-8` and the session
  stays English because glibc cannot find the locale.

**The cost:** every new string has to be written in English first and added to the
Arabic catalog, and the test catches both.

---

## 24. Removing Ubuntu's marks, and the exceptions written down

**Decision (from Eslam in conversation):** nothing the user sees says this is Ubuntu
inside: the system name, `lsb_release`, the GRUB menu, Plymouth, the login screen,
About, the login message and its scripts, the store, the update messages, the icons and
the wallpapers. And `ubuntu-pro-client` and `ubuntu-report` are removed from the image.
That is also what Canonical's policy requires of any modified copy, so it is not
cosmetic.

**The exceptions, each with a reason:**
- `ID_LIKE="ubuntu debian"`: third-party packages and `postinst` scripts read it, and
  removing it breaks a lot.
- `UBUNTU_CODENAME=resolute`: Ubuntu tools read it, and it is not visible to the user.
- `uname -a` says Canonical: we ship Ubuntu's signed kernel on purpose (decision 3), and
  the cost is that the name shows in `uname`. The alternative is building and signing a
  kernel ourselves, and then the fixes are not from a company that maintains them.

**The guard:** `docs/debranding.md` is the list, and `tests/test_debranding.py` checks
every surface in it and fails if the mark comes back, and also fails if a surface is
added to the list with no test.

---

## 25. The step rule: any task costing us more than Windows and Mac is a defect

**Decision (from Eslam in conversation):** the user should not feel a difference, and
should find things easier. Twenty everyday tasks were audited in `docs/steps-audit.md`
with step counts for Windows 11, Mac and Zient, and every row names the Zient file that
performs the task.

**The rule:** any task where we have more steps than both of them is a defect with a
name and a place in the queue, not a preference. The numbers are updated when the path
changes, and numbers I am not sure of say so next to them.

**What came out right now:** restoring a deleted file (5 steps for us against 4 and 3),
no path to change the default browser, no printer setup, and the wallpaper needing an
app.

---

## 26. The boot experience: one screen, and a measurable standard

**Decision (from Eslam in conversation):** boot, login and lock are treated as one
screen that changes, not three programs. The mark in the centre with a thin line under
it and no technical text, a handover with a fade and a login screen with the same
background, a login with the user's picture and a password or PIN or fingerprint
depending on the hardware, a lock with a large clock and notifications and one gesture,
and user switching without logging out.

**The acceptance standard:** no black flash and no resolution change between any two
stages, from firmware to the desktop. That is written in `docs/boot-experience.md` and
repeated in `docs/roadmap.md` before the third level of shell work.

**Why this is a standard rather than taste:** the black flash is what makes a system
feel assembled from parts. A person cannot name it, but feels it every time they open
the machine.

**What is unavailable and written down:** face unlock is not in GNOME (howdy needs PAM
and an IR camera and is not in the image), and PIN is not in GDM's ordinary interface.
Both are written in `docs/boot-experience.md` instead of being promised.

## 27. No mutter fork: blur comes from a pinned extension we maintain

**Decision:** mutter 50.1 and gnome-shell 50.1 stay Ubuntu's as they are. Blur behind
windows comes from Blur my Shell v78, pinned in the image by version and hash
(`extensions/blur-my-shell.pin.json`), set with a dconf default, with `zient-blur` as
the off switch. Details in `docs/blur.md`. And `docs/compositor.md` (a compositor patch
plan) is deferred by this decision, not implemented.

**Why:** GNOME 50 has no background blur at all: mutter 50 has a blur node in its copy
of Clutter and nothing calls it, and the shell uses `Shell.BlurEffect` in one place only
(the lock screen, `js/ui/unlockDialog.js`). The only route on 46.04 without a fork is an
extension that puts a blur actor under every window and lowers its content's opacity.
The fork means a permanent rebase on every mutter point release (50.7 alone is seven
points on the same branch), for exactly the same look. Upstream's own patch that does
this (!5071) was 21 files and +1271 lines, still needs an occlusion and damage policy
per window, and upstream will not accept it anyway. (Sources:
`gitlab.gnome.org/GNOME/mutter/-/merge_requests/5071`, `.../mutter/-/tree/50.1`,
`.../gnome-shell/-/tree/gnome-50`.)

**The cost:** an extension is not a stable API. GNOME 51 removed `Shell.GLSLEffect` and
broke every extension that depended on it until they were fixed. So we maintain the
fork, we keep a checklist with every shell update, and we measure performance before
announcing any number. And the blur will never be as clean as real compositor blur.

**What would change the decision:** if the product ends up wanting blur behind windows
even if the shell changes later, then the decision is a compositor rather than GNOME.
The `ext-background-effect-v1` protocol that landed in 51 is not a substitute for the
extension: it is for apps that ask for blur themselves, and neither the shell nor most
apps ask for it, and GTK 4.23.3 sends an empty region, meaning "no blur wanted"
(gtk#8344).

## 28. A guard that cannot read what it measures fails, it does not print "unknown" and carry on

**Decision:** every check in the scripts takes its value from a file or a tool: if the
read comes back empty, the build stops (`die`). No `|| true` after a read, no wrapping a
check in `if [ -f ... ]` without the extraction's own failure stopping the build, and no
default value like `unknown` or `0` meaning "I could not read it". And every check
prints what it read in the log on one line, so the value is visible to whoever reads the
log rather than hidden inside the comparison.

**Why:** the kernel check in `iso/build-iso-chassis.sh` took the kernel version from
`/casper/vmlinuz` with `grep -a`. The kernel is compressed, so the grep came back empty,
and the script printed `chassis kernel: unknown` and carried on. Which means the
comparison the check existed for never happened in a full day of runs. The image was
built with kernel 7.0.0-30 (the chassis kernel) and modules 7.0.0-48 only, so the live
session could not load `nls_iso8859-1` (so mounting the vfat ESP failed with exit 32) or
`9p` (so the capture share failed), and the install died in 11 seconds at `unpackfs`. A
guard that prints "unknown" and carries on is worse than no guard: it reassures you that
the thing you were afraid of is not happening.

**The other checks of the same kind** (all inspected the same day):

| Location | Problem | State |
|---|---|---|
| `iso/build-iso-chassis.sh:141` | extracts `vmlinuz` with `\|\| true`, and the whole kernel check sits inside `if [ -f ... ]`, so if the extraction fails the entire check is skipped and the build succeeds | Still open |
| `iso/ci/install-proof.sh:114` | if `sha256sum` fails, `sum` is empty, and the comparison `"" = ""` treats the frame as a duplicate and deletes it, which loses evidence | Still open |
| `iso/build-iso-chassis.sh:124` | if the SHA256SUMS file did not download, it prints a WARNING and the ISO ships unverified | Still open, and needs a decision |
| `tools/ci-publish.sh:110` | a `git commit` that fails for any reason prints "nothing changed to publish" and exits 0 | Still open |
| `tools/build-image.sh:32`, `iso/build-iso.sh:68` | the opposite: they stop if they cannot read the mkosi version, and stop if there is no kernel in the tree | Fine |

**What would change the decision:** if a check ends up taking its value from the network
only (like SHA256SUMS) and the build has to run offline, then the failure has to be
explicit and written into `status.md` as "built without verification", not a WARNING in
a long log that someone can miss.

## 29. The Appearance pane offers the accents this system has, not the slots the reference fills

The reference's Appearance pane lays out nine accents: Multicolor, Blue, Purple, Pink,
Red, Orange, Yellow, Green, Graphite. GNOME's accent is one colour chosen from a fixed
set, and it has no multicolour accent and no graphite, so two of those nine have nothing
behind them here. The pane lists the nine GNOME has in the reference's order - blue,
purple, pink, red, orange, yellow, green, then teal and slate where the reference puts
multicolour and graphite - because a swatch is a setting, and a swatch that sets nothing
is the greyed-out row this project keeps out of the sidebar.

The same rule settles three more rows the reference has and this pane does not. Highlight
colour, Sidebar icon size and Allow wallpaper tinting in windows have no setting on this
system; they would be controls that look right and do nothing. Show scroll bars is the
one of that group that does exist - `org.gnome.desktop.interface overlay-scrolling` - and
it is a candidate for the pane, not a decoration.

Auto, the third option beside Light and Dark, is the interesting one. The reference has
it and this system does not: GNOME's colour scheme is a choice, default or prefer-dark,
with nothing that follows the clock. Adding Auto would mean either a fake option or a
timer of our own deciding when to switch the desktop's appearance, and a desktop that
changes under someone at dusk because we guessed is worse than one that waits to be
asked. If it is wanted, it is a feature with its own decision, not a third segment.

**What would change the decision:** a GNOME release that ships an automatic colour
scheme, or a multicolour accent that follows the wallpaper. Then the slot exists and the
control should appear.
