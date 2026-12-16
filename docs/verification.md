# What I verified, how, and what I did not

Date: 13 December 2026. Environment: Ubuntu 22.04 container, no root, Python 3.10.

---

## What was actually done

### 1. mkosi configuration

```
$ PYTHONPATH=<mkosi v27.1 source> python3 -m mkosi summary
exit=0, no output on stderr
```

Result: `Release: resolute`, `Repositories: restricted universe multiverse`,
`Bootloader: grub-signed`, `ShimBootloader: signed`, `UnifiedKernelImages: none`,
`Initrd Profiles: plymouth`, `Image Version: 26.04.20261213` (from `mkosi.version`),
`Repart Directories: mkosi.repart`, `Checksum: yes`. No warning about an unknown
setting.

That means the syntax is right for 27.1, and it does not mean the build will
succeed.

### 2. Package names

I downloaded the real Ubuntu 26.04 indexes (main 1.8MB, restricted 188KB, universe
20MB, multiverse 352KB) and read 75317 package names. Every name in the three layers
was checked one by one. What came out missing, and was replaced:

| Old name | Replacement |
|---|---|
| `p7zip-full` | `7zip` |
| `policykit-1` | `pkexec` + `polkitd` |
| `steam` | `steam-installer` |
| `bcmwl-kernel-source` | `broadcom-sta-dkms` |
| `umu-launcher` | Not in Ubuntu at all |
| `bottles` | Not present (Flatpak only) |
| `fonts-noto-arabic` | Arabic is in `fonts-noto-core` |

### 3. The recipes

```
$ python3 -c "jsonschema.Draft202012Validator.check_schema(schema)"
schema is valid draft 2020-12

$ zient-wine validate
adobe-photoshop-2021: ok
game-elden-ring: ok
office-2016: ok
```

`game-elden-ring` was confirmed against the Steam store API: appid 1245620, name
`ELDEN RING`, Windows only (no Linux build), 12 GB RAM, 60 GB of space.

### 4. The runner

`tests/test_wine.py` installs a complete recipe against a fake `wine` and a fake
`winetricks` (shell scripts that record the commands). What was confirmed:

- A prefix is made under `--prefix-root`.
- `wineboot -u`, `reg add ... Version`, `DllOverrides`, `winetricks -q corefonts`,
  the installer with its silent args, and the registry step all run in order.
- The `.desktop` launcher is written with `Exec=zient-wine run test-app`.
- A checksum mismatch is refused even with `--allow-unverified`.
- A `draft` recipe is refused.
- A runtime with `command: null` is refused in `plan` and in `install`.
- `plan` touches nothing on disk.

### 5. Hardware detection

Run on the machine the code was written on (a VM): it produced
`device id 58bf55c8d374a4fd`, `Cloud Hypervisor cloud-hypervisor`, no GPU, and the
`vm` plan with the `spice-vdagent` package. I confirmed that an Intel ethernet
device is not counted as a GPU (the class is the difference).

`tests/test_hwd.py` covers: an NVIDIA GPU, an Intel GPU, Intel ethernet, Broadcom
Wi-Fi against Broadcom storage, a laptop chassis, VM detection, the fallback, and
merging two profiles for a laptop with NVIDIA.

### 6. First boot

```
$ zient-firstboot --dry-run --root /tmp/fbtest/root --state-dir /tmp/fbtest/state
planned 1 actions: package:spice-vdagent
report written to /tmp/fbtest/state/report.txt
dry run: no marker written
```

### 7. Branding

The images were rendered with ImageMagick from the SVG and inspected by eye: the
logo (a dark square with a blue Z) and the wallpaper (a dark gradient with the
watermark logo at 10% opacity). The first render had a dark square visible around
the watermark, and it was fixed by making a copy of the mark with no background.

`tests/test_branding.py` confirms that every image named in `theme.txt` or
`zient.script` or `branding.desc` really exists, that `os-release` is consistent
with `lsb-release`, and that the gschema override parses.

### 8. Translation and Firefox

- The Arabic catalog was really exercised: `LANGUAGE=ar` produced Arabic output from
  `zient-hwd`, `zient-firstboot` and `zient-wine`, and `LANGUAGE=en` went back to
  English. Column widths in the reports are computed from the translated word's
  length, so they do not break.
