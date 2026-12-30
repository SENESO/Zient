#!/usr/bin/env bash
# Build Zient's Wine from the pinned tarball plus the patch queue in patches/.
#
#   build.sh --tarball FILE --workdir DIR --stage DIR [--jobs N]
#
# Nothing here touches the network. The workflow fetches the tarball and the
# signed manifest; this script refuses a tarball whose hash is not the one in
# version.mk, so a build cannot silently become a different Wine.
#
# Output: DIR/src/wine-<version>/ (patched tree), DIR/patches-applied.txt,
# DIR/configure.log, DIR/build.log, and STAGE/ from `make install DESTDIR`.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# version.mk is a list of VAR=value lines, so bash can read it too.
. "$here/version.mk"

tarball=""
workdir=""
stage=""
jobs=$(nproc 2>/dev/null || echo 2)
while [ $# -gt 0 ]; do
  case "$1" in
    --tarball) tarball=$2; shift 2 ;;
    --workdir) workdir=$2; shift 2 ;;
    --stage)   stage=$2;   shift 2 ;;
    --jobs)    jobs=$2;    shift 2 ;;
    *) echo "build.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$tarball" ] && [ -n "$workdir" ] && [ -n "$stage" ] \
  || { echo "build.sh: --tarball, --workdir and --stage are required" >&2; exit 2; }
[ -f "$tarball" ] || { echo "build.sh: no tarball at $tarball" >&2; exit 2; }

