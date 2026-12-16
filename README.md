# Zient OS

A Linux distribution built on Ubuntu 26.04 LTS (Resolute Raccoon) with GNOME 50, and a single promise: the user does nothing. No terminal, no driver installs, no Wine configuration. Windows programs install with one button.

This repo is the layer on top of Ubuntu: image configuration, branding, hardware detection, and the Wine recipe engine. The kernel, the shim and the security updates stay Canonical's, as decided.

---

## 1. State of the repo

Working today:

- `mkosi.conf` and the package and repart layers: mkosi 27.1 reads all of them with no warning, and `mkosi summary` prints the right settings.
- Every package name in the three layers was checked against the real Ubuntu 26.04 index (main/restricted/universe/multiverse) on 13 December 2026. No invented names.
- Branding: five surfaces, each bound to a real file on disk, and the rendered images were inspected by eye.
- `zient-hwd`: reads DMI, PCI, USB and the CPU, produces a stable device fingerprint, and turns it into a plan from `devices.json`. Run on the machine the code was written on and produced a correct result.
- `zient-firstboot`: connects detection to action (modules, kernel cmdline, driver packages) and writes a report. A full `--dry-run` was run.
- `zient-wine`: schema + runner + three recipes. Install was exercised end to end against a fake wine and a fake winetricks, so every connection is confirmed.
- **Translation**: every string the user sees goes through gettext, and the Arabic catalog is complete (105 messages in three domains). Tested with `LANGUAGE=ar` (came out Arabic) and `LANGUAGE=en` (back to English).
- **File handler**: a double click on `.deb`, `.exe`, `.AppImage`, `.flatpakref` or `.apk` opens a window, not a terminal. The APK is checked by ABI before anything else, and the `.exe` goes to the recipe engine.
- **First-run wizard**: language, network, and a screen that states the hardware check result in plain words.
- **CI**: `.github/workflows/image.yml` builds the image on a runner and boots it in QEMU, and publishes the image and the serial log as artifacts.
- 111 tests in `tests/`, all passing.

What is not working, and I will not claim it is:

- **No full build has been run.** Why is in `docs/verification.md`. That means the image itself has never been produced or booted.
- **No live ISO and no installer.** The Calamares branding files exist, but `settings.conf` and the module list are still missing. `mkosi --profile=live` builds a filesystem that boots, but it does not start the installer on its own.
- **The plymouth theme and the GRUB theme have not been tried on a real screen.** The files are written to spec, but without a real runtime I cannot say they display correctly.
- **Wine 11 is not in Ubuntu.** Ubuntu 26.04 ships Wine 10.0. Recipes that need 11 will fail the version check instead of installing something that will not work. We need our own repo for that.
- **Neutron is not wired up.** There is no command for it in `runtimes.json`, and the runner refuses to install a recipe on a runtime with no command.
- **No default browser.** That is an open decision, not an oversight. Details below.

---

## 2. The tree

```
zient/
├── mkosi.conf                     # main image configuration
├── mkosi.version                  # ImageVersion from the date
├── mkosi.conf.d/
│   ├── 10-packages-base.conf      # layer 1: the base system
│   ├── 20-packages-desktop.conf   # layer 2: GNOME
│   └── 30-packages-zero-config.conf  # layer 3: the zero-config layer
├── mkosi.repart/                  # ESP + BIOS boot + root
├── mkosi.profiles/live/           # mkosi --profile=live: casper + calamares
├── mkosi.postinst.chroot          # inside the image at build time
├── mkosi.extra/                   # everything laid over the packages
│   ├── usr/lib/os-release
│   ├── etc/{lsb-release,zient/release,plymouth,default/grub.d}
│   ├── usr/share/plymouth/themes/zient/
│   ├── usr/share/grub/themes/zient/
│   ├── usr/share/calamares/branding/zient/
│   ├── usr/share/{pixmaps,backgrounds,icons,glib-2.0}
│   ├── usr/lib/zient/hwd/zient-hwd          # hardware detection
│   ├── usr/lib/zient/firstboot/zient-firstboot
│   ├── usr/lib/zient/wine/zient-wine        # the recipe engine
│   ├── usr/share/zient/hardware/devices.json
│   ├── usr/share/zient/wine/{schema,recipes,runtimes.json}
│   └── usr/lib/systemd/system/zient-firstboot*.{service,timer}
├── mkosi.extra/usr/lib/zient/files/     # file handler (core + CLI + GUI)
├── mkosi.extra/usr/lib/zient/firstrun/  # first-run wizard
├── mkosi.extra/usr/share/applications/  # .desktop + mimeapps.list
├── mkosi.sandbox/etc/apt/         # Mozilla repo at build time (before packages)
├── repo/                          # our repo: aptly + key + sync + systemd
├── mkosi.extra/etc/apt/           # pinning: zient.pref + 80-zient-snapshot
├── mkosi.extra/usr/lib/zient/update/  # update, snapshots and rollback
├── mkosi.extra/usr/lib/zient/store/   # app store: catalog + CLI
├── mkosi.extra/usr/lib/zient/preview/ # preview: engine + window
├── mkosi.extra/usr/lib/zient/keys/    # shortcut profiles + zient-keys
├── mkosi.extra/usr/lib/zient/launcher/ # search: engine + window
├── mkosi.extra/usr/lib/zient/notes/   # notes and reminders + sync
├── mkosi.extra/usr/lib/zient/backup/  # backup interface in plain words
├── mkosi.extra/usr/lib/zient/shot/    # screenshot + Arabic OCR
├── mkosi.extra/usr/lib/zient/phone/   # phone link over KDE Connect
├── mkosi.extra/usr/lib/zient/text/    # Arabic shaping and direction, shared
├── mkosi.extra/usr/share/zient/store/ # catalog.json + the schema
├── locale/ar/LC_MESSAGES/*.po     # the Arabic catalog (source)
├── tools/po2mo.py                 # compiles .po to .mo without gettext
├── tools/preflight.py             # what will stop the build, before the build
├── tools/verify-repos.py          # apt signature chains and pinning, tried not read
├── .github/workflows/image.yml    # build + boot on a runner
├── branding/                      # design sources + what has to be replaced
├── docs/{decisions,verification,roadmap}.md
├── tests/                         # 401 tests + fixtures
├── Makefile
└── README.md
```

### Where the specs live

The look and the behaviour are specified in `docs/`, and the code is held to those files rather than the other way round:

