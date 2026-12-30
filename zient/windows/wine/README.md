# zient-wine

Zient's own build of Wine. One package, built in CI from one upstream release
plus a short patch queue, installed under `/opt/zient/wine/<version>`.

## Why this exists

Ubuntu's and Pop's Wine packages are built for a general distribution: they are
patched for the distribution's needs, they install into `/usr`, and they come
with whatever version the archive happens to carry. Zient needs three things
they cannot give: a version we choose and can move when we decide to, a build we
can put a test behind, and room for a second Windows runtime next to it (Proton,
for games) so the launcher can pick per program.

## The version

`version.mk` holds it: 11.0, the stable release of the 11 branch (2026-01-13),
with the tarball's sha256 and sha512. The workflow re-downloads the tarball,
checks both hashes, and verifies WineHQ's clearsigned `sha512sums.asc` against
Alexandre Julliard's key before anything is compiled. A build therefore cannot
quietly become a different Wine.

11.0 rather than 11.23 (the last 11.x snapshot, 2026-11-27) because a snapshot
is not a release and we ship to people who did not ask to be testers. 12.0 is at
rc3 (2026-12-18) and goes final in January; moving is four values in
`version.mk` and a re-run.

## When the bytes change, the version changes

`ZIENT_PACKAGE_REVISION` in `version.mk` is part of the package's version, and it
must be bumped in the same commit as anything that changes what the package
contains. apt never delivers different bytes under a version it has already
installed, so a change shipped under an old version reaches nobody; the publish
refuses it and prints the digest it has against the digest it was given.

One thing needs a bump: a change to what the package contains - the launcher,
`proton.json`, the compatibility schema, the wrapper, a patch, or the Wine
version itself.

The build's clock is not one of them. `SOURCE_DATE_EPOCH` is pinned to Wine
11.0's own release date in `version.mk`, and it is the time every step that reads
a clock gets, but it does not reach the Windows modules' PE headers: the linker
on this image takes no timestamp from it (binutils 2.41, whose
`--insert-timestamp` documentation has no such case), so the build passes
`--no-insert-timestamp` and every header holds zero. Moving the epoch changes no
file's contents, so the publish sees a rebuild - the same contents in different
bytes - and keeps the build it already has.

This has cost two builds already, once when the launcher gained features without
a bump and once when the epoch moved from a commit time to Wine's release date,
which changed the bytes then because the header still carried it.
Both times the refusal named the fix and the repository was never touched - but a
build is twenty-five minutes, so the rule is cheaper than the reminder.

Reproducibility is what makes the rule checkable: the same source must produce
the same digest, so a difference means a change rather than a clock. The test is
a build at one commit and a build at a later one that changes nothing the build
reads; if their digests differ, something in the build still carries a clock and
the differing files will name it. After `make`, the build reads the PE header
timestamp of `acledit.dll` for both architectures and says which of the three it
found - zero, the epoch, or the time of the link - because a header holding the
time of the link is a build that will not repeat, and a log that says so costs
one line instead of twenty-five minutes.

## The build flags, and why each

- `--enable-archs=i386,x86_64` builds 32-bit and 64-bit Windows code in one
  64-bit Wine (Wine's "new WoW64"). Installers and small programs are still
  mostly 32-bit, and this way they run without any 32-bit Linux libraries on the
  machine.
- `--with-wayland` because Zient's session is Wayland. Without it Wine falls
  back to XWayland, which is a second path to maintain and a worse one for
  scaling.
- `--without-oss` because the OSS sound API is dead and ALSA and PulseAudio are
  both present.
- `--disable-tests` because the regression suite is not shipped; it is run by
  hand when a patch is added, not in the package build.
- `--prefix=/opt/zient/wine/<version>` because more than one Windows runtime
  will live on the machine, and because nothing of ours belongs in `/usr`.
- `-Wl,--no-insert-timestamp` in `CROSSLDFLAGS`, so the Windows linker writes a
  zero into every PE header instead of the time of the link. It is not a
  configure flag, but it belongs in this list: without it the header carries the
  build's clock, and no two builds of one source agree.

## The patch queue

`patches/` holds the diffs, `patches/README.md` says what each one is for and
whether it is going upstream. The rule the whole workstream rests on: the fork
stays small, because every commit we carry that upstream does not is a place
where a game, an installer or an anti-cheat check can break in a way nobody else
will ever see.

So a patch is accepted only with a reason that comes from the product promise
and a test in `smoke.sh` or the workflow. `build.sh` refuses to build an empty
queue, which sounds odd until you notice what it prevents: a build that claims
to be ours and is really upstream's.

## Two things the launcher has to know

- **Create the prefix directory before asking for it.** When the directory does
  not exist, Wine's loader makes it itself and runs `wineboot --init` without
  `--quiet`, so the first-run dialog comes from the loader and not from our
  call. The launcher makes the directory, then runs `wineboot --init --quiet`,
  which is what `smoke.sh` proves.
- **The package is stripped.** Wine is built with `-g` and the debug information
  was most of a 231 MB package. It is removed in `package.sh` and kept, when a
  directory is given, as build symbols that are not shipped.

## What this package does not do yet

- No Windows runtimes. Wine asks for mono and gecko on its own the first time a
  program needs them, and that question must never reach a user. Those tarballs
  belong in this package or in the image.
- No launcher. `zient-wine` is the entry point the launcher will call; the
  double-click handler that decides between this and Proton does not exist yet.
- No fonts, no `winetricks`-style prefix defaults. Anything a program needs
  beyond a plain prefix is a decision for the launcher, not for the package.
- No Samba NetAPI. Wine's netapi support needs `libnetapi` development files,
  which noble does not package (Debian does), so the driver is absent and
  configure says so on every build. It matters for programs that browse a
  Windows domain or talk to a domain controller, which is a corporate case and
  not the consumer promise; a program that needs it fails at the network call,
  not at install. Getting it means building Samba's netapi here or moving the
  base, so it is written down rather than worked around.

## What is most likely to be wrong

The build environment, not the code. A Wine build is sensitive to which
development libraries the runner has: a missing one does not fail the build, it
silently drops a driver (no Wayland, no Vulkan, no sound) and the package still
looks fine. The first real failure was exactly this: Wine's Wayland check wants
`xkbregistry` as well as `xkbcommon`, the runner did not have it, and
`--with-wayland` turned that into a stopped configure. The dependency list now
carries it, and `build.sh` reads configure's own log and fails at the first
driver it says it cannot support, before the twenty-five minute build instead of
after it. `smoke.sh` catches the loud failures. The quiet ones will be found
by the first real program that asks for something the build left out, which is
why the compatibility database records the package hash with every run.

<!-- Reproducibility pair: this commit changes nothing the Wine build reads, so
     the package it produces must be byte-identical to the one from 266090d. That
     is the test that SOURCE_DATE_EPOCH works: same source, later commit, same
     digest. -->
