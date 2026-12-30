#!/usr/bin/env bash
# Run inside the guest, as root, with the host's share mounted at /mnt.
#
# This is the part of the game proof that happens on Zient: the ISO's own
# kernel, the ISO's own root filesystem, our packages, and a game. It is called
# by zient/vm/game-proof.sh and it is not meant to be run by hand, though it
# can be: mount the share, run it, read the numbers it prints.
#
# What it proves when it passes: a Windows game drew a frame through Proton on
# the system the image ships, with no GPU, and the frame changed. What it does
# not prove: that any other game runs, that a GPU behaves the same, or that the
# desktop session is involved - the game runs on an X server this script starts,
# because the image boots to a greeter and nothing can log in for us.
set -uo pipefail

share=/mnt
say() { echo "== $*"; echo "== $*" >> "$share/game.log"; }
note() { echo "   $*"; echo "   $*" >> "$share/game.log"; }
fail() {
  echo "umu-game-proof: $*" >&2
  echo "umu-game-proof: $*" >> "$share/game.log"
  exit 1
}

: > "$share/game.log"
say "what this system says it is"
note "$(uname -srm)"
note "$(head -1 /etc/os-release 2>/dev/null)"
note "zient-wine: $(dpkg-query -W -f '${Version}' zient-wine 2>/dev/null || echo 'not installed')"
note "zient-wine-runtimes: $(dpkg-query -W -f '${Version}' zient-wine-runtimes 2>/dev/null || echo 'not installed')"
note "python3-umu-launcher: $(dpkg-query -W -f '${Version}' python3-umu-launcher 2>/dev/null || echo 'not installed')"

# The launcher and umu are the product; if the image does not carry them there
# is nothing to prove and the reason is the finding.
command -v zient-wine-run > /dev/null || fail "the image does not install zient-wine-run"
command -v umu-run > /dev/null || fail "the image does not install umu-run"

say "the scaffolding this test needs, installed here and named as scaffolding"
# None of this ships in the image and none of it is what is being tested: Xvfb
# gives the game a display without a session, ImageMagick takes and compares the
# frames. If the image ever carries them, this install is a no-op.
apt-get update -qq > "$share/apt.log" 2>&1 || true
apt-get install -y -qq --no-install-recommends \
  xvfb imagemagick x11-utils mesa-utils libgl1-mesa-dri unzip file ca-certificates \
  >> "$share/apt.log" 2>&1 || fail "the scaffolding did not install; apt's own words are in apt.log"
for tool in Xvfb import compare convert glxinfo unzip; do
  command -v "$tool" > /dev/null || fail "$tool is missing after the scaffolding install"
done
note "scaffolding: Xvfb, ImageMagick, mesa-utils, x11-utils, unzip, file"

say "the game, and its free content, from the host's share"
ls -l "$share/game/" | sed 's/^/   /' >> "$share/game.log"
[ -f "$share/game/chocolate-doom.exe" ] || fail "the share has no chocolate-doom.exe"
[ -f "$share/game/freedoom1.wad" ] || fail "the share has no freedoom1.wad"
exe_sum=$(sha256sum "$share/game/chocolate-doom.exe" | cut -d' ' -f1)
wad_sum=$(sha256sum "$share/game/freedoom1.wad" | cut -d' ' -f1)
note "chocolate-doom.exe $exe_sum"
note "freedoom1.wad $wad_sum"
[ "$exe_sum" = "08c06b45d3d3cc6b28130e3397eee18a01eed2f4ef8896964a79efdc27a8761f" ] \
  || fail "chocolate-doom.exe is not the pinned file"
[ "$wad_sum" = "7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d" ] \
  || fail "freedoom1.wad is not the pinned file"

say "a display with no GPU behind it"
export DISPLAY=:99
# -ac because the game runs as an unprivileged user and the display belongs to
# root. The display exists only in this throwaway guest.
Xvfb :99 -screen 0 1024x768x24 -ac > "$share/xvfb.log" 2>&1 &
xvfb_pid=$!
for _ in $(seq 1 30); do
  xdpyinfo -display :99 > /dev/null 2>&1 && break
  sleep 1