| File | What it specifies |
|---|---|
| `docs/macos-study.md` | The study of every macOS era, System 1 to Golden Gate, used as the implementation spec |
| `docs/design-language.md` | The design tokens: materials, type, spacing, radii, shadows, motion |
| `docs/macos-design-brief.md` | What Apple actually does, measured, and where Linux imitations get it wrong |
| `docs/window-spec.md`, `docs/menubar-spec.md`, `docs/apps-view-spec.md`, `docs/dock.md` | Window chrome, the top bar, the Apps view, the dock |
| `docs/icon-spec.md`, `docs/icons-spec.md`, `docs/icons-inventory.md`, `docs/pointer-spec.md`, `docs/wallpaper-spec.md` | Icons, cursors, wallpapers |
| `docs/compositor.md`, `docs/blur.md` | Blur and the compositor extension |
| `docs/store-plan.md`, `docs/store-rejected.md` | The store |
| `docs/installer.md`, `docs/boot-experience.md`, `docs/crash-recovery.md` | Installer, boot experience, crash recovery |
| `docs/filemanager-spec.md`, `docs/filemanager-candidates.md` | The file handler and what else was considered |
| `docs/decisions.md` | Every decision the repo is built on, with the reason and the cost |
| `docs/verification.md` | What was verified, how, and what was not |
| `docs/roadmap.md`, `docs/parity.md`, `docs/personas.md` | The order of work, macOS parity, and who the product is for |
| `docs/building.md` | Building, in more detail than this README |

---

## 3. How to build

You need mkosi 27 or newer (confirmed on 27.1). On Ubuntu 26.04 itself:

```sh
sudo apt install mkosi
make summary     # prints the settings mkosi understood, without building
make image       # builds mkosi.output/zient.raw.zst
make live        # builds the live filesystem instead of the image
make check       # all the tests
```

The build needs root or unprivileged user namespaces. The final image should be 4 to 6 GB compressed, with a 15 GB minimum root partition.

Two things stop the build on a host that is not Ubuntu, or on Ubuntu without certain packages:

- mkosi's default tools tree is Debian, and it needs `debian-archive-keyring` on the host. If it is missing: `sudo apt install debian-archive-keyring ubuntu-keyring`.
- `-p` in mkosi means `--package`, not `--profile`. A profile is enabled with `--profile=live` (which is what the Makefile does).

`mkosi.conf` carries `MinimumVersion=26` so that anyone on an older mkosi fails with a clear message instead of building something incomplete.

---

## 4. Package layers

The split is not cosmetic; every layer has a reason:

| Layer | File | What is in it |
|---|---|---|
| 1 | `10-packages-base.conf` | Kernel, shim and grub, plymouth, networking, system tools. Nothing the user sees. |
| 2 | `20-packages-desktop.conf` | `ubuntu-desktop-minimal` (all of GNOME 50) + fonts + Arabic + the tools Zient adds. |
| 3 | `30-packages-zero-config.conf` | Wine, winetricks, Mesa/Vulkan, and the runner's tools. |

**The image is small on purpose.** What ships in it: GNOME, Firefox, Wine and the recipe engine, the file handler, the store, and the update path. Everything else is opened on purpose, through the store: Calculator, Archive Manager, Tweaks, Extension Manager, Text Editor, Steam, Waydroid, LibreOffice, GIMP, and every ArtCraft app. The count: 67 package names across the three lists (79 before trimming), which shortens the download and cuts the number of packages updated every time.

Two things you have to know about layer 3:

- **Steam is not in the image.** It was, and it came out with the small-image decision. The Proton runtime in `runtimes.json` tells the user to install Steam from the store first, and the runner refuses to start a game before that instead of failing obscurely.
- **Wine in Ubuntu is 10.0; we want 11.** The line is there, but our recipes say `minimum_version: 11.0`, so the runner refuses to install until Wine 11 is in our repo. That is deliberate: a clear failure beats a prefix built on the wrong version.
- **Firefox comes from the Mozilla repo, and snapd is not present at all.** The `firefox` package in Ubuntu 26.04 is `1:1snap1-0ubuntu8`, a transitional deb that installs the snap. Mozilla's build is `160.0.1~build1`, and Ubuntu's epoch wins the comparison. That is why there is a pin in `/etc/apt/preferences.d/mozilla.pref`: Mozilla's repo at priority 1000, and Ubuntu's firefox at -1 (impossible, not merely low priority). If the Mozilla repo goes down, apt fails instead of installing the snap behind the user's back.

---

## 5. Branding: five surfaces, each one a file

| Surface | File | What has to be replaced |
|---|---|---|
| System identity | `usr/lib/os-release` + `etc/lsb-release` + `etc/zient/release` | Nothing. The values are final, except `VERSION_CODENAME`, which takes Ubuntu's codename until Zient has one of its own. |
| Boot screen | `usr/share/plymouth/themes/zient/` | `logo.png` and `pulse.png` are temporary artwork. The `.script` itself is what drives the motion. |
| GRUB menu | `usr/share/grub/themes/zient/` + `usr/share/zient/boot/grub.cfg` | `background.png` (1920x1080) and the watermark logo. The font is still Unifont; Inter needs `grub-mkfont`. |
| Installer | `usr/share/calamares/branding/zient/` | `productLogo.png`, `productIcon.png`, `wallpaper.png`, and the strings in `branding.desc`. |
| About and the mark | `usr/share/pixmaps/zient-logo.svg` + `icons/hicolor/scalable/apps/` | The logo is a geometric placeholder (a square with a Z). A real mark still has to be designed. |

The current logo is simple on purpose: `branding/logo/zient-logo.svg` is the source, and every PNG is generated from it. When the real logo arrives, the SVG is replaced and the renders are regenerated. More in `branding/README.md`.

`mkosi.postinst.chroot` is what copies the GRUB theme and the menu into the ESP, because the signed grub does not read from the root filesystem.

---

## 6. Hardware detection

`zient-hwd` reads:

- **DMI**: the model itself (`product_name`, `board_name`, `sys_vendor`, `chassis_type`), not the chipset.
- **PCI**: every device as vendor:device plus the class. The class is the difference between "there is an Intel chip" and "there is an Intel graphics card".
- **USB**, **CPU flags**, **kernel**, and **Secure Boot state**.

It produces a stable `device_id` (16 hex characters) from the model and the device IDs, not from the driver or the kernel. The same laptop keeps the same id after a kernel update.