# Make every path absolute before anything uses it. DESTDIR is handed to
# `make -C "$tree"`, which resolves a relative one against the tree instead of
# against where this script was started: run 5 built all of Wine and then
# installed it into work/build/src/wine-11.0/work/stage.
abs() { case "$1" in /*) printf '%s' "$1" ;; *) printf '%s/%s' "$PWD" "$1" ;; esac; }
tarball=$(abs "$tarball")
workdir=$(abs "$workdir")
stage=$(abs "$stage")

if [ "$(dpkg --print-architecture)" != amd64 ]; then
  echo "build.sh: this package is built for amd64; the arch list below is i386,x86_64" >&2
  exit 2
fi

echo "== checksum"
got=$(sha256sum "$tarball" | cut -d' ' -f1)
if [ "$got" != "$WINE_SHA256" ]; then
  echo "build.sh: $tarball has sha256 $got, version.mk says $WINE_SHA256" >&2
  exit 1
fi
got512=$(sha512sum "$tarball" | cut -d' ' -f1)
if [ "$got512" != "$WINE_SHA512" ]; then
  echo "build.sh: $tarball has sha512 $got512, version.mk says $WINE_SHA512" >&2
  exit 1
fi
echo "   sha256 and sha512 match version.mk"

echo "== unpack"
rm -rf "$workdir/src"
mkdir -p "$workdir/src"
tar -xf "$tarball" -C "$workdir/src"
tree="$workdir/src/wine-$WINE_VERSION"
[ -d "$tree" ] || { echo "build.sh: the tarball did not contain wine-$WINE_VERSION" >&2; exit 1; }

echo "== patches"
: > "$workdir/patches-applied.txt"
shopt -s nullglob
patches=("$here"/patches/[0-9]*.patch)
shopt -u nullglob
if [ ${#patches[@]} -eq 0 ]; then
  echo "build.sh: the queue is empty, so this would be upstream's build and not ours" >&2
  exit 1
fi
for p in "${patches[@]}"; do
  name=$(basename "$p")
  # GNU patch, not git apply. Inside a git checkout, git apply skips paths that
  # the repository's ignore rules cover, and it says so on one line and exits 0.
  # The work directory used to live under work/build, which this repository's
  # .gitignore covers with "build", so every patch was reported as applied, none
  # of them reached the tree, and the build compiled upstream's sources. That is
  # the whole of the wineboot mystery from runs 5 to 9.
  if ! patch -p1 --batch --forward --directory="$tree" < "$p"; then
    echo "build.sh: $name does not apply to wine-$WINE_VERSION" >&2
    exit 1
  fi
  # And prove it. A patch that is listed as applied and absent from the tree is
  # the failure this line exists to make impossible: if the tree still accepts
  # the patch in a dry run, the change did not take.
  if patch -p1 --batch --forward --dry-run --directory="$tree" < "$p" > /dev/null 2>&1; then
    echo "build.sh: $name was reported applied and the tree still accepts it, so it did not take" >&2
    exit 1
  fi
  subject=$(sed -n 's/^Subject: \[PATCH[^]]*\] //p' "$p" | sed -n '1,1p')
  printf '%s  %s\n' "$name" "$subject" >> "$workdir/patches-applied.txt"
  echo "   applied $name: $subject"
done

echo "== configure"
# Reproducible builds: the same source has to produce the same bytes, or a
# differing digest cannot be read as a differing change. The compiled Windows
# modules carry the build's clock in their PE headers, which is what made two
# builds of one tree disagree (apt-repo run 55, i386-windows/acledit.dll and the
# rest of the tree). SOURCE_DATE_EPOCH is the standard way to say "this is the
# time"; mingw's ld uses it for the PE header, and anything using __DATE__ or
# __TIME__ gets it too. The value is the commit's own time, so the same commit
# always gives the same number - the same value package.sh pins the tree to.
# The value comes from the repository's commit, the same expression package.sh
# uses, so the build and the package agree on one number. The Wine tree itself is
# an unpacked tarball with patches applied, not a git checkout, so asking it would
# always fall through to the fallback.
# The source's own date, from version.mk, so a rebuild at a later commit still
# produces the same bytes: our commit time is not part of the Wine source, and an
# epoch taken from it would make every rebuild differ and the publish refuse.
export SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH:-${WINE_RELEASE_EPOCH:-1768262400}}
echo "   SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH (Wine $WINE_VERSION's release date, from version.mk)"

# The epoch alone does not reach the Windows side: runs 39 (266090d,
# 54839093...3e40) and 41 (f1fc172, 8936b80c...2fc8) built the same source with
# the same epoch one commit apart and produced different packages. The field
# that carries a clock is the PE header's TimeDateStamp, and only the linker
# writes it. The runner is noble, whose binutils-mingw-w64 is 2.41.90.20240122,
# and 2.41's documentation for --insert-timestamp offers no SOURCE_DATE_EPOCH at
# all - later releases do - so on this image the header gets the time of the
# link and nothing tells it otherwise.
#
# --no-insert-timestamp has been in ld since 2.25 and writes a zero timestamp
# instead of the time of the link, which is what a header should hold for a
# build that is supposed to repeat. It goes through CROSSLDFLAGS because that is
# what configure uses as the default for i386_LDFLAGS and x86_64_LDFLAGS, and
# makedep puts those on the link line of every Windows module.
#
# SOURCE_DATE_EPOCH stays: it is what gcc uses for __DATE__ and __TIME__, and
# nothing else in the tree reads the clock - widl sets `now` from time() and
# never uses it, and no .rc under dlls/ uses __DATE__ or __TIME__.
export CROSSLDFLAGS="${CROSSLDFLAGS:+$CROSSLDFLAGS }-Wl,--no-insert-timestamp"
echo "   CROSSLDFLAGS=$CROSSLDFLAGS (the PE header gets no link clock)"

if ! ( cd "$tree" && ./configure \
      --prefix="$ZIENT_WINE_PREFIX/$WINE_VERSION" \
      --libdir="$ZIENT_WINE_PREFIX/$WINE_VERSION/lib" \
      --enable-archs=i386,x86_64 \
      --with-mingw \
      --with-wayland \
      --without-oss \
      --disable-tests ) > "$workdir/configure.log" 2>&1; then
  echo "build.sh: configure failed; the last lines:" >&2
  tail -40 "$workdir/configure.log" >&2
  exit 1
fi
echo "   configure finished"

# A driver configure cannot find does not fail the build, it disappears from it.
# The first version of this check treated every notice as fatal and stopped a
# configure that had finished, over OpenCL, smart cards, USB and ISDN. So the
# list is explicit: these are the drivers the product is, and everything else is
# a note that goes in the log and no further.
drivers="the Wayland driver|the X11 driver|Vulkan won.t|Alsa won.t|Pulse won.t|OpenGL and Direct3D"
notices=$(grep "won't be supported\|won't support" "$workdir/configure.log" || true)
if [ -n "$notices" ]; then
  rest=$(printf '%s\n' "$notices" | grep -Ev "$drivers" || true)
  missing=$(printf '%s\n' "$notices" | grep -E "$drivers" || true)
  if [ -n "$rest" ]; then
    printf '%s\n' "$rest" | sed 's/^configure: /   note: /'
  fi
  if [ -n "$missing" ]; then
    echo "build.sh: configure dropped a driver the product needs:" >&2
    printf '%s\n' "$missing" | sed 's/^/   /' >&2
    exit 1
  fi
fi

# Which compiler builds the Windows side is not a detail: the default is clang,
# and clang 18 crashed (exit 139) on dlls/krnl386.exe16 in run 4. Recording the
# choice here means the next log says which one was used without a second run.
echo "== the compiler that builds Windows modules"
grep -E "checking for .*(w64-mingw32|clang).*\.\.\." "$workdir/configure.log" | sed -n '1,4p' | sed 's/^/   /' || true

echo "== make -j$jobs"
if ! make -C "$tree" -j"$jobs" > "$workdir/build.log" 2>&1; then
  # The first error is the one worth reading; the last lines are usually the
  # make job that gave up waiting for it. Both go to stdout, because that is
  # what the workflow publishes.
  echo "build.sh: make failed. The first errors in the log:" >&2
  grep -m5 -E "error:|Error [0-9]+$" "$workdir/build.log" | sed -n '1,10p' >&2 || true
  echo "build.sh: the last lines:" >&2
  tail -40 "$workdir/build.log" >&2
  exit 1
fi
echo "   make finished, $(grep -c '' "$workdir/build.log") lines of log"

echo "== the clock in the Windows modules"
# What the modules carry, not what the build was told. A header holding 0 is a
# header with no clock in it; a header holding the time of the link is a header
# that will differ in the next build; a header holding the epoch is a linker that
# took the variable. acledit.dll is the module the publish compared first
# (apt-repo run 59), and it is one module read, not a scan of 1597.
pe_timestamp() {
  # A PE file's COFF header starts at the offset its DOS header holds at 0x3c,
  # and the first field after the "PE\0\0" signature there is a 4-byte
  # timestamp, so the timestamp sits at that offset plus 8. od reads it in host
  # byte order, which is little-endian on the only architecture this script
  # builds on, refused above.
  local file=$1 lfanew ts
  lfanew=$(od -An -tu4 -j60 -N4 "$file" 2>/dev/null | tr -d ' \n') || return 0
  [ -n "$lfanew" ] || return 0
  ts=$(od -An -tu4 -j$((lfanew + 8)) -N4 "$file" 2>/dev/null | tr -d ' \n') || return 0
  printf '%s' "$ts"
}
seen=0
zeros=0
epochs=0
clocked=""
for arch in i386 x86_64; do
  dll="$tree/dlls/acledit/$arch-windows/acledit.dll"
  [ -f "$dll" ] || { echo "   $arch-windows/acledit.dll: not built"; continue; }
  ts=$(pe_timestamp "$dll")
  case "$ts" in
    ''|*[!0-9]*)
      echo "   $arch-windows/acledit.dll: no readable timestamp"
      clocked="$clocked $arch"
      continue ;;
  esac
  seen=$((seen + 1))
  printf '   %s-windows/acledit.dll: PE timestamp %s (%s)\n' "$arch" "$ts" \
    "$(date -u -d "@$ts" '+%Y-%m-%dT%H:%M:%SZ' 2>/dev/null || echo 'not a date')"
  if [ "$ts" -eq 0 ]; then zeros=$((zeros + 1))
  elif [ "$ts" -eq "$SOURCE_DATE_EPOCH" ]; then epochs=$((epochs + 1))
  else clocked="$clocked $arch"; fi
done
if [ "$seen" -eq 0 ]; then
  echo "build.sh: no PE header could be read, so this build says nothing about the clock" >&2
elif [ -n "$clocked" ]; then
  echo "build.sh: the PE header still carries a clock for$clocked, and it is neither 0 nor" >&2
  echo "build.sh: SOURCE_DATE_EPOCH ($SOURCE_DATE_EPOCH), so the flag did not reach the" >&2
  echo "build.sh: linker and two builds of this source will differ again. Not stopping on" >&2
  echo "build.sh: it: a red run produces no digest, and the digests are what the pair compares." >&2
elif [ "$zeros" -eq "$seen" ]; then
  echo "   no link clock in the headers: every one read is 0"
elif [ "$epochs" -eq "$seen" ]; then
  echo "   the headers carry SOURCE_DATE_EPOCH ($SOURCE_DATE_EPOCH), not the time of the link"
else
  echo "   headers read $seen: $zeros at 0, $epochs at SOURCE_DATE_EPOCH, the rest printed above"
fi

echo "== the section table of a Windows module"
# The header timestamp is zero and two builds of the same source still differ -
# 1597 modules at the same size and the same mode, everything else identical - so
# what moves is a fixed-width field inside the modules, not a length and not a
# path. The section table says where it lives, and a linker build id is the shape
# that fits: a hash of fixed width, different in every build, changing nothing
# else about the file.
#
# So print the table for acledit.dll on both architectures, and the bytes of a
# .buildid section when the linker made one. This reads and changes nothing about
# how anything is produced: whether the section is there decides which fix is the
# right one, and the two fixes are different changes.
for arch in i386 x86_64; do
  dll="$tree/dlls/acledit/$arch-windows/acledit.dll"
  [ -f "$dll" ] || { echo "   $arch-windows/acledit.dll: not built"; continue; }
  case "$arch" in
    i386)   objdump=i686-w64-mingw32-objdump ;;
    x86_64) objdump=x86_64-w64-mingw32-objdump ;;
  esac
  if ! command -v "$objdump" > /dev/null 2>&1; then
    echo "   $arch-windows/acledit.dll: no $objdump on this machine, so no section table"
    continue
  fi
  echo "   $arch-windows/acledit.dll"
  # The table is read once into a variable and matched with case, not piped into
  # grep -q: under `set -euo pipefail` a grep that exits on its first match leaves
  # objdump killed by SIGPIPE and the pipeline returning 141, so the section test
  # would answer "no" on the runs where the section is there - the one direction
  # that would rule the build id out wrongly. This is the same shape as the pipe
  # into head that cost two runs earlier.
  table=$("$objdump" -h "$dll" 2>/dev/null || true)
  printf '%s\n' "$table" | sed 's/^/     /'
  # The section table cannot see the two fixed-width clock fields that are not the
  # header: the export directory's own TimeDateStamp, which ld fills from the same
  # value as the header, and each debug directory entry's TimeDateStamp, which is a
  # field of its own that --no-insert-timestamp does not touch and which is in
  # every module built with -g - that is, all of them. objdump -p prints both, and
  # whether a REPRO entry is there, so one line tells the three remaining
  # candidates apart in a single run instead of three.
  "$objdump" -p "$dll" 2>/dev/null | sed -n '/The Data Directory/,$p' | sed 's/^/     /'
  # Run 48 printed "Time/Date stamp 3b71b319" for this field, which is 997307161,
  # 2001-08-10 - so whatever writes the export directory's timestamp, it is not the
  # current time and zeroing it may be zeroing a value that was never moving. It
  # stays in the pass because it costs nothing and it is a clock field by
  # definition, but the number above is the evidence for that claim.
  case "$table" in
    *'.buildid'*)
      echo "     .buildid, byte for byte:"
      "$objdump" -s -j .buildid "$dll" 2>/dev/null | sed 's/^/     /' ;;
    *)
      echo "     no .buildid section in this module" ;;
  esac
done

echo "== install into the stage"
rm -rf "$stage"
make -C "$tree" install DESTDIR="$stage" >> "$workdir/build.log" 2>&1
winebin="$stage$ZIENT_WINE_PREFIX/$WINE_VERSION/bin/wine"
if [ ! -x "$winebin" ]; then
  echo "build.sh: nothing at $winebin after install. The stage holds:" >&2
  find "$stage" -maxdepth 5 -type d 2>/dev/null | sed -n '1,20p' >&2
  exit 1
fi
echo "   $("$winebin" --version 2>/dev/null || echo '(wine would not run in this environment)')"

echo "== the quiet patch is in the built program"
# Run 7 ran and its wineboot rejected --quiet. Run 9 ran the wine from the stage
# to ask, and that is not a fair test: the stage's wine looks for its builtins in
# the installed directory, which does not exist until the package is installed,
# so whatever answered may not have been this build at all. The file itself is
# the fair test, in both encodings: Wine's PE programs can hold these strings as
# single-byte or as UTF-16, and a search in one encoding proves nothing about the
# other.
prog_mark="wait dialog"
found=0
for pe in "$stage$ZIENT_WINE_PREFIX/$WINE_VERSION"/lib/wine/*-windows/wineboot.exe; do
  [ -f "$pe" ] || continue
  ascii=$(strings "$pe" 2>/dev/null | grep -c "$prog_mark" || true)
  wide=$(strings -el "$pe" 2>/dev/null | grep -c "$prog_mark" || true)
  echo "   $(basename "$(dirname "$pe")")/wineboot.exe: $ascii single-byte, $wide UTF-16 matches"
  if [ "$ascii" -gt 0 ] || [ "$wide" -gt 0 ]; then found=$((found + 1)); fi
done
if [ "$found" -eq 0 ]; then
  echo "build.sh: the wineboot built here does not contain the --quiet option, so the queue did not reach the program" >&2
  exit 1
fi

echo "== what is actually in it"
# A missing development library does not fail a Wine build. It removes a driver
# and leaves a package that installs and then has no sound, no Vulkan or no
# Wayland. These files are the ones the product needs, so their absence is a
# failed build here rather than a surprise on someone's machine.
missing=""
for name in winewayland.so winevulkan.so winealsa.so winepulse.so winex11.so; do
  if ! find "$stage" -name "$name" -print -quit | grep -q .; then missing="$missing $name"; fi
done
for path in '*/i386-windows/ntdll.dll' '*/x86_64-windows/ntdll.dll'; do
  if ! find "$stage" -path "$path" -print -quit | grep -q .; then missing="$missing $path"; fi
done
if [ -n "$missing" ]; then
  echo "build.sh: the build produced no:$missing" >&2
  echo "build.sh: a missing development library drops a driver silently; see configure.log" >&2
  exit 1
fi
echo "   wayland, vulkan, alsa, pulse, x11 drivers present; 32-bit and 64-bit Windows modules present"
