#!/usr/bin/env bash
# Turn the two pinned MSIs into zient-wine-runtimes_<version>_<arch>.deb.
#
#   package.sh --msi-dir DIR --out DIR
#
# The package puts them where this Wine looks for them before it looks at the
# network: <prefix>/share/wine/mono and <prefix>/share/wine/gecko inside the
# runtime it belongs to. Nothing in /usr is touched.
#
# Why a package of its own rather than inside zient-wine: the two files are
# 139 MB together, and the Wine package has a 120 MB ceiling so a size
# regression stops a build. A separate package keeps that ceiling honest and
# lets a machine without .NET or embedded-browser needs leave them out. The
# image installs both.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$here/version.mk"
. "$here/../wine/version.mk"

msi_dir=""
out=""
while [ $# -gt 0 ]; do
  case "$1" in
    --msi-dir) msi_dir=$2; shift 2 ;;
    --out)     out=$2;     shift 2 ;;
    *) echo "package.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$msi_dir" ] && [ -n "$out" ] || { echo "package.sh: --msi-dir and --out are required" >&2; exit 2; }
case "$msi_dir" in /*) ;; *) msi_dir="$PWD/$msi_dir" ;; esac
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac

pins=$here/version.json
mono_file=$(python3 "$here/../pins.py" "$pins" --get mono_file)
gecko_file=$(python3 "$here/../pins.py" "$pins" --get gecko_file)
mono_sha=$(python3 "$here/../pins.py" "$pins" --get mono_sha256)
gecko_sha=$(python3 "$here/../pins.py" "$pins" --get gecko_sha256)

for pair in "$mono_file:$mono_sha" "$gecko_file:$gecko_sha"; do
  file=${pair%%:*}; want=${pair##*:}
  [ -f "$msi_dir/$file" ] || { echo "package.sh: no $file in $msi_dir" >&2; exit 2; }
  got=$(sha256sum "$msi_dir/$file" | cut -d' ' -f1)
  [ "$got" = "$want" ] || { echo "package.sh: $file is not the pinned file ($got)" >&2; exit 2; }
done

work=$(mktemp -d)
pkg="$work/pkg"
arch=$(dpkg --print-architecture)
version="$WINE_VERSION-zient${ZIENT_RUNTIMES_REVISION:-1}"
share="$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/share/wine"

echo "== tree"
install -d "$share/mono" "$share/gecko"
install -m 644 "$msi_dir/$mono_file" "$share/mono/"
install -m 644 "$msi_dir/$gecko_file" "$share/gecko/"
install -d "$pkg/usr/share/zient/windows"
install -m 644 "$pins" "$pkg/usr/share/zient/windows/runtimes.json"

echo "== control"
size=$(du -sk "$pkg" | cut -f1)
install -d "$pkg/DEBIAN"
cat > "$pkg/DEBIAN/control" <<ZE_CONTROL
Package: zient-wine-runtimes
Version: $version
Architecture: $arch
Maintainer: Zient <root@zient.os>
Installed-Size: $size
Depends: zient-wine (>= $WINE_VERSION)
Recommends: zient-wine
Section: otherosfs
Priority: optional
Homepage: https://github.com/SENESO/Zient
Description: wine-mono and wine-gecko for Zient's Wine, installed up front
 Wine asks for two add-ons the first time a program needs .NET or an embedded
 browser: wine-mono and wine-gecko. Without them it shows a download dialog.
 This package carries both, as WineHQ releases it, pinned by sha256 and placed
 where this Wine looks before it looks at the network, so that dialog never
 appears.
ZE_CONTROL

echo "== build"
install -d "$out"
deb="$out/zient-wine-runtimes_${version}_${arch}.deb"
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$deb" > /dev/null
rm -rf "$work"
bytes=$(stat -c %s "$deb")
mb=$(( (bytes + 1048575) / 1048576 ))
echo "   $deb"
echo "   $(sha256sum "$deb" | cut -d' ' -f1)  ${mb} MB"
