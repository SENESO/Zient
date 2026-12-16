# The installer

The installer is the first program a person uses, and the first time they see the
system. The standard it is judged by is one thing: **no technical question**. No
filesystem choice, no swap size, no bootloader, no packages.

## The screens, in order

| Screen | What it shows | What it asks |
| --- | --- | --- |
| Welcome | The system's name, the version, and the space and memory needed | Nothing |
| Language and region | Language, and the time zone on a map | One choice, and the default is what was detected |
| Keyboard | A US or Arabic layout, with a typing test | One choice, and it has a default |
| Disk | "Erase the disk and install" selected, with the other options there if the person looks for them | One choice |
| Account | Name, username, password | The details there is no substitute for |
| Summary | Everything that will happen, in order | Confirmation |
| Install | A progress bar, with no technical text | Nothing, and the cancel button disappears |
| Finish | "Done" and a restart button | Nothing |

## Where the sequence comes from

The sequence is built from Ubuntu 26.04's own sequence
(`calamares-settings-ubuntu-unity` 26.04.12), not written from memory, and what
has nothing to do with Zient was removed:

| What was removed | Why |
| --- | --- |
| `pkgselect` and `contextualprocess@pkgselect_*` | Choosing snap or deb. Zient does not ask |
| `automirror` | Picks an Ubuntu mirror by country |
| `packages` | Installs a list of packages by name |
| `shellprocess@rmcdrom` | Removes the install media |
| `shellprocess@logs` | Collects the installer's logs |
| `fixconkeys_*`, `add386arch`, `oemprep`, `fix-oem-uid`, `bug-LP#1829805`, `before_bootloader_kerncopy` | Fixes specific to Ubuntu's images |

**One important thing:** no Ubuntu package ships `/etc/calamares/settings.conf`, so
that file is entirely ours, and nobody is going to write it for us.

## The files

- `etc/calamares/settings.conf`: the module sequence. The first thing to run is
  `partition`, and the last thing before the summary is the unmount
  (`zient-umount`).
- `etc/calamares/modules/*.conf`: each module's configuration in the sequence.
- `usr/share/calamares/branding/zient/`: the logo, the icon, the background, the
  qss, and the Arabic translation.
- `tools/calamares-modules-base.txt`: 60 modules from the `calamares` package
  itself.
- `tools/calamares-modules-ubuntu.txt`: 2 more added by Ubuntu's settings package.
  Those 62 are everything that can legally be written into Zient's sequence.
- `tools/calamares-modules-debian-only.txt`: 6 modules that exist in Debian's
  settings package only, and are not in Zient's image. Writing one of them = a
  failure halfway through the install.

## What the tests catch

- Every module in the sequence exists in the 62. A module that does not exist =
  a failure in the person's face halfway through the install, which is the worst
  place to fail.
- None of the six Debian ones is written in the file.
- Any `instance` written as `module@id` in the sequence has to be defined in an
  `instances:` block, or it fails the same way.
- Every module in the sequence has a configuration file present.
- Every YAML file parses.
- The sequence includes no module that asks technical questions (`packages`,
  `netinstall`, `packagechooser`, `rawfs`, `zfs`, `shellprocess`).
- The disk opens on "erase the disk", `ext4`, and no swap.
- The account is created with no root password, and with a strong password only.
- The installer installs our boot screen (`plymouththeme: zient`).
- The qss colours are the dark-mode colours in the tokens, not an older copy of
  them.

## What is still missing, and it matters

**The installer has never run.** No disk was partitioned, no squashfs was
unpacked, and no bootloader was installed. What was confirmed is that the
configuration is sound and consistent, not that the install succeeds.

The things that have to be sorted on a build machine before a first real attempt:

1. `unpackfs.conf` assumes the layout of Ubuntu's live images:
   `/cdrom/casper/filesystem.squashfs`. That path comes from the live image work,
   and the two have to match.
2. `bootloader.conf` assumes GRUB on EFI. Machines on old BIOS are not covered.
3. There is no `show.qml`, so there is no slideshow during the install.
4. The modules that run inside a chroot (`bootloader`, `localecfg`, `networkcfg`)
   need their packages in the image, and that is confirmed on the build machine.

---

## The new requirement: Windows Setup capabilities, in a Mac shape

**The requirement (13 December 2026, from Eslam):** the installer does what Windows
Setup does, in a Mac shape:

- List the real disks with their size, model and kind (SSD or HDD), and every
  partition on them with its size, filesystem and flags.
- Delete a partition, create one, shrink an existing one, and format btrfs, ext4,
  ntfs or exfat.
- Handle GPT and EFI, install next to an existing Windows without breaking it, and
  add itself to the boot menu.
- Three paths: erase the whole disk, install alongside what is there, or manual.
- All of it with a Mac interface and feel, not a Windows-shaped wizard.

### Does Calamares carry it?

**Yes, as an engine.** What is already inside Calamares: `KPMcore` does
create/delete/resize and format (btrfs, ext4, ntfs, exfat), `ChoicePage` has four
ready paths (erase / alongside / replace / manual), the `bootloader` module runs
`grub-install` on EFI, and the `partition` module handles GPT. That is the same
answer every distribution solves this problem with.

**No, as an interface.** Its interface is Qt Widgets with visible partitioning
vocabulary (`ChoicePage`, partition names, "resize", "mount point"). "A Mac shape"
means screens we wrote. Calamares supports QML in the slideshow and in some
modules, so the realistic route is: **Calamares stays the engine, we write the four
screens in QML, and we use Calamares's modules without its interface.**

### The cost, plainly [J]

| Item | Estimate | Why |
|---|---|---|
| Four QML screens (language/keyboard, disk, user, done) + RTL | about a week | They have to be written from scratch, with nothing reusable from Calamares |
| A Python module for the checks before any destructive operation | 3-4 days | This is what prevents the disaster, and Calamares does not have it |
| KPMcore integration without its interface | a week | We have to wrap around its interface or use the partition module as an API |
| NTFS shrink + preserving a Windows boot | a week to two weeks + testing on real machines | The most dangerous thing in the whole product |
| Testing on real machines and disks | ongoing | There is no substitute for it |

**The alternative: our own installer entirely (GTK4).** Three to four times the
cost, because KPMcore is a Qt/C++ library with no Python binding, which means
rewriting the disk layer on `udisks2` + `sgdisk` + `mkfs` + `ntfsresize` by hand.
That is exactly the place we do not want to get wrong. **Recommendation: Calamares
as the engine + our own QML screens.**

### Two things that have to be said before implementing

1. **Secure Boot:** decision 3 (Canonical's signed chain) covers the build, not the
   installer. The installer has to confirm it installs the signed grub itself, not
   a copy it writes, or the machine will not boot on hardware with SB on.
2. **NTFS shrink:** this is the operation that breaks Windows. The rule: **refuse,
   do not guess.** Before any `ntfsresize`: check the dirty flag, the hibernation
   file, BitLocker, and `ntfsresize --no-action` to confirm the shrink is possible
   at the requested size, and read `bcdedit`/`os-prober` to confirm Windows will
   still boot. Any check that does not pass = that path is closed, and the user
   gets the other two.

### The order

Deferred until the image boots, and after the store. Not one line of installer code
before that.