Then it matches `devices.json`:

```json
{"id": "nvidia", "priority": 80, "profile": "nvidia",
 "match": {"pci": [{"vendor": "10de", "class": "03"}]}}
```

A rule fires when every key in `match` is satisfied. Within one key the list is OR, between keys it is AND. That is what makes "a laptop with NVIDIA" two rules that add up, not one rule with a compound condition.

The resulting plan separates two things:

- `kernel_cmdline`: actually applied.
- `suggested_cmdline`: only stated. For example `mem_sleep_default=deep` is suggested, not applied, because on 2024-and-later machines s2idle may be the right answer and deep breaks resume.

To add a machine: one line in `devices.json` and one test in `tests/test_hwd.py`. No code changes.

---

## 7. The Wine engine

The idea of a recipe is not "Wine settings"; it is a complete description of one program:

```
schema (JSON Schema 2020-12) -> recipes/*.json -> zient-wine
```

The commands:

```sh
zient-wine list
zient-wine show office-2016
zient-wine check office-2016     # what will stop it working here
zient-wine plan office-2016      # the commands verbatim, without running them
zient-wine install office-2016 --yes
zient-wine run office-2016
zient-wine doctor
```

The runner refuses to install if:

- the recipe is `draft` or `broken`,
- there is no `sha256` for the installer,
- the installer is licensed and not present in `--source-dir`,
- the runtime has `command: null`,
- the Wine version is lower than required,
- the checksum does not match (this is not bypassed with `--allow-unverified`, because it means the file is not the one the recipe is talking about).

The three recipes that exist:

| Recipe | Runtime | State | Note |
|---|---|---|---|
| `game-elden-ring` | Proton (Steam) | testing | appid 1245620 confirmed from the Steam API. The anti-cheat runs through the Steam runtime. |
| `office-2016` | Wine 11 | draft | Office 2016 is the last Office that installs on Wine. 2019 and 2021 are Click-to-Run and do not install. |
| `adobe-photoshop-2021` | Neutron | draft | Neutron owns the prefix and the patches. We own the download and the button. |

`runtimes.json` is where the runtime changes without touching 100 recipes. `neutron` has `command: null` on purpose: I do not know its CLI, and I will not guess it.

---

## 8. First boot

`zient-firstboot.service` runs once, before any login:

1. It runs `zient-hwd` and saves the fingerprint to `/var/lib/zient/hardware.json`.
2. It turns the profiles into steps.
3. It executes: modules, kernel cmdline quirks, and driver packages.
4. It writes `/var/lib/zient/report.txt`, which is meant to be read by eye.
5. If the packages will not install (no network, say), it leaves a marker and enables `zient-firstboot-retry.timer` every 30 minutes. It does not leave a laptop without Wi-Fi sitting there silently.

`--dry-run` prints every step without touching anything, and that is what CI exercises.

---

## 9. Secure Boot

The whole chain is Canonical's, as decided:

```
shim (Microsoft-signed) -> grub (Canonical-signed) -> kernel (Canonical-signed)
```

In mkosi that means:

```ini
Bootloader=grub-signed
ShimBootloader=signed
UnifiedKernelImages=none
```

`UnifiedKernelImages=none` is not a small detail: with `auto`, mkosi builds a UKI itself, that UKI is unsigned, and the signed shim rejects it. So we use Type 1 entries: Canonical's signed vmlinuz plus initrd, loaded by grub.

What breaks this chain: any out-of-tree module (NVIDIA, Broadcom). That needs MOK enrollment, which means one blue screen and a password. `devices.json` says so plainly in those profiles' notes, and `zient-firstboot` records a module that failed to load instead of leaving it silent.

---

## 10. What is verified and what is not

Verified:

- mkosi 27.1 reads every setting; `mkosi summary` is clean, with no warnings.
- Every package name really exists in Ubuntu 26.04 amd64 (75317 packages; their index was read).
- Versions: `gnome-shell` 50.1, `linux-generic` 7.0.0-14.14, `calamares` 3.3.14, `wine64` 10.0, `steam-installer` 1.0.0.85.
- The three recipes validate against the JSON Schema (draft 2020-12).
- The runner installs a complete recipe against a fake wine and winetricks: prefix, overrides, installer args, `.desktop` launcher.
- `zient-hwd` ran on a real machine and produced a fingerprint and a plan.
- Branding: the images were rendered and inspected, and the YAML, INI and plymouth script were checked.
- The repo key script ran start to finish with a real gpg: it produced a key, exported the keyring, and refused to make a second one.
- `zient-repo-sync` produces the mirror, the snapshot and the publish correctly in a dry run.
- `zient-rollback` and `zient-snapshot` ran against a fake snapshots directory: list, use, normal, and a name that does not exist.
- `zientupdate.py` reads a real `apt-get -s dist-upgrade` (a fixture) and produces the size, the time and the list of what will be installed.
- All 17 ArtCraft apps: the release asset exists on GitHub, the sha256 in the catalog matches the published digest, and the flatpakref resolves to `ai.storyteller.<name>` on the `stable` branch.
- A real AppImage was downloaded (AniCraft, 32 MB), the sha256 matched, and `zientfiles.inspect_appimage` reported `appimage` and `amd64` with nothing blocking.

Not verified:

- **The full build.** The reason and the details are in `docs/verification.md`.
- That the image boots on a real machine, or that Secure Boot accepts it.
- That the plymouth screen or the GRUB menu display correctly.
- That Calamares reads the branding (needs a complete installer).
- That the snapshot is actually taken on btrfs, and that GRUB boots from a snapshot. Both need a real install.
- That the update runs start to finish on a running system.
- That any ArtCraft app opens on Zient. None of them was run here.
- That `flatpak install` from the OCI remote succeeds from inside the image.

---

## 11. File handler

Double click a file, and there is no terminal at any step. The MIME types are bound in `io.zient.Files.desktop` and `mimeapps.list`, and the window (`zient-files-gui`) calls `zientfiles.py`, which holds every decision.

| Type | What happens |
|---|---|
| `.deb` | Reads `control` from the archive and shows the name, version, architecture, maintainer, size and dependencies, and says what is missing on this machine. Wrong architecture = refused. |
| `.exe` | Looks for a recipe by matching the installer's filename. No recipe = refused, because a random install puts files in a prefix nobody examined. |
| `.AppImage` | Confirms the `AI\x01/\x02` marker is present and the architecture fits, then runs it. |
| `.flatpakref` | Reads the ref, shows the app's name and where it comes from, and installs it with flatpak. |
| `.apk` | Reads the `lib/<abi>/` directories from the zip. If no ABI works on this machine, it refuses and gives the reason in one sentence. |