- The `.mo` files are built by `tools/po2mo.py` (standard library only) and loaded
  with `gettext.translation` in the tests.
- A test prevents a translation that loses `%s` or changes `--installer`.
- Firefox: the repository, the key and the pin are in `mkosi.sandbox/` and
  `mkosi.extra/`, and `mkosi summary` is still clean after adding them.
- `firefox` in Ubuntu is `1:1snap1-0ubuntu8` (transitional to the snap), and Mozilla
  has `160.0.1~build1`. Without the pin, apt picks the snap.

### 9. File handler and first-run wizard

Confirmed without a desktop:

- `.deb`: a real ar archive was built in the test, and the control member was read
  (name, version, architecture, dependencies). An arm64 package on amd64 is refused.
  Missing dependencies are stated and do not block. Alternatives `a | b` are
  resolved correctly.
- `.apk`: a real zip with `lib/arm64-v8a/`, and the refusal names the ABI, the
  machine and Waydroid in the same message. An APK whose architecture matches the
  machine is not refused for its ABI.
- `.AppImage`: an ELF with the `AI\x02` marker is recognised, an ELF without the
  marker is refused, and a different architecture is refused.
- `.flatpakref`: an INI was built and the name and source were read.
- `.exe`: with no recipe it is refused, and with a recipe it routes to
  `zient-wine install`.
- A random file and a file that does not exist: refused with a clear message.
- First-run wizard: the languages, the network state (with a fake nmcli and a fake
  sysfs), and turning the hardware result into words. The NVIDIA message mentions
  the restart, and a virtual machine says it is virtual.

Not confirmed: the two windows themselves. GTK4 and libadwaita are not present here,
so the code was checked with `py_compile` only. That needs a real desktop.

### 10. CI

- The workflow parses as YAML, and the jobs and their dependencies are right.
- Every `run:` block was checked with `bash -n`, and the embedded QMP script with
  `compile()`.
- The flags the workflow uses were really tried on mkosi 27.1 with `mkosi summary`:
  - `--compress-output=no` gives `Compression: none`.
  - `--kernel-command-line=console=ttyS0 loglevel=5` adds to the existing command
    line.
  - **I found a problem**: the form `--kernel-command-line "value"` (with a space)
    is silently swallowed and not applied. If it had stayed like that, the serial
    log would have come out empty and the boot job would have failed with no clear
    reason. Fixed to the `=` form.
- The workflow has not run on GitHub yet, because there is no repo. Everything above
  was verified locally.

### 11. All the tests

```
$ ./tests/run.sh
111 tests, OK
```

---

## What was not done, and why

### The full build

It was really tried, and it stopped for reasons in the environment, not in the repo:

1. `mkosi build` first failed with `ToolsTree=none` (a value that does not exist;
   mkosi reads ToolsTree as a path).
2. With `ToolsTree=default` it failed because Debian's tools tree needs
   `debian-archive-keyring` on the host, and the file is not there
   (`/usr/share/keyrings/debian-archive-keyring.gpg` missing), with no root to
   install it.
3. With `ToolsTreeDistribution=ubuntu` + `ToolsTreeRelease=resolute` the build really
   started and downloaded the tools tree packages from the Ubuntu archive, but the
   session was killed because the container kills detached processes after every
   command, and there was not enough time for a full build inside one session.

Which means: **the image was not produced**. The basic assumption (that mkosi
produces a bootable image with the signed chain) is still an assumption.

### A partial build did succeed (after the first report was written)

After this report was written, a scaled-down build was made: `Format=directory`,
with `ubuntu-minimal` + `linux-generic` + `shim-signed` + `grub-efi-amd64-signed` +
`plymouth`, with `ToolsTreeDistribution=ubuntu`. The build reached its end and
produced a 3.1 GB tree, and the session killed it at the final normalize step, so no
`.raw` was produced.

What matters is that this was really confirmed:

```
efi/EFI/BOOT/BOOTX64.EFI     <- shim
efi/EFI/BOOT/grubx64.EFI     <- the signed grub
efi/EFI/BOOT/mmx64.efi       <- MokManager
efi/EFI/ubuntu/grub.cfg      <- redirect
efi/grub/grub.cfg            <- Type 1: linux /ubuntu/<kver>/vmlinuz + initrd
efi/grub/fonts/unicode.pf2
```

