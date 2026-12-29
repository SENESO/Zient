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
#
# It also insists on the software path: if the adapter does not name llvmpipe,
# softpipe or swrast, the run fails. A frame drawn on a GPU proves the Direct3D
# path works, which is worth knowing, but it is not what this script claims.
set -euo pipefail

repo=https://github.com/SENESO/Zient/releases/download/apt
export DEBIAN_FRONTEND=noninteractive

say() { echo "== $*"; }
fail() { echo "render-proof: $*" >&2; exit 1; }

say "the tools this needs, and the Wine a user would install"
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  ca-certificates curl gnupg xvfb gcc-mingw-w64-x86-64 libgl1-mesa-dri mesa-utils > /dev/null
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

export WINEPREFIX=/tmp/prefix
export WINEDEBUG=-all

# Two results, two labels. The first is what this machine's own GL does with a
# Direct3D frame, whatever that GL is - useful, and not the claim. The second
# forces Mesa's software renderer and is the claim: a machine with no GPU draws.
#
# Run 3 proved the first and the old script called it the second, because it
# looked at the Direct3D adapter string, which wined3d fills in itself. The
# verdict here is based on what GL says about itself, printed beside the adapter
# so the two cannot be confused again.
gl_report() {
  xvfb-run -a env "$@" glxinfo -B 2>/dev/null \
    | grep -E 'OpenGL renderer string|OpenGL vendor string' \
    | sed 's/^ *//' || true
}

run_probe() {
  local label=$1
  shift
  set +e
  out=$(xvfb-run -a env "$@" zient-wine /tmp/dxprobe.exe 2>&1)
  local rc=$?
  set -e
  # The log gets every line; only the adapter goes to stdout, because the caller
  # captures stdout and would otherwise collect the whole run into the variable.
  printf '%s\n' "$out" | sed 's/^/   | /' >&2
  [ "$rc" -eq 0 ] || fail "$label: dxprobe exited $rc"
  printf '%s\n' "$out" | grep -q 'dxprobe: drew 0x3366cc' \
    || fail "$label: the frame did not come back as the colour that went in"
  printf '%s\n' "$out" | sed -n 's/^adapter: //p' | sed -n '1p'
}

say "result one: a Direct3D frame on this machine's own GL"
echo "   (whatever GL the runner has; not the no-GPU claim)"
hw_adapter=$(run_probe "hardware" LIBGL_ALWAYS_SOFTWARE=0)
hw_gl=$(gl_report LIBGL_ALWAYS_SOFTWARE=0)
echo "   direct3d adapter: ${hw_adapter:-none reported}"
printf '%s\n' "$hw_gl" | sed 's/^/   /'
echo "   label: hardware-or-unknown GL; proves the Direct3D path, not the no-GPU path"

say "result two: the same frame with Mesa's software renderer forced"
# LIBGL_ALWAYS_SOFTWARE alone did not move this machine off its hardware driver
# in run 3; these three select Mesa's loader and llvmpipe explicitly.
forced=(LIBGL_ALWAYS_SOFTWARE=1 MESA_LOADER_DRIVER_OVERRIDE=llvmpipe GALLIUM_DRIVER=llvmpipe __GLX_VENDOR_LIBRARY_NAME=mesa)
sw_adapter=$(run_probe "software" "${forced[@]}")
sw_gl=$(gl_report "${forced[@]}")
echo "   direct3d adapter: ${sw_adapter:-none reported}"
printf '%s\n' "$sw_gl" | sed 's/^/   /'

renderer=$(printf '%s\n' "$sw_gl" | sed -n 's/^OpenGL renderer string: //p' | sed -n '1p')
[ -n "$renderer" ] || fail "glxinfo reported no renderer for the forced software run"
case "$renderer" in
  *llvmpipe*|*softpipe*|*swrast*|*software*|*Software*)
    echo "   renderer: $renderer - a software path, as this test claims" ;;
  *)
    fail "the forced run rendered on '$renderer', which is not a software renderer, so the no-GPU claim is not proven by this run" ;;
esac

echo "render-proof: a Direct3D frame was drawn and read back on a software renderer"
