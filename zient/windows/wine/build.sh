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