So the Secure Boot chain is laid out the way `mkosi.conf` writes it, and the Type 1
entries are generated with the signed kernel. What is still unconfirmed: that the
image boots, and that the full GNOME desktop builds.

### A suggested configuration for the first real build

On Ubuntu 26.04 with root:

```sh
sudo apt install mkosi
make image
```

And if the host is not Ubuntu, or the tools tree failed on the keyring, add to
`mkosi.conf`:

```ini
[Build]
ToolsTreePackages=debian-archive-keyring ubuntu-keyring
```

### Something fixed during verification

The Makefile wrote `mkosi -p live`, and `-p` in mkosi means `--package`, not
`--profile`, so it was adding a package named `live` instead of enabling the
profile. I confirmed that with `mkosi summary` (the profile was not loaded and
`calamares` was not in the list), fixed it to `--profile=live`, and confirmed that
`calamares` was then present.

### 7. The update path

Really exercised:

- `repo/scripts/zient-repo-key.sh` - ran start to finish with a real `gpg`: it made
  an ed25519 key, exported `zient-archive-keyring.gpg`, and printed the same
  fingerprint in both. Run a second time it refused to make a new key and exited 1.
- `repo/scripts/zient-repo-sync.sh --dry-run` - printed the same aptly order
  (mirror, snapshot, merge, publish) without touching anything, and refused to
  publish without `-gpg-key`.
- `zient-repo-enable` - on a machine with no keyring: exited 2, said `the Zient
  keyring is not installed yet`, and wrote no `/etc/apt/sources.list.d/zient.list`.
- `zient-snapshot` / `zient-rollback` - on a fake snapshots directory: an empty
  list, a list after two snapshots, `use --latest`, `use <name>`, `normal`, and a
  name that does not exist -> exit 2. The grubenv was written at exactly 1024 bytes
  the way GRUB expects.
- `zientupdate.py` - on a fixture of a real `apt-get -s dist-upgrade`: read the
  packages, computed the download size, estimated the time, and produced the right
  failure message for each kind of error.

Not tried, and needs a real install:

- That the `DPkg::Pre-Invoke` hook really makes a btrfs subvolume inside the image.
  The hook was confirmed to be in the right place with the right syntax, but there
  is no btrfs here.
- That GRUB boots from the snapshot. `snapshots.cfg` was generated from real
  `grub.cfg` lines from mkosi, but nothing was booted.
- That the aptly publish is readable from a machine with the key
  (`repo.zient.io` does not exist yet).
- That an update runs start to finish on a running system.

### 8. The store (ArtCraft)

Really exercised, from getartcraft.com and GitHub only:

- `https://getartcraft.com/artcraft-oci.flatpakrepo` - returned
  `application/x-flatpak-repo`, with `Url=oci+https://getartcraft.com`, a `GPGKey`
  for `ArtCraft Linux Release Signing Key` (fingerprint
  `2B76741B414AAD6CD33E631213A005C0B9D7C3ED`), and `SignatureLookaside`.
- The 17 `flatpakref` files (`/apps/<name>/<name>-oci.flatpakref`) all returned 200
  and all had `Name=ai.storyteller.<name>`, `Branch=stable`.
- GitHub API: the 17 repos exist under `storytold`, licence Apache-2.0 (and the
  READMEs say MIT OR Apache-2.0), and each one's latest release has `linux-x86_64`
  assets. The digests in the catalog are the published digests themselves.
- I downloaded `anicraft-0.3.0-linux-x86_64.AppImage` (32.4 MB): the local sha256 =
  `2f6ed01e0e4ffa17c5d771227836113e0323a806ee0a7d8be3530a000322c911` = the published
  digest. And `zientfiles.inspect_appimage` on it returned `kind=appimage`,
  `architecture=amd64`, `blocking=[]`.
- 181 tests pass, 39 of them for the store: the catalog matches the schema, the
  names and numbers and versions are consistent, the route changes with flatpak's
  presence, and the handler plan gives the right mime type to the installed app
  only.

Not tried:

- `flatpak remote-add` and `flatpak install` from the OCI remote. There is no
  flatpak in the build environment, and the catalog only builds the commands.
