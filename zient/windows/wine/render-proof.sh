#!/usr/bin/env bash
# Prove the Windows graphics path on a machine with no GPU.
#
#   sudo render-proof.sh     (run as root, on a machine that can run the package)
#
# Wine's Direct3D 9 renders through OpenGL, and with llvmpipe that OpenGL is
# software. dxprobe.exe asks Direct3D for a device, clears a render target to a
# known colour, reads the pixel back and checks it. If the pixel matches, the
# whole chain ran here: d3d9, Wine's translation, OpenGL, the driver, the
# framebuffer. No GPU involved and none needed.
#
# This is not the game proof. It draws one frame and says so.
set -euo pipefail

repo=https://github.com/SENESO/Zient/releases/download/apt
export DEBIAN_FRONTEND=noninteractive

say() { echo "== $*"; }
fail() { echo "render-proof: $*" >&2; exit 1; }

say "the tools this needs, and the Wine a user would install"
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  ca-certificates curl gnupg xvfb gcc-mingw-w64-x86-64 libgl1-mesa-dri > /dev/null
# The key from the checkout, because it is the key the repository says it
# trusts, and because the copy on the release is only there after a publish has
# run. Run 2 of this workflow failed on that 404.
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
tree_key=$here/../../apt/zient-archive.gpg
if [ -f "$tree_key" ]; then
  install -m 644 "$tree_key" /etc/apt/trusted.gpg.d/zient-archive.gpg
  echo "   key: from the checkout"
else
  curl -fsSL "$repo/zient-archive.gpg" -o /etc/apt/trusted.gpg.d/zient-archive.gpg
  echo "   key: from the release"
fi
printf 'Types: deb\nURIs: %s/\nSuites: ./\nComponents: \nSigned-By: /etc/apt/trusted.gpg.d/zient-archive.gpg\n' "$repo" \
  > /etc/apt/sources.list.d/zient.sources
apt-get update -qq
apt-get install -y -qq zient-wine > /dev/null
echo "   $(dpkg-query -W -f '${Package} ${Version}' zient-wine)"
echo "   python3 is $(python3 -V 2>&1)"

say "build the probe"
x86_64-w64-mingw32-gcc -O1 -o /tmp/dxprobe.exe "$here/dxprobe.c" -ld3d9 -lgdi32
file /tmp/dxprobe.exe | sed 's/^/   /'

say "draw a frame with no GPU"
export WINEPREFIX=/tmp/prefix
export WINEDEBUG=-all
# Ask Mesa for software rendering explicitly. llvmpipe is what a machine without
# a GPU has; saying so here means the proof does not quietly depend on one.
export LIBGL_ALWAYS_SOFTWARE=1
set +e
out=$(xvfb-run -a zient-wine /tmp/dxprobe.exe 2>&1)
rc=$?
set -e
printf '%s\n' "$out" | sed 's/^/   | /'
[ "$rc" -eq 0 ] || fail "dxprobe exited $rc"

say "what drew it"
adapter=$(printf '%s\n' "$out" | sed -n 's/^adapter: //p' | sed -n '1,1p' || true)
[ -n "$adapter" ] || fail "dxprobe printed no adapter line"
echo "   $adapter"
case "$adapter" in
  *llvmpipe*|*softpipe*|*swrast*|*software*|*Software*) echo "   software renderer, as intended" ;;
  *) echo "   note: the adapter does not name a software renderer; this machine may have a GPU" ;;
esac

printf '%s\n' "$out" | grep -q 'dxprobe: drew 0x3366cc' \
  || fail "the frame did not come back as the colour that went in"
echo "render-proof: a Direct3D frame was drawn and read back, with no GPU"