The APK has one important point: Android apps do not run on Linux by themselves; they need Waydroid. So the refusal is not only about architecture, it is also that Waydroid is not in the image. The message says both.

The commands also exist without the window: `zient-files inspect FILE` and `zient-files install FILE --yes`.

## 12. First-run wizard

Runs once per user (a marker in `~/.config/zient/firstrun.done`), and has three screens:

1. **Language**: only the languages the image actually carries a catalog for, English first.
2. **Network**: the connection state, a "check again" button, and if there is no network it says updates will wait instead of blocking you.
3. **Hardware**: the `zient-hwd` result in plain words. "Your NVIDIA card needs the proprietary driver, and that asks for one reboot with a password" instead of "support: partial".

## 13. Language and translation

Every string the user sees goes through gettext, and English is the source language:

| Domain | File | What is in it |
|---|---|---|
| `zient-hwd` | `usr/lib/zient/hwd/zient-hwd` | Fingerprint and plan output |
| `zient-firstboot` | `usr/lib/zient/firstboot/zient-firstboot` | First-boot report |
| `zient-wine` | `usr/lib/zient/wine/zient-wine` | Errors, messages and plan steps |
| `zient-files` | `usr/lib/zient/files/zientfiles.py` + `zient-files` | File handler: types, steps, errors |
| `zient-firstrun` | `usr/lib/zient/firstrun/zientfirstrun.py` + `zient-firstrun` | First-run wizard |
| `zient-update` | `usr/lib/zient/update/zient*.py` + `zient-update*` | Update, snapshots and rollback |
| `zient-store` | `usr/lib/zient/store/zientstore.py` + `zient-store` | Store: state, reasons, errors |

The Arabic catalog is complete: 575 messages across 14 domains, and the tests fail if a single message is empty or a `%s` is lost in translation.

What is **not** translated, on purpose: package names, file paths, shell commands (`$ ...`), and log lines. A translated error message carrying an untranslated file path is a message you cannot search for.

Adding a third language:

```sh
mkdir -p locale/de/LC_MESSAGES
cp locale/ar/LC_MESSAGES/zient-wine.po locale/de/LC_MESSAGES/zient-wine.po
# translate the msgstr entries, and change Language: in the header
make messages        # builds the .mo files without gettext installed
```

The `.mo` files land in `mkosi.extra/usr/share/locale/<lang>/LC_MESSAGES/` and ship in the image. A language with no catalog falls back to English; it does not come out empty.

Calamares runs on Qt, so its translation is `.ts`, not `.po`: `usr/share/calamares/branding/zient/lang/ar.ts`.

## 14. Building in CI

`.github/workflows/image.yml` runs on `ubuntu-latest`, and after it finishes a second job boots the image in QEMU.

What a runner actually provides, measured rather than assumed:

| | private repo | public repo |
|---|---|---|
| CPU / RAM | 2 / 8 GB | 4 / 16 GB |
| Disk | 75 GB | 150 GB |
| Available at the start | 14 to 16 GB | about 90 GB |

The docs assume only 14 GB. And `/mnt` is not a separate disk on standard runners (`/` and `/mnt` are on the same `/dev/root`), so the workflow measures `stat -c %d` for both and chooses, rather than assuming. It frees about 30 GB by deleting unused toolchains (Android SDK, .NET, Swift, Haskell, CodeQL) before building.

The build produces an uncompressed image, and verification catches:

- The full partition table.
- The contents of the ESP.
- `sbverify --list` on `BOOTX64.EFI` (shim), `grubx64.EFI` (grub) and the kernel: they must come out signed, and the workflow fails if the Secure Boot chain is incomplete.
- `grub.cfg` and the menu entry.
- `/usr/lib/os-release`, the themes and the Zient scripts from inside the root partition.

The boot job:

- Enables `/dev/kvm` with a udev rule (`99-kvm4all.rules`), because the runner's user is not in the `kvm` group. Without KVM it falls back to TCG and writes a warning, rather than failing silently.
- Boots with `console=ttyS0` and waits for a boot marker in the serial log.
- **The serial console is the evidence, not the image.** A screenshot is taken with a QMP screendump when that works, and uploaded when it was taken. When it was not taken, the workflow says so plainly instead of claiming it captured one.
- If the image never reaches a boot marker, the job fails and prints the last 80 lines of the serial log.

What CI does not establish: that Secure Boot accepts the image on real firmware. The job boots with OVMF without Secure Boot, and the signature check happens statically with `sbverify`. Together that is strong evidence, not the same thing.

## 15. Updates: our own repo, snapshots, and an update screen

Updating in Zient is not just `apt upgrade`. Three things sit on top of each other.

### The repo

`repo/` holds all the infra:

- `repo/aptly/aptly.conf` - the configuration. The pool is on `/srv/zient-repo`, the publish on `repo.zient.io`.
- `repo/policy/mirror-filter.txt` - the package names that move from Ubuntu into our repo (Wine 11, and anything Ubuntu will not deliver).
- `repo/scripts/zient-repo-key.sh` - makes the signing key. **The key itself is not in the repo and is never committed.** The script writes it to `/srv/zient-repo/keys`, exports `zient-archive-keyring.gpg`, and refuses to make a second one if it finds an existing key (so the fingerprint does not change on machines already installed).
- `repo/scripts/zient-repo-sync.sh` - mirror, snapshot, merge, publish. Takes `--gpg-key` and `--dry-run`. The publish is signed with `Release.gpg`, and there is no publish without a signature.
- `repo/systemd/zient-repo-sync.{service,timer}` - daily.

On the machine: `mkosi.extra/etc/apt/preferences.d/zient.pref` pins the priorities.

| Source | pin | What it means |
|---|---|---|
| `repo.zient.io` | 1000 | If we have the package, ours is what installs |
| Ubuntu | 500 | The default |
| `firefox*`, `linux-image-*`, `linux-headers-*` from Ubuntu | -1 | apt never takes them from Ubuntu, even at a higher version |

The `-1` on Firefox is not a detail: Ubuntu ships `1:1snap1-0ubuntu8` (epoch 1) as a transitional deb that sends you to the snap. Without that pin apt would prefer Ubuntu's deb over the real Mozilla build.

