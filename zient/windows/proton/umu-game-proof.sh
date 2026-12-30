#!/usr/bin/env bash
# Prove that a real Windows game starts through Proton, on a machine with no GPU.
#
#   sudo umu-game-proof.sh     (run as root, on a machine that can run the packages)
#
# What this is for: the game path is the half of the Windows layer that no
# package can prove. zient-wine-runtimes and python3-umu-launcher being in the
# index says the files arrived; it says nothing about whether a game opens. So
# this runs one: Chocolate Doom, a real game, with Freedoom's free content,
# started through zient-wine-run --proton, which is the launcher's own path -
# umu-run as the client, GE-Proton as the runtime, a prefix of the game's own.
#
# The proof is three things, and each is printed with what it found:
#   - umu's log, naming the Proton build it ran and the game process;
#   - a frame, captured from the X display the game is drawing on;
#   - a second frame a few seconds later that differs from the first, because a
#     still image could be a splash screen and a moving one is a game loop.
#
# This is software rendering and says so: llvmpipe, no GPU, LIBGL_ALWAYS_SOFTWARE
# forced and glxinfo's own renderer string printed. A frame drawn on a GPU would
# prove the same path runs, but it is not what this machine did.
#
# What it does NOT prove: that any other game runs, that the frame rate is
# playable, or that a game on real hardware behaves the same. One game, one run,
# labelled for what it is.
set -euo pipefail

repo=https://github.com/SENESO/Zient/releases/download/apt
export DEBIAN_FRONTEND=noninteractive

say() { echo "== $*"; }
fail() { echo "umu-game-proof: $*" >&2; exit 1; }

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
work=${WORK:-/tmp/umu-game}
mkdir -p "$work"

say "the tools this needs, and the packages a user would install"
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  ca-certificates curl gnupg xvfb x11-utils imagemagick procps \
  libgl1-mesa-dri mesa-utils > /dev/null
# The key from the checkout, because it is the key the repository says it trusts,
# and the copy on the release only exists after a publish has run.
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
apt-get install -y -qq zient-wine python3-umu-launcher > /dev/null
for package in zient-wine python3-umu-launcher; do
  echo "   $(dpkg-query -W -f '${Package} ${Version}' "$package")"
done
command -v umu-run > /dev/null || fail "umu-run is not on PATH after installing python3-umu-launcher"
echo "   umu-run: $(command -v umu-run), $(umu-run --version 2>&1 | tr '\n' ' ' | cut -c1-80)"

say "the game, and its free content"
# Chocolate Doom is a real game engine with a Windows build, GPL, and Freedoom is
# free content for it. Neither is ours, which is the point: a game we wrote would
# prove that our game runs.
cd "$work"
if [ ! -f chocolate-doom.exe ]; then
  curl -fsSL -o doom.zip \
    https://github.com/chocolate-doom/chocolate-doom/releases/download/chocolate-doom-3.0.1/chocolate-doom-3.0.1-win32.zip
  unzip -q -o doom.zip -d doom
  found=$(find doom -name 'chocolate-doom.exe' -print -quit)
  [ -n "$found" ] || fail "the Chocolate Doom archive has no chocolate-doom.exe"
  cp "$found" chocolate-doom.exe
  # SDL2 and the other DLLs travel beside the executable.
  cp "$(dirname "$found")"/*.dll . 2>/dev/null || true
fi
if [ ! -f freedoom1.wad ]; then
  curl -fsSL -o freedoom.zip \
    https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip
  unzip -q -o freedoom.zip -d freedoom
  found=$(find freedoom -name 'freedoom1.wad' -print -quit)
  [ -n "$found" ] || fail "the Freedoom archive has no freedoom1.wad"
  cp "$found" freedoom1.wad
fi
file chocolate-doom.exe | sed 's/^/   /'
echo "   $(sha256sum chocolate-doom.exe freedoom1.wad | sed 's/  /  /')"

say "a display with no GPU behind it"
export DISPLAY=:99
Xvfb :99 -screen 0 1024x768x24 > "$work/xvfb.log" 2>&1 &
xvfb_pid=$!
trap 'kill "$xvfb_pid" 2>/dev/null || true' EXIT
for _ in $(seq 1 30); do
  xdpyinfo -display :99 > /dev/null 2>&1 && break
  sleep 1
done
xdpyinfo -display :99 > /dev/null 2>&1 || fail "Xvfb did not come up on :99"
# The claim is the software path, so it is forced rather than hoped for, and what
# GL says about itself is printed beside the Direct3D adapter string that wined3d
# fills in for itself.
export LIBGL_ALWAYS_SOFTWARE=1
export MESA_LOADER_DRIVER_OVERRIDE=llvmpipe
export GALLIUM_DRIVER=llvmpipe
glxinfo -B 2>/dev/null | grep -E 'OpenGL renderer string|OpenGL vendor string' | sed 's/^ */   /' \
  || fail "glxinfo says nothing about the renderer, so the software claim cannot be made"