done
xdpyinfo -display :99 > /dev/null 2>&1 || fail "Xvfb did not come up on :99"
export LIBGL_ALWAYS_SOFTWARE=1
export MESA_LOADER_DRIVER_OVERRIDE=llvmpipe
export GALLIUM_DRIVER=llvmpipe
glxinfo -B 2>/dev/null | grep -E 'OpenGL renderer string|OpenGL vendor string' | sed 's/^ */   /' >> "$share/game.log"
glxinfo -B 2>/dev/null | grep -q 'llvmpipe' || fail "glxinfo does not say llvmpipe, so the software claim cannot be made"
note "software rendering: llvmpipe, as glxinfo printed"

say "start the game through the launcher's Proton path"
# umu refuses to run as root, and so does the Steam runtime it starts. A desktop
# user runs the launcher as themselves, so the game runs as one unprivileged
# user here too. The user is scaffolding, like Xvfb: the image does not ship it.
game_user=umu
id -u "$game_user" > /dev/null 2>&1 || useradd -m -U -s /bin/bash "$game_user"
game_home=$(getent passwd "$game_user" | cut -d: -f6)
[ -n "$game_home" ] || fail "$game_user has no home directory"
chown -R "$game_user:$game_user" "$share/game"
note "the game runs as $game_user, with $game_home as its home"

game_log=$share/launcher.log
: > "$game_log"
su "$game_user" -c "HOME='$game_home' DISPLAY=:99 \
  zient-wine-run --proton '$share/game/chocolate-doom.exe' \
  -iwad '$share/game/freedoom1.wad' -nosound -nomouse -window" > "$game_log" 2>&1 &
game_pid=$!
note "launcher pid $game_pid, its output in launcher.log"

say "wait for a frame"
# The screen starts black, so the first screenshot with a meaningful number of
# lit pixels is the moment the game put something on it. Fifteen minutes,
# because the first run of this downloads GE-Proton and the Steam runtime - the
# guest has no cache and no GPU, so it is slower than the container proof.
shot() { import -display :99 -window root "$1" 2>/dev/null || return 1; }
lit() { convert "$1" -colorspace Gray -threshold 8% -format '%[fx:mean]' info: 2>/dev/null || echo 0; }
frame1=$share/frame1.png
frame2=$share/frame2.png
rm -f "$frame1" "$frame2"
found=0
for i in $(seq 1 180); do
  sleep 5
  if ! kill -0 "$game_pid" 2>/dev/null; then
    note "the launcher exited before any frame was drawn; its output follows"
    tail -40 "$game_log" | sed 's/^/   | /' >> "$share/game.log"
    fail "the game did not start (see launcher.log)"
  fi
  shot "$frame1" || continue
  share_lit=$(lit "$frame1")
  case $((i % 3)) in 0) note "t=$((i * 5))s: lit fraction $share_lit" ;; esac
  if awk -v s="$share_lit" 'BEGIN { exit !(s > 0.02) }'; then
    found=1
    break
  fi
done
[ "$found" = 1 ] || { tail -60 "$game_log" | sed 's/^/   | /' >> "$share/game.log"; fail "no frame after fifteen minutes"; }

sleep 8
shot "$frame2" || fail "the second screenshot failed"
changed=$(compare -metric AE "$frame1" "$frame2" null: 2>&1 | tr -dc '0-9' || true)

say "what ran"
pgrep -af 'chocolate-doom|umu-run|proton|wine' | sed 's/^/   /' >> "$share/game.log" 2>&1 || true
note "proton: $(ls -1 "$game_home/.local/share/zient/proton" 2>/dev/null | tr '\n' ' ')"
for log in "$game_home"/.local/share/umu/*.log "$game_home"/.local/share/umu/umu.log; do
  [ -f "$log" ] || continue
  echo "   -- $log (last 40 lines)" >> "$share/game.log"
  tail -40 "$log" | sed 's/^/   | /' >> "$share/game.log"
done

say "verdict"
kill "$game_pid" 2>/dev/null || true
sleep 2
pkill -f chocolate-doom 2>/dev/null || true
note "a Windows game drew a frame through Proton, with no GPU: frame1.png and frame2.png"
note "the frame changed while it ran: ${changed:-0} pixels between two captures eight seconds apart"
note "software rendering: llvmpipe, on the image's own kernel and root filesystem"
kill "$xvfb_pid" 2>/dev/null || true
[ "${changed:-0}" -gt 0 ] 2>/dev/null || fail "the two frames are identical, so this proves a still image and not a running game"
echo "umu-game-proof: a game ran on the image"
echo "umu-game-proof: a game ran on the image" >> "$share/game.log"
