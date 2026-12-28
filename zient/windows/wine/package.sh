#!/usr/bin/env bash
# Turn the installed tree into zient-wine_<version>-zient1_<arch>.deb.
#
#   package.sh --stage DIR --out DIR
#
# The package installs into /opt/zient/wine/<version> and adds one file to
# /usr: the zient-wine wrapper. Nothing in /usr/lib or /usr/share is touched, so
# this package can sit next to a second Wine or next to Proton.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$here/version.mk"

stage=""
out=""
while [ $# -gt 0 ]; do
  case "$1" in
    --stage) stage=$2; shift 2 ;;
    --out)   out=$2;   shift 2 ;;
    *) echo "package.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$stage" ] && [ -n "$out" ] || { echo "package.sh: --stage and --out are required" >&2; exit 2; }
case "$stage" in /*) ;; *) stage="$PWD/$stage" ;; esac
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac
[ -d "$stage$ZIENT_WINE_PREFIX/$WINE_VERSION" ] \
  || { echo "package.sh: no installed tree at $stage$ZIENT_WINE_PREFIX/$WINE_VERSION" >&2; exit 2; }

work=$(mktemp -d)
pkg="$work/pkg"
arch=$(dpkg --print-architecture)
version="$WINE_VERSION-zient1"

echo "== tree"
install -d "$pkg$ZIENT_WINE_PREFIX"
cp -a "$stage$ZIENT_WINE_PREFIX/$WINE_VERSION" "$pkg$ZIENT_WINE_PREFIX/"
echo "$WINE_VERSION" > "$pkg$ZIENT_WINE_PREFIX/default"
install -d "$pkg/usr/bin"
cat > "$pkg/usr/bin/zient-wine" <<'ZE_WRAPPER'
#!/bin/sh
# Zient's entry point for Windows programs. The launcher calls this, and a
# person who opens a .exe from a file manager ends up here too.
#
# The runtime is a directory and not a path baked into this script, because
# Zient carries more than one Windows runtime. /opt/zient/wine/default names
# the one to use when nothing more specific asks for another.
set -e
root=/opt/zient/wine
version=${ZIENT_WINE_VERSION:-$(cat "$root/default" 2>/dev/null || true)}
if [ -z "$version" ] || [ ! -x "$root/$version/bin/wine" ]; then
  echo "zient-wine: no Windows runtime is installed under $root" >&2
  exit 1
fi
exec "$root/$version/bin/wine" "$@"
ZE_WRAPPER
chmod 755 "$pkg/usr/bin/zient-wine"

echo "== dependencies"
# Wine's own binaries are ELF and need their libraries declared. The PE side
# (.dll and .exe under share/wine) is static and must not be passed here.
depends=""
if command -v dpkg-shlibdeps >/dev/null 2>&1; then
  tmp=$(mktemp -d)
  mkdir -p "$tmp/debian"
  printf 'Source: zient-wine\n\nPackage: zient-wine\nArchitecture: any\n' > "$tmp/debian/control"
  # Only dynamically linked files: wine-preloader is static, and a static
  # binary makes dpkg-shlibdeps give up on the whole list instead of skipping it.
  # `file` pads its output into columns once there is more than one path, so the
  # space between the colon and ELF is not one space and not always the same.
  elfs=$(find "$pkg" -type f -print0 | xargs -0 file 2>/dev/null \
         | grep -E ':[[:space:]]+ELF .*dynamically linked' | cut -d: -f1)
  if [ -n "$elfs" ]; then
    depends=$( cd "$tmp" && dpkg-shlibdeps -O $elfs 2>"$tmp/err" | sed -n 's/^shlibs:Depends=//p' || true )
    if [ -z "$depends" ]; then
      echo "package.sh: dpkg-shlibdeps produced nothing; it said:" >&2
      cat "$tmp/err" >&2
    fi
  fi
  rm -rf "$tmp"
fi
if [ -z "$depends" ]; then
  # A package with no declared libraries is worse than a wrong list, because
  # the system cannot repair it later. This is the minimum Wine links against.
  depends="libc6, libfreetype6, libgnutls30"
  echo "package.sh: falling back to a fixed dependency list: $depends" >&2
fi

echo "== control"
size=$(du -sk "$pkg" | cut -f1)
install -d "$pkg/DEBIAN"
cat > "$pkg/DEBIAN/control" <<ZE_CONTROL
Package: zient-wine
Version: $version
Architecture: $arch
Maintainer: Zient <root@zient.os>
Installed-Size: $size
Depends: $depends
Provides: wine, wine64
Conflicts: wine, wine64, wine32, wine32:i386
Section: otherosfs
Priority: optional
Homepage: https://github.com/SENESO/Zient
Description: Zient's build of Wine, the layer that runs Windows programs
 Wine $WINE_VERSION built from WineHQ's source with Zient's patch queue applied,
 installed under $ZIENT_WINE_PREFIX/$WINE_VERSION so that more than one Windows
 runtime can live on the same machine. /usr/bin/zient-wine runs the runtime
 named in $ZIENT_WINE_PREFIX/default.
ZE_CONTROL

echo "== build"
install -d "$out"
deb="$out/zient-wine_${version}_${arch}.deb"
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$deb" > /dev/null
rm -rf "$work"
echo "   $deb"
echo "   $(sha256sum "$deb" | cut -d' ' -f1)  $(du -h "$deb" | cut -f1)"