The repo is not enabled until the key is installed and `Release` verifies against it. `zient-repo-enable` checks both and refuses to close with exit 2 and a clear message when there is no key yet. The template `usr/share/zient/apt/zient.list` is not placed in `/etc/apt/sources.list.d` at build time, so the image works with no repo until it is enabled.

### Snapshots

`mkosi.repart/10-root.conf` is now `Format=btrfs`. And `etc/apt/apt.conf.d/80-zient-snapshot` hangs a snapshot on `DPkg::Pre-Invoke`:

```
DPkg::Pre-Invoke { "/usr/lib/zient/update/zient-snapshot --auto || exit 1"; };
```

`|| exit 1` is deliberate. If the snapshot fails, the whole package operation does not continue. An update with no way back is worse than no update.

- `zient-snapshot` makes a new subvolume named `zient-<timestamp>-<reason>`, keeps the last 5, and updates `/grub/snapshots.cfg`.
- `zient-rollback` lists them, and with `use <name>` or `--latest` it updates `/grub/grubenv` (`zient_default`) so the next boot starts from the snapshot, and `normal` restores the default.
- `mkosi.extra/usr/share/zient/boot/grub.cfg` reads `/grub/grubenv`, honours `zient_default`, and includes `snapshots.cfg` as a submenu.
- **Going back deletes nothing.** The current system stays on disk as it is. If the snapshot is not what you wanted, `zient-rollback normal` and you are back.

### The update screen

`io.zient.Update.desktop` - a GTK4/libadwaita window (`zient-update-gui`), and `zient-update` in the terminal for the same thing.

1. It reads `apt-get -s dist-upgrade` (simulated, changing nothing) and says: how many updates, the download size, the expected time.
2. It lists what will be installed, by name.
3. One button: "Install now". The snapshot is taken before it automatically, from the apt hook.
4. When it finishes: "Restart to finish updating" if anything needs a reboot.
5. If it fails: it says what failed and offers "Go back to before the update".

The expected time is an estimate from the size and the package count, not a promise. The window runs without `sudo` for display, and asks for authorisation only at install time.

What I am **not** sure of: that the btrfs snapshot works on the final image, and that GRUB boots from another subvolume. The code builds and the CLI runs, but real execution needs an install on a machine or a VM.

---

## 16. The store: everything that is not in the image

The image has GNOME, Firefox, Wine and the store. The store has 36 apps, each with a `catalog.json` entry that says how it installs and what state it is in.

### The routes, and why each one sits where it does

| Route | When | Why |
|---|---|---|
| Flatpak | Always first if the app has a Flatpak | Sandboxed, signed, and updates itself without touching the system |
| apt | Small GNOME tools, and the fallback when flatpak is missing | Desktop tools want to be part of the system, and they are small |
| AppImage | When flatpak is missing and the app has an AppImage | The sha256 is checked before running |
| deb | Last resort | Puts unmanaged files in `/usr` |

```sh
zient-store list                 # 36 apps, their state, and what is blocked
zient-store show steam           # what it does, what it needs, and where it goes
zient-store install steam        # Flatpak from Flathub
zient-store install gnome-calculator   # apt, with pkexec
zient-store defaults             # make the installer the default for images, SVG and PDF
zient-store sources              # which sources, and their signatures
zient-store doctor               # are flatpak, apt and xdg-mime present?
```

`--dry-run` on everything prints the commands instead of running them.

**What is verified on the install path:** the apt route was exercised start to finish against a real local repository with real apt and dpkg: the dependency resolved, the package installed, and the failure (a dependency that does not exist) came back as 100 with a clear message. The flatpak route was confirmed against a stub that answers the same commands, not against a real flatpak (there is no root here). The states the user sees when the download fails, when there is no space, and when a dependency is unsatisfied are all written and tested. Details in `docs/verification.md` section 10.

### The three sources

| Source | Type | Signature |
|---|---|---|
| `artcraft-oci` | Flatpak OCI (`oci+https://getartcraft.com`) | `ArtCraft Linux Release Signing Key`, `2B76 741B 414A AD6C D33E 6312 13A0 05C0 B9D7 C3ED` |
| `flathub` | Flatpak | `Flathub Repo Signing Key`, `6E5C 05D9 79C6 DAF9 3C08 1354 184D D4D9 07A7 CAE` (full key in the catalog) |
| `ubuntu` | apt | The Ubuntu 26.04 archive, signed with the Ubuntu keys in the image |

The ArtCraft apps also need Flathub as a runtime repo, because the OCI remote carries the apps but not the freedesktop runtime. The catalog does that automatically.

### ArtCraft: 17 apps, not one of them stable

| App | Version | State (their words) | Use |
|---|---|---|---|
| PhotoCraft | 0.24.6 | early alpha | Photo editing and layered PSD files |
| PdfCraft | 0.23.2 | early alpha | Read, merge, split and OCR PDFs |
| AniCraft | 0.3.0 | early alpha | 2D animation |
| FigCraft | 0.20.0 | early alpha | Interface design and prototyping |
| Craft Anything | 0.7.0 | early alpha | Explore code and build a copy of it |
| VectorCraft | 0.25.3 | in development | Vector drawing and SVG |
| FilmCraft | 0.21.1 | in development | Video editing |
| LightCraft | 0.22.0 | in development | Photo library and raw developer |
| EffectCraft | 0.26.0 | in development | Motion graphics and VFX |
| DesignCraft | 0.22.0 | in development | Page design and publishing |
| TextureCraft | 0.7.3 | in development | Painting textures on 3D |
| MaterialCraft | 0.5.0 | in development | Procedural materials with nodes |
| SoundCraft | 0.21.0 | in development | Audio recording and mixing |
| WordCraft | 0.21.0 | in development | Word processing |
| DeckCraft | 0.20.0 | in development | Presentations |
| CADCraft | 0.21.0 | in development | 2D technical drawing |
| GridCraft | 0.20.0 | in development | Spreadsheets |

### What was in the image and is now in the store

Calculator, Disks, System Monitor, Sushi, Archive Manager, Tweaks, Extension Manager, Passwords and Keys, Text Editor: all from the Ubuntu archive, via apt.

Also there: Steam (Flatpak from Flathub, and `steam-installer` + `gamemode` + `mangohud` as the apt alternative), LibreOffice, GIMP, Inkscape, Krita, Blender, OBS Studio, VLC, Thunderbird.

### Waydroid: blocked, and it says so