- That any app opens. Not one of them was run.
- That the OCI remote accepts an install without the Flathub runtime repo (the
  flatpakref itself says
  `RuntimeRepo=https://dl.flathub.org/repo/flathub.flatpakrepo`).

### 9. The small image

Really exercised:

- Every package name in the three lists was checked against the complete Ubuntu
  26.04 index (75317 names from main, restricted, universe and multiverse, dated 13
  December 2026).
- The versions in the catalog for apps that come from Ubuntu are taken from the same
  index, not from memory: `gnome-calculator 1:50.0-1ubuntu1`,
  `file-roller 44.6-3`, `steam-installer 1:1.0.0.85~ds-2build1`, and so on.
- `waydroid` is not in the index at all, which is the basis of the blocking
  decision.
- `thunderbird` in Ubuntu is `2:1snap1-0ubuntu5`, a transitional deb to the snap
  like Firefox, so the store lists it from Flathub only.
- 193 tests pass, 51 of them for the store.

Not tried:

- The package count after trimming. What I have is 67 names in the lists (79
  before), and the real difference in size needs a build.
- That the store installs from Flathub or from apt for real. Both need a running
  system.

### 10. The install path: real apt, a fake flatpak

**What really worked (apt):** I built 3 real packages with `dpkg-deb`
(`zient-test-lib`, `zient-test-app` depending on it, and `zient-test-broken`
depending on a package that does not exist), made a local repo from them with
`dpkg-scanpackages`, and `apt-get update` read it. Then
`zient-store install zient-test-app` ran `pkexec apt-get install --yes
zient-test-app`, and apt resolved the dependency itself and installed both into a
temporary root. The result: `/usr/share/zient-test-app/version` present, and
`dpkg status` says `Status: install ok installed` for both. `pkexec` was replaced by
a stub that does `exec "$@"`, and everything else was real: apt 2.4, dpkg 1.21, and
the repository.