export WINEDEBUG=-all
export PROTON_NO_ESYNC=1 PROTON_NO_FSYNC=1

say "start the game through the launcher's Proton path"
# --proton is the launcher's own switch for the game runtime: it fetches
# GE-Proton once, sets PROTONPATH, gives the game a prefix of its own and runs
# umu-run with the executable. Nothing here calls Proton directly.
game_log=$work/game.log
: > "$game_log"
zient-wine-run --proton "$work/chocolate-doom.exe" \
  -iwad "$work/freedoom1.wad" -nosound -nomouse -window > "$game_log" 2>&1 &
game_pid=$!
echo "   launcher pid $game_pid, its output in game.log"

say "wait for a frame"
# A frame is the only thing that separates "a process started" from "a game is
# drawing". The screen starts black under Xvfb, so the first screenshot with a
# meaningful number of lit pixels is the moment the game put something on it.
shot() { import -display :99 -window root "$1" 2>/dev/null || return 1; }
lit() {
  # Fraction of pixels that are not near-black, 0..1.
  convert "$1" -colorspace Gray -threshold 8% -format '%[fx:mean]' info: 2>/dev/null || echo 0
}
frame1=$work/frame1.png
frame2=$work/frame2.png
found=0
# Fifteen minutes, because the first run of this downloads GE-Proton and the
# Steam runtime the launcher hands to umu - about a gigabyte - before the game
# can draw anything, and a shorter wait would report the download as a failure.
for i in $(seq 1 180); do
  sleep 5
  if ! kill -0 "$game_pid" 2>/dev/null; then
    echo "   the launcher exited before any frame was drawn; its output follows"
    tail -40 "$game_log" | sed 's/^/   | /'
    fail "the game did not start (see game.log above)"
  fi
  shot "$frame1" || continue
  share=$(lit "$frame1")
  case $((i % 3)) in 0) echo "   t=$((i * 5))s: lit fraction $share";; esac
  if awk -v s="$share" 'BEGIN { exit !(s > 0.02) }'; then
    found=1
    break
  fi
done
[ "$found" = 1 ] || { tail -60 "$game_log" | sed 's/^/   | /'; fail "no frame after fifteen minutes"; }

sleep 8
shot "$frame2" || fail "the second screenshot failed"
changed=$(compare -metric AE "$frame1" "$frame2" null: 2>&1 | tr -dc '0-9' || true)
echo "   pixels that changed between the two frames: ${changed:-unknown}"

say "what ran"
pgrep -af 'chocolate-doom|umu-run|proton|wine' | sed 's/^/   /' || true
echo "   proton: $(ls -1 "$HOME/.local/share/zient/proton" 2>/dev/null | tr '\n' ' ')"
# umu keeps its own log; it is the record of which Proton it launched and what it
# did with it, so it is printed rather than summarised.
for log in "$HOME"/.local/share/umu/*.log "$HOME"/.local/share/umu/umu.log; do
  [ -f "$log" ] || continue
  echo "   -- $log (last 40 lines)"
  tail -40 "$log" | sed 's/^/   | /'
done
tail -30 "$game_log" | sed 's/^/   | /'

say "verdict"
kill "$game_pid" 2>/dev/null || true
sleep 2
pkill -f chocolate-doom 2>/dev/null || true
echo "   a Windows game drew a frame through Proton, with no GPU: $(basename "$work")/frame1.png"
echo "   the frame changed while it ran: ${changed:-0} pixels between two captures eight seconds apart"
echo "   software rendering: llvmpipe, as glxinfo printed above"
[ "${changed:-0}" -gt 0 ] 2>/dev/null || fail "the two frames are identical, so this proves a still image and not a running game"
echo "umu-game-proof: a game ran"