Waydroid is not in the Ubuntu 26.04 archive at all (the whole index was checked, 75317 packages). Waydroid's own instructions say it is in the official repositories from Debian 14 and Ubuntu 26.10, and any older release needs their repository, which has no `resolute`. So the store lists it, states the reason, and refuses to install (`exit 3`) instead of sending the user into a dead end.

### Default handlers

| Type | App |
|---|---|
| `image/png`, `image/jpeg`, `image/tiff`, `image/webp`, `image/gif`, `image/bmp`, PSD, XCF, KRA, EXR, HEIC | PhotoCraft |
| `image/svg+xml` | VectorCraft |
| `application/pdf` | PdfCraft |

The handlers switch at install time, not before. A default handler pointing at an app that is not installed means the image does not open at all, and that is worse than opening in Loupe.

### Compatibility state per app

`catalog.json` carries a `compat` block per app: `usable_for` (what it is good for), `gaps` (what is not ready, in their own words), `verified` (what I confirmed, with the date), `not_tested` (what is not confirmed). For example PhotoCraft: no AI, 15 tools missing, no plug-ins. FilmCraft: no camera RAW and no E-AC-3. LightCraft: some CR3 and NEF files fall back to the embedded JPEG. SoundCraft: pre-alpha, about 40% of the way there.

What we do not do: we do not take "how to install ArtCraft" instructions from sites that are not theirs (craftsuite.net, flatpark.org, craftingapps.org, artcraftwiki.com are not theirs). The source is getartcraft.com, github.com/storytold and flathub.org only.

**The cost:** installing all 17 as AppImages is 1.86 GB. Flatpak is less, because the runtime is shared.

---

## 17. Preview and keyboard shortcuts

### Preview

`zient-preview` opens images and PDFs, and really edits images. It is the default handler for images, SVG and PDF in the image, and when the store installs PhotoCraft, VectorCraft or PdfCraft they take over.

What it does to images: crop, rotate by any angle, flip, resize, annotate (highlight, frame, arrow, text note, signature from an image), convert between PNG/JPEG/WEBP/TIFF/BMP, and save a copy. Every edit is on a copy: the original file is never touched, and there is undo.

What it does to PDFs: page display, page rotation, page extraction, merging two files, and turning a page into an image. **What it does not do:** annotating the PDF itself. Annotation flattens the image, and the PDF text would stop being searchable, so we do not do it and do not claim we do.

```sh
zient-preview photo.jpg                    # the window
zient-preview info photo.jpg               # what this actually is
zient-preview crop photo.jpg out.png --box 10,10,400,300
zient-preview annotate photo.jpg out.png --highlight 10,10,400,60 --text "look here"
zient-preview sign photo.jpg out.png --signature sig.png --position bottom-right
zient-preview pdf-extract doc.pdf two.pdf --pages 2
```

**The menus:** File, Edit, View, Tools, Help, in the Windows order, with the shortcut next to each item, changing with the shortcut profile.

### Shortcuts

Two profiles in `/usr/share/zient/keys/profiles`, and Windows is the default:

| Action | Windows (default) | Mac |
|---|---|---|
| Desktop | `Super+D` | `Super+D` |
| Files | `Super+E` | `Super+E` |
| Lock | `Super+L` | `Super+L` |
| System Monitor | `Ctrl+Shift+Esc` | `Ctrl+Shift+Esc` |
| Run window | `Super+R` | `Super+R` |
| Snap windows | `Super+Left/Right/Up/Down` | Same |
| Copy/paste/cut/undo | `Ctrl+C/V/X/Z` | `Cmd+C/V/X/Z` |
| Switch apps, close | `Alt+Tab`, `Alt+F4` | `Alt+Tab`, `Alt+F4` |
| Screenshot | `Print` | `Print` |

```sh
zient-keys list              # the active profile
zient-keys show              # every shortcut
zient-keys use mac           # switch, and apply to dconf
zient-keys use mac --dry-run # see what will be written before it is written
```

The desktop takes its shortcuts from `/etc/dconf/db/local.d/00-zient-keys`, which is generated from the Windows profile, and a test confirms the file and the profile match. `Ctrl+Shift+Esc` calls `zient-system-monitor`, which opens System Monitor if it is installed or offers it from the store if it is not.

Our own apps read their shortcuts from the same place, so switching profile changes all of them at once. For apps that are not ours we do not try to install a menu bar: they have a shortcut, and the shortcut is written down in one place.

---

## 18. Search (Launcher)

`zient-launcher`: one field, results underneath. It searches apps and files, calculates, and converts units and currencies, all in the same field.

```sh
zient-launcher                              # the window
zient-launcher query "calculator"           # the same results in the terminal
zient-launcher query "12 km to miles"
zient-launcher query "2+2*3"
zient-launcher query "100 usd to egp"
zient-launcher rates update                 # exchange rates (needs internet)
```

### Arabic search

This is the reason we built a launcher instead of taking one off the shelf. The text is normalised before matching:

| What you type | What it matches |
|---|---|
| The word for "calculator" typed without its hamza | The same word written with it (hamza forms fold to bare alef) |
| The same word with taa marbuta in place of haa | The same result (taa marbuta folds to haa) |
| A name ending in alef maqsura typed with a final yaa | The same name (alef maqsura folds to yaa) |
| A word with its diacritics, or stretched with kashida | The bare word (diacritics and kashida are stripped) |
| A number typed in Arabic-Indic or Persian digits | The same number in Latin digits |

The result list is displayed right to left when the first strong character is Arabic, even when the window itself is English.

### Calculation and conversion

- **Calculation:** `2+2*3`, `(3+4)/2`, `2^10`, `sqrt(16)`. The engine parses the expression as a tree of numbers and operators, not `eval`, so nothing runs from text.
- **Units:** length, weight, volume, temperature, data, time, area, speed. `12 km to miles`, `72 f to c`, `1.5 gb to mb`, and the Arabic word for "to" works like `to`.
- **Currencies:** `100 usd to egp`. The rates are stored in `/var/lib/zient/rates.json` with their date, and the result states the date. If it is older than a week, it says so.

### Shortcuts

`Super+Space` opens the launcher. `Super` alone leaves the GNOME Overview as it is.

---

## 19. Notes and reminders

`zient-notes`: one local store, no account and no server. A note can become a reminder, and the reminder always keeps the note it came from.