**A dependency failure:** `zient-store install zient-test-broken` returned 100, and
printed apt's own message (`Depends: does-not-exist-anywhere but it is not
installable`) followed by one plain line: `apt-get returned 100` + `apt could not
satisfy the dependencies, so nothing was installed`. No file was installed.

**What worked against a stub (flatpak):** there is no flatpak in this environment
and it cannot be installed without root, so I wrote a stub that answers the same
argv (remote-add, install, list, remotes, uninstall) and prints the same output
shape. What was confirmed: the order (`remote-add` for the remote, then
`remote-add` for the runtime, then `install` with the app id), that default handlers
are set only after a successful install, and that a failed install prints flatpak's
own message + `flatpak stopped; the message above says why` and touches no handler.
**That is not evidence that real flatpak will do the same.**

**The AppImage:** a curl substitute was downloaded covering the cases: a clean
download (saved and made executable), a sha256 mismatch (the file is deleted, exit
3), a network failure (exit 6 + `the download could not reach the server`), and not
enough space (a `shutil.disk_usage` check before the download, exit 4, and no
download at all).

Not tried: real flatpak, an install on a running system, and real `pkexec` (polkit).

### 11. Preview and shortcuts

Really exercised, on real files:

- Images: I built PNGs and read the pixels after every operation. A 90 degree
  rotation swaps the dimensions, 180 leaves them, 45 widens the canvas. A crop
  returns the requested size, and a crop outside the image is refused and states the
  dimensions. Resizing preserves the aspect ratio, and a flip really moves the
  pixels.
- Annotations: a highlight colours the region and leaves the rest white, a frame
  draws the edge and leaves the text white, an arrow reaches its end, text is drawn
  in its place, and a signature lands in the five requested positions (the pixels
  were checked in every position).
- Saving: PNG comes back transparent, JPEG turns the transparent parts white, and
  every format of PNG/JPEG/WEBP/TIFF/BMP really gets written. HEIC is refused with a
  message saying to save as PNG or JPEG.
- PDF: I built a 3-page file with pypdf. The count is right, page ranges (1-3, 2,
  1,3) are read correctly, and a page that does not exist is refused. Extraction
  leaves one page, merging gives 6 pages, and rotation puts `/Rotate 90` on the
  first page only and leaves the second. Rendering a page to an image with
  `pdftoppm` worked.
- Shortcuts: the two profiles have the same actions, no shortcut repeats inside a
  profile, the Windows profile has every required shortcut, and the Mac one uses
  Command in applications. The dconf file shipped in the image matched
  `dconf_text("windows")` character for character. The five menus are present in the
  File/Edit/View/Tools/Help order, every item has a shortcut, and the XML generated
  from them is well formed.
- 259 tests pass.

Not tried:

- The window itself (GTK4 + libadwaita). There is no screen here, and the only
  possible test is that `zient-preview` tells the user to use the CLI instead of
  crashing when GTK is absent, and that does happen (exit 2 with a message).
- Applying the shortcuts on a real desktop with dconf. The file is generated
  correctly, but `dconf update` needs a running system.
- That `Super+E` and `Ctrl+Shift+Esc` really open things on GNOME. The file defines
  them, and trying it needs a desktop.

### 12. Search (Launcher)

Really exercised:

- Arabic search: real `.desktop` files with `Name[ar]`, and searching with the word
  written with the hamza, without it, with taa marbuta for haa, with a diacritic on
  it, as two words, and as the last word alone - all returned the same app. English
  search and the Arabic keyword worked too.
- Normalisation: hamza forms fold to the bare alef, alef maqsura folds to yaa, taa
  marbuta folds to haa, diacritics and kashida are stripped, and Arabic-Indic digits
  match ASCII ones.
- Direction: an Arabic word gives rtl, `Calculator` gives ltr, `123` gives ltr, and a
  mixed string whose first strong character is Latin gives ltr.
- Calculation: `2+2*3`=8, `(3+4)/2`=3.5, `2^10`=1024, `sqrt(16)`=4, Arabic-Indic
  digits `12+3`=15, and `7/0`, `2+`, `open('/etc/passwd')` all return None (they do
  not try to execute).
- Units: `12 km to miles`=7.456454, `72 f to c`=22.2222, `0 c to f`=32,
  `1.5 gb to mb`=1500, `5 km <the Arabic word for "to"> mi`, and `5 km to kg` is
  refused.
- Currencies: with fixture rates, `100 usd to egp` computed correctly, `$100 to EGP`
  was parsed, and a missing file says to run `rates update`. Rates older than a week
  are marked stale.
- 295 tests pass.

Not tried:

- The window (GTK4). There is no screen here; what was confirmed is that
  `zient-launcher` tells the user to use `query` instead of crashing when GTK is
  absent (exit 2).
- Fetching exchange rates from the internet. The code uses `api.frankfurter.app`,
  and the dry run prints the request, but the real fetch was not performed here.
- RTL display on a real screen. What was confirmed is that the direction is decided
  correctly for every string, and that the window sets the label's direction from it.

### 13. Notes and reminders

Really exercised on real SQLite databases:

- CRUD: add, read, an edit raises the `rev`, a delete hides the note and its
  reminders, and the list is ordered newest first.
- Arabic: the title and the body are stored and come back character for character,
  with diacritics preserved. Direction is rtl for an Arabic note and ltr for a Latin
  one. Searching with the word with and without the shadda, and with taa marbuta for
  haa, all found the same note, and searching inside the body worked.
- The link: a note became a reminder with the same title and its `note_uuid`, a
  reminder with no title takes the note's first line, and `note-of` returned the
  note.
- Times: `2026-12-14 09:00`, `2026-12-14`, `+2h`, `+30m` all converted correctly, and
  `next tuesday-ish` was refused with a message containing the text.
- Sync: a bundle from one machine to another moved the note and the reminder
  together; the same bundle twice reported `added 0` the second time; an edit on
  both machines - the newer won and both agreed after the exchange (tried in both
  directions); a deletion did not come back after the other machine synced; an edit
  older than the deletion stayed deleted; and a folder sync between two machines
  reached the same content.
- 327 tests pass.

Not tried:

- The window (GTK4). No screen; what was confirmed is that `zient-notes view` tells
  the user to use `list` instead of crashing (exit 2).
- Sync between two real machines on a network. What was tried is two copies on the
  same machine exchanging files, which is the same code.

### 14. The backup interface

Really exercised, with a real snapshots directory and a real grubenv:

- The words: `today at 9:15 in the morning`, `yesterday at 21:00 in the evening`,
  and a full date for anything older than a week. The reason is translated
  (`before-upgrade` -> before an update).
- The required case: a snapshot at 9:15 and a file changed at 10:30 ->
  `1 files in your folders changed`, the file by name, and a sentence saying the
  current state is kept as a safety copy.
- Honesty: the sentence saying the count comes from file times rather than a full
  comparison is in the output.
- Restoring without `--yes`: exited 3, printed the steps, wrote no grubenv and
  recorded no state.
- Restoring with `--yes`: called `zient-snapshot --auto --reason before-restore`,
  wrote grubenv at 1024 bytes containing `zient_default=<snapshot>`, recorded the
  last restore, and printed `systemctl reboot` without running it.
- `undo --yes` wrote the safety copy's name into grubenv. And `undo` with no earlier
  restore said `no restore to undo`.
- A name that is not a checkpoint was refused, and `doctor` says btrfs is not
  present here.
- 352 tests pass.

Not tried:

- Restoring on real btrfs, and booting from a snapshot. Both need a real install.
- The window (GTK4). No screen; what was confirmed is that `zient-backup view` tells
  the user to use `list` (exit 2).
- The file count is not exact by nature: it uses modification times, and the
  interface itself says so.

### 15. Screenshot and Arabic OCR

Really exercised. The Arabic text was drawn with Pango/Cairo in Noto Sans Arabic
(joined letters, the way a screen shows them), and read with tesseract 4.1 and the
ara model from tessdata_fast:

| Case | CER |
|---|---|
| A short line, sizes 12/14/16/20 | 0.00 (all four under 0.1) |
| A 65-character sentence | 0.00 |
| Background 0.94 and text 0.25 (a screen look) | 0.00 |
| 4 lines, reading order | Exactly right, line by line |
| A shopping list line with Arabic commas | 0.07 (the Arabic comma comes back Latin) |
| An Arabic battery label with a percentage | 0.25 (`80%` came back as `9680`) |
| A mixed Wi-Fi status line | 0.40 (`Wi-Fi` plus a mangled Arabic word) |
| A mixed "file saved" line | 0.35-0.71 |
| An Arabic date with slashes | 0.00 |
| Average across 8 cases (fast) | 0.212 |
| The same average (tessdata_best) | 0.159 |

What the code does: `zient-shot` picks the right command for each tool
(gnome-screenshot for the selection, grim for the region), annotates with the same
engine as Preview, reads with `ara+eng`, strips the invisible direction marks before
copying, and warns when a line contains Arabic and Latin together. The tests include
a case that fails if the mixed case ever becomes good (meaning the warning is no
longer needed).

Not tried:

- A real screenshot. There is no `gnome-screenshot`, `grim` or `wl-copy` here; the
  commands are built and printed in a dry run, and the clipboard was tried against a
  stub that reads stdin.
- OCR on a real screenshot with interface fonts and different sizes. What was
  measured is drawn text, which is the closest thing possible here.
- That Print in GNOME opens our tool. The dconf is generated and says so, and trying
  it needs a desktop.

### 16. Phone link

Really exercised:

- Parsing `kdeconnect-cli --list-devices` output: the format is taken from KDE's
  source (`- <name>: <id> (paired and reachable) via <addr>`), the three states
  (connected, paired but away, in range only) are read correctly, and lines that are
  not devices are ignored.
- Device choice: one connected -> chosen, none -> a message saying to open KDE
  Connect, two -> it refuses to guess and names them.
- The commands: `--pair`, `--share`, `--ping`, `--ring` in the form kdeconnect-cli
  accepts, and the plugin names (`share`, `notifications`, `mousepad`,
  `remotekeyboard`) taken from the plugin list in KDE's source.
- Notifications: Arabic -> rtl, English -> ltr, the direction mark present in Arabic
  only, and line breaking works.
- 401 tests pass.

Not tried:

- KDE Connect itself: it is not installed here, and there is no daemon, no DBus and
  no phone. What was tried is that the commands are built correctly and run against
  a stub that answers like the real thing.
- Real notification display over DBus (the code exists, and needs a running
  session).
- That the phone appears on the same network.

### 17. Preflight: the closest thing to a build without a build

I ran `tools/preflight.py` on the repo and the machine. The result:

| Check | Result |
|---|---|
| The config files exist | ok |
| Every Zient command exists and is executable (17 commands) | ok |
| `.desktop` with `desktop-file-validate` | ok |
| units with `systemd-analyze verify` | ok |
| `glib-compile-schemas --strict` on the override | ok |
| Every Python file compiles | ok |
| grub.cfg opens grubenv and snapshots.cfg | ok |
| Package names (77) in the Ubuntu 26.04 index | ok, 75317 names read |
| Access to the Ubuntu archive and the Mozilla repo | ok |
| mkosi 26+ | **Failed**: not installed here |
| The Debian keyrings | **Failed**: not present here |
| 40 GB of space | ok, 527 GB |
| `mkosi summary` on mkosi v27.1 | ok, no stderr |

The check found two real things while I was tuning it: `systemd-analyze` fails on
units that point at programs inside the image (which is not a problem, so the check
was adjusted), and Mozilla's Release path in the check was wrong (`dists/firefox`
instead of `dists/mozilla`), and both were corrected. The CI YAML was also failing
because of a `:` in a step name, and that was fixed.

**What still blocks the build here:** no mkosi, no Debian keyring, and no root. All
three are solved by two commands on an Ubuntu host, and they are printed in the
output itself.

### 18. Signature chains: Mozilla and Zient, and the pinning

`tools/verify-repos.py` does not read the configuration, it builds the state and
tries it. The result, over the real network and in local archives:

| Check | Result |
|---|---|
| Mozilla's key: one key, and its fingerprint is the one written down | ok, `35BAA0B33E9EB396F59CA838C0BA5CE6DC6315A3` |
| The key signs and is not expired | ok, capabilities `scSC` |
| The `InRelease` signature with `gpgv` against our key | ok, Good signature |
| The signer is the same key | ok |
| The hash of `main/binary-amd64/Packages` inside the signed file | ok, `1011908b...` |
| Firefox's version at Mozilla | `160.0.1~build1` |
| Firefox's version at Ubuntu | `1:1snap1-0ubuntu8` (resolute), `1:1snap1-0ubuntu9.1` (resolute-updates) |
| The comparison with `dpkg --compare-versions` | Ubuntu is greater, so the pin is what stops the snap |
| Zient's key from our own script | ok, 4096-bit RSA, signing only |
| The key script refuses to make a second key | ok |
| `InRelease` verifies with the exported key | ok |
| A signature from another key | refused, gpgv exit 2 |
| `apt update` on a repo we signed | ok, candidate `2.0+zient1` |
| `Packages` edited after signing | apt refused, exit 100 |
| `InRelease` signed with another key | apt refused, `NO_PUBKEY` |
| A keyring in `.asc` form in `signed-by` | apt accepted it |
| pinning: Firefox from Mozilla | `160.0.1~build1` |
| pinning: Zient packages from our repo | `2.0+zient1`, `2.10+zient1` |
| pinning: `wine` from Ubuntu | refused, `-1` means never |
| pinning: the same version in both archives | **no candidate at all** |
| pinning: without the preferences files | Ubuntu wins, so the pins are what is working |

**The bug the check found:** apt takes the lowest pin across every source for the
same version. So if the same version exists in our repo and in Ubuntu's,
`zient.pref` puts `-1` on Ubuntu's copy, and that version becomes uninstallable from
anywhere. The first rule in the file itself said "same version, same bits as
Canonical's", and that is exactly the case that breaks. The fix: any package we
republish takes `+zientN`, which is now written in `zient.pref` and in decision 4 in
`decisions.md`, and the check catches the case if it comes back.

**Something else fixed here:** CI was running the full preflight before installing
mkosi, which meant it would fail every time before building. There is now
`--repository-only`, which works anywhere, and the full check runs after mkosi is
installed and before the build.

**What was not tried:** a real `apt install` (downloading and unpacking a package
into a root). What was tried is `apt update` and the policy resolution, because dpkg
needs root. `dpkg-deb --build` worked, so the package itself is sound.

### 19. The post-install script: really run, against a fake root

`mkosi.postinst.chroot` is the only place where the image's promises are tied
together: the theme has to reach the ESP, the seventeen commands have to appear on
PATH and point at something that exists, and the first-boot units have to be
enabled. None of that is confirmed by reading the script, and the image itself was
never built.

So a third thing was done: the script now reads `ZIENT_ROOT` (like `DPKG_ROOT` in
Debian's scripts), and `tests/test_postinst.py` builds a directory shaped like the
image's filesystem (everything in `mkosi.extra`), points `ZIENT_ROOT` at it, and runs
the whole script.

| Check | Result |
|---|---|
| The script finishes with no WARNING | ok |
| `/etc/os-release` is a symlink to `../usr/lib/os-release` | ok |
| `grub.cfg` reached `/efi/grub/` byte for byte | ok |
| The theme reached the ESP with `background.png` | ok, size greater than zero |
| Every command on PATH points at a program that exists | ok, 17 commands |
| Every app in the image has a way to be launched | ok, on PATH or in a `.desktop` |
| `zient-firstboot.service` and `-retry.timer` were enabled | ok, with `--root=` |
| `set-default graphical.target` | ok |
| `dconf update` ran | ok |
| `update-desktop-database` built `mimeinfo.cache` | ok, with Preview.desktop in it |
| Every file in the script's own list is present in the tree | ok |
| A second run changes nothing | ok |

`systemctl`, `dconf`, `fc-cache` and `glib-compile-schemas` are stubs that record
what they were asked to do, because they cannot run against a tree that is not the
running system. Everything else really ran: the copies, the links, and
`update-desktop-database`.

**What the check found:** `zient-files-gui` exists and is not bound to anything on
PATH, which is right because it is called from `Exec=` in `io.zient.Files.desktop`,
so the check now accepts either. It also found that `__pycache__` was being written
inside `mkosi.extra` by the test runs, and mkosi copies `mkosi.extra` byte for byte,
which means it would have shipped to the user in every image. Fixed with
`PYTHONPYCACHEPREFIX` in `tests/run.sh`, and there is now a preflight check that
prevents any build junk from getting into `mkosi.extra`.

**What was not tried:** that systemd, dconf and fontconfig do the right thing inside
a real image. What was tried is what they were asked to do, which is the part this
repo decides.

### Other things that were not tried

- plymouth: there is no plymouth runtime in the environment. The `.script` is
  written to spec but I am not 100% sure of the syntax.
- The GRUB theme: no grub. The `theme.txt` is confirmed in shape, not in rendering.
- Calamares: `branding.desc` was read with PyYAML, but Calamares itself is not
  present.
- Boot on a real machine: no.

---

## State right now: the image has never been booted

Everything above was done on a machine with no root and no KVM, so the image was
never built and never booted. All the visual work (the theme, the glass, the states,
the wallpapers, the Arabic) was done on a GTK 4.6.9 rig, which proves the CSS parses
and rasterises, and does not prove that the shell loads the extension or that the
window looks like that on a running system.

The build moved to GitHub Actions (`.github/workflows/build-image.yml`, details in
`docs/building.md` section 5). Every run writes itself to the `ci-results` branch:

```sh
git fetch origin ci-results
git show origin/ci-results:STATUS.md
git show origin/ci-results:latest/report.md
```

**What the first successful run will confirm:** that the image builds on an ordinary
runner, that the disk was enough (and the real number is in the report), that the
shell loaded the blur extension, and that the four images came from a running
system rather than a rig.

**What will stay unconfirmed after that:** booting on real hardware, suspend and
resume, lock and unlock, installing from the installer onto a machine, and any
performance number. The images prove the look, not stability.

## How to redo what was done

```sh
./tests/run.sh                 # the tests + validate + shell syntax
mkosi summary                  # the mkosi configuration
zient-hwd --explain            # the fingerprint and the plan on your machine
zient-wine doctor              # the state of the Wine stack
```

To check the package names again after any change:

```sh
for c in main restricted universe multiverse; do
  curl -sO "http://archive.ubuntu.com/ubuntu/dists/resolute/$c/binary-amd64/Packages.gz"
  zcat "Packages.gz" | grep '^Package: ' | sed 's/^Package: //'
done | sort -u > /tmp/allpkgs.txt
grep -vxFf /tmp/allpkgs.txt <(grep -rh '^    ' mkosi.conf.d/*.conf | tr -d ' ')
```