```sh
zient-notes add "Shopping list" --body "milk and bread"
zient-notes list
zient-notes remind <id> --due +2h          # the note is now a reminder
zient-notes reminders                      # what is waiting
zient-notes due                            # what is due now
zient-notes note-of <reminder-id>          # which note this reminder came from
zient-notes done <reminder-id>
zient-notes search "shopping"
```

### Sync: files, not a cloud

```sh
zient-notes export notes.json              # take the file to the other machine
zient-notes import notes.json              # merge it there
zient-notes sync ~/Nextcloud/zient-notes   # or exchange bundles in a folder
```

Every record has a `uuid`, an `updated` and a `rev`. The merge happens per record: newest wins, then the higher `rev`, then the `uuid`, so any two machines reach the same result. A deletion becomes a tombstone, so what was deleted does not come back on the first sync from the other machine. The merge is idempotent: the same file twice changes nothing else.

**What is missing:** automatic sync, an account, and a server. Any of those would have been a promise we cannot test here.

### Arabic

The text is stored exactly as written, with its diacritics, and comes back as it was. Search normalises the way the launcher does (the same note is found whether the word is typed with or without the shadda, or with taa marbuta for haa), and the list and the editor render right to left when the first strong character is Arabic.

---

## 20. Backups: going back, in words anyone can read

`zient-backup` is an interface over the same snapshots the update path uses. The goal is that someone who does not know what a snapshot is can still put their machine back.

```sh
zient-backup list                          # the saved moments, in plain words
zient-backup show 20261213T091500Z-before-upgrade
zient-backup restore 20261213T091500Z-before-upgrade          # asks, does not act
zient-backup restore 20261213T091500Z-before-upgrade --yes    # acts
zient-backup save --reason "before I try something"
zient-backup undo --yes                    # take that back
```

What the user reads before anything happens:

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

The situation it is built for: you broke something an hour ago and you want this morning back. `list` says `today at 9:15 in the morning`, and `show` says which files changed since then, that the current state is kept as a safety copy, and that programs installed after that point will not be there.

**Going back is one confirmed action:** a safety copy of the current state, then grubenv points at the snapshot, then a restart. Nothing is deleted and nothing is written over, and there is no restart without `--reboot` or without the user pressing the button.

**What is not confirmed:** the changed-file count is based on modification times, not on `btrfs subvolume find-new`, and the text says so. And the rollback itself has not been tried on a real btrfs.

---

## 21. Screenshot and OCR

`zient-shot`: shoot, annotate, and read the text. `Print` opens a region selector, and the extracted text goes to the clipboard.

```sh
zient-shot region                  # select a region and save it
zient-shot grab --ocr --copy       # shoot, read the text, put it on the clipboard
zient-shot ocr shot.png --copy     # text from an image you already have
zient-shot annotate in.png out.png --box 10,10,200,80
```

### Arabic: the real numbers, measured here

Tesseract 4.1 with the Arabic model (tessdata_fast), on text drawn with Pango/Noto Sans Arabic (so joined letters, the way a screen shows them):

| Case | CER | Verdict |
|---|---|---|
| Short interface line, 12-24 px | 0.00 | Works |
| A full sentence (65 characters) | 0.00 | Works |
| Grey background and grey text (a screen look) | 0.00 | Works |
| Four consecutive lines | 0.00 | **The order is right**, line by line |
| Arabic-Indic digits in context | 0.25 | `80%` came back as `9680` |
| Punctuation | 0.07 | The Arabic comma comes back as a Latin `,` |
| **Arabic and Latin on the same line** | **0.35-1.10** | **Not reliable** |

The conclusion: pure Arabic on a clean screen reads correctly, and the reading order is sound. What fails is the mixed line (an Arabic Wi-Fi status label came back as `Wi-Fi Juco`), and digits glued to Arabic. That is why the tool warns when the output contains Arabic and Latin on the same line: "read it before you paste it". There is no warning when the Arabic is lost entirely, because then there is nothing to check.

The larger model (`tessdata_best`) was measured too: 0.159 against 0.212 on average across 8 cases, which is a little better and does not solve the mixed case. So the image ships the ordinary `tesseract-ocr-ara`.

---

## 22. Phone link

The transport is KDE Connect, because it exists and works. There is no Zient phone app and we do not say there is. What we add is a clean interface on top of it.

```sh
zient-phone status                 # who is connected, and whether the service runs
zient-phone devices                # paired, and in range
zient-phone pair "Pixel 7"
zient-phone send report.pdf        # picks the connected phone itself
zient-phone ring "Pixel 7"         # for when you lose it
zient-phone remote "Pixel 7"       # shows which plugins make the phone a remote
zient-phone notifications          # phone notifications on screen
```

What the phone needs: the KDE Connect app from F-Droid or Play, the same network, and pairing once.

### Arabic in notifications

This is the part that usually breaks: an Arabic notification in an English window comes out with the punctuation at the wrong end. Every notification takes its direction from the first strong character, and lines carry a direction mark (U+200F) so the order stays right. The tests cover: an Arabic notification (rtl), an English one (ltr), the mark present in Arabic and absent in English, and line breaking for a long display.

**What is missing:** automatic photo sync, sending SMS from the machine, and anything else that needs an app on the phone other than KDE Connect.

---

## 22b. Shortcuts: two complete profiles, and no shortcut that lies

`zient-keys show` prints every shortcut in the active profile, and `zient-keys check` fails if a shortcut collides with another in the same scope, or if a shortcut is written down as unavailable with no reason. Shortcuts the desktop cannot carry are written into `unavailable` in the profile file with their reason, and `show` lists them under "named but not available on this desktop" instead of hiding them.

---

## 23. Preflight: what will stop the build before you start

`tools/preflight.py` answers one question: if you built now, what would fail and why. Without building anything.

```sh
./tools/preflight.py                  # everything, with the network and the package index
./tools/preflight.py --offline        # no network, but the machine is still checked
./tools/preflight.py --repository-only  # the repo only, works anywhere
./tools/preflight.py --json
```

What it checks in the repo: every config file something refers to exists, every Zient command exists and is executable, every `.desktop` passes `desktop-file-validate`, every unit passes `systemd-analyze verify`, the gschema override compiles with `glib-compile-schemas --strict`, every Python file compiles, and the grub.cfg opens grubenv and snapshots.

And on the machine: mkosi 26 or newer, the ability to get root (or user namespaces), 40 GB free, the Debian and Ubuntu archive keyrings, and access to the Ubuntu archive and the Mozilla repo. Then it reads the real Ubuntu 26.04 index and confirms every package name in the lists exists (77 names today).

`tests/run.sh` runs the repo-only part every time, and CI runs all of it before the build.

### `tools/verify-repos.py`: signature chains are tried, not read

The preflight confirms the repo is coherent, but it does not prove apt will accept what we sign. That is what `tools/verify-repos.py` does, and it builds the thing and tries it instead of reading the configuration and assuming:

- **Mozilla, over the network:** fetches `InRelease`, verifies the signature with `gpgv` against the key we ship, confirms the fingerprint is the one written in `sources.list.d/mozilla.list`, then takes the hash from inside the signed file and verifies `Packages` with it, reads Firefox's version out of it, and compares it with Ubuntu's using `dpkg --compare-versions`. That comparison comes out in Ubuntu's favour (`1:1snap1-0ubuntu9.1` is greater than `160.0.1~build1`), which means the pin is what stops the snap, not version ordering.
- **Zient, locally:** makes a key with our own script (`repo/scripts/zient-repo-key.sh`), builds a repo and signs it, confirms `gpgv` accepts it, and that a signature from another key is refused. Then it points **real apt** at that repo: `apt update` succeeds, then it edits `Packages` and apt refuses, and it signs `InRelease` with another key and apt refuses with `NO_PUBKEY`. A check that cannot fail proves nothing.
- **The pinning:** three local archives on loopback, one calling itself Ubuntu, one Zient and one Mozilla, with the real version numbers, and the real `/etc/apt/preferences.d` files applied. apt must choose the right archive and refuse what the preferences forbid.

All of this without root: apt runs against its own directory with `-o Dir=`, and the archives are served on loopback.

```sh
./tools/verify-repos.py            # everything, with the Mozilla chain over the network
./tools/verify-repos.py --offline  # the local part only
```

### `tests/test_postinst.py`: the post-install script runs against a fake root

`mkosi.postinst.chroot` reads `ZIENT_ROOT`, and when it is empty (as inside the image) it walks the absolute paths as they are. When a path is set, the same steps run against that tree. The test builds a tree containing everything `mkosi.extra` ships, runs the whole script, and confirms the theme reached the ESP, the 17 commands point at programs that exist, the first-boot units were enabled, and every file the script itself expects is present.

`systemctl`, `dconf`, `fc-cache` and `glib-compile-schemas` are replaced by stubs that record what they were asked to do. The rest - copies, links, the desktop rule - really runs.

**What came out of it, and it is a real bug:** apt takes the lowest pin across every source for the same version. So if the same version exists in our repo and in Ubuntu's, the second rule in `zient.pref` puts `-1` on Ubuntu's copy, and that version has no candidate at all: it installs from nowhere. That is why any package we republish takes `+zientN` at the end of the version, and this check catches the case if it happens again.

---

## 24. What to fix first

**Build the image itself once, on a real machine, and confirm it boots.**

Everything else in this repo rests on mkosi's assumptions, and the one assumption that holds up all the others is that the image comes out bootable. The steps:

1. On a machine with Ubuntu 26.04 and root: `sudo apt install mkosi && make image`.
2. `qemu-system-x86_64` with the image, and OVMF so Secure Boot is genuinely exercised.
3. If it boots: look inside `/efi` in the image; you should find `EFI/BOOT/BOOTX64.EFI` (shim), `EFI/BOOT/grubx64.EFI` (signed grub), `EFI/ubuntu/grub.cfg`, `grub/grub.cfg`, `grub/themes/zient/`.
4. If it does not boot: the first log is in `mkosi.output/`, and the most likely cause is mkosi not finding the signed grub, or the kernel not being signed the way it expects.

After that, in order: the installer (Calamares settings + modules), then the package repo and its key, then Wine 11, then the real hardware detection matrix.

---

## 25. Decisions still open

1. Zient's own codename (`VERSION_CODENAME` takes `resolute` for now).
2. The list of Canonical marks to remove: `ubuntu-pro-client`, `ubuntu-report`, Ubuntu's plymouth theme, and the icons. Canonical's IPRights Policy requires removal before any redistribution, and that list needs a clause-by-clause review.
3. `InitrdProfiles=plymouth` puts plymouth in the initrd, but the theme inside the initrd is still the stock one. The fix: `zient-plymouth-theme` as a .deb in `InitrdPackages`.
4. `update-grub` does not update the menu in the ESP.
5. Waydroid is not in the image, so Android apps are refused with a clear message. If it comes in, there has to be a decision about image size and battery performance. Changing the kernel cmdline after install needs a `zient-boot sync` tool that does not exist yet.

---

## 26. Licence position

This repo carries no licence file of its own yet. Until one is added, the code in it is all rights reserved, and that is the honest state rather than an oversight: the OS is built on Ubuntu 26.04, whose components keep their own licences and are not covered by anything we choose.

What ships from elsewhere is vendored with its licence text, and the list is short enough to check:

| Component | Licence | Where |
|---|---|---|
| WhiteSur GTK theme (vinceliuice) | GPL-3.0 | `mkosi.extra/usr/share/zient/vendor/whitesur/COPYING` |
| MacTahoe icon theme (vinceliuice) | GPL-3.0 | `mkosi.extra/usr/share/zient/vendor/mactahoe/COPYING`, `COPYING-icons` |
| Bootstrap Icons (the phone receiver) | MIT | `mkosi.extra/usr/share/zient/vendor/bootstrap-icons/LICENSE` |
| Phosphor Fill (interface symbols) | MIT | `tools/phosphor/LICENSE`, copied by `tools/phosphor_fill.py` |
| Blur My Shell (GNOME extension) | GPL-3.0 | `mkosi.extra/usr/share/gnome-shell/extensions/blur-my-shell@aunetx/LICENSE` |
| Colloid (pointer assets) | GPL-3.0 | `tools/colloid/LICENSE` |

The GPL-3.0 components carry their obligation with them: the sources travel in the image next to the licence text, and any icon or theme file we derive from them stays under GPL-3.0. That is recorded per file in `docs/icon-spec.md`, not just here.

Two things this repo deliberately does not ship: Apple's own assets, and Canonical's marks. No SF Pro, no Apple icon set, no Apple wallpapers; the type is Inter for Latin and IBM Plex Sans Arabic for Arabic. Canonical's marks are removed before redistribution, and the list of what still has to go is open decision 2 above.
