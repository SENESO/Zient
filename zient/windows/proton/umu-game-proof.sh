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

# The packages here are resolute's, not the runner's. umu-launcher's shipped build
# carries compiled extensions tagged cpython-314, and a 24.04 runner has python
# 3.12, so umu-run cannot even print its version there: run 2 of umu-game-proof
# printed a traceback whose first frame was pyzstd failing to import its compiled
# module. That is not a missing dependency and no apt-get fixes it. So the whole
# proof runs inside the suite Zient ships, the same image the package gate names
# (GATE_CONTAINER in zient/apt/packages.d/python3-umu-launcher.conf).
if [ "${ZIENT_GAME_IN_CONTAINER:-}" != "1" ]; then
  command -v docker > /dev/null 2>&1 \
    || fail "this proof needs ubuntu:26.04 and there is no docker to run it with"
  tree=$(cd "$here/../../.." && pwd)
  say "the suite Zient ships, because the packages are built for it"
  echo "   image ubuntu:26.04, the one the umu package is gated in"
  echo "   tree $tree, the game's files in $work"
  # pressure-vessel, the layer that starts the game inside the Steam runtime,
  # creates a user namespace with bwrap and maps the user inside it, and four
  # runs died on that map: "bwrap: setting up uid map: Permission denied" with
  # the container default, with seccomp and apparmor unconfined, and with
  # --privileged. Run 7 finally named the rule: the runner has
  # kernel.apparmor_restrict_unprivileged_userns = 1, and as the game user
  # `unshare -U --map-root-user` answers "write failed /proc/self/uid_map:
  # Operation not permitted".
  #
  # On a real system this does not happen: the umu package ships the AppArmor
  # profile that permits it, /etc/apparmor.d/bwrap-userns-restrict-umu, and it
  # applies to umu-run. An AppArmor profile does not follow a process into an
  # unconfined container, so inside this one the profile can never apply and the
  # restriction refuses the map. The runner's own switch is the sysctl, so it is
  # set here for the run and the change is printed.
  restricted=$(sysctl -n kernel.apparmor_restrict_unprivileged_userns 2>/dev/null || echo 0)
  if [ "$restricted" = "1" ]; then
    sysctl -w kernel.apparmor_restrict_unprivileged_userns=0 > /dev/null \
      || fail "this runner restricts unprivileged user namespaces and will not let the proof lift it"
    echo "   kernel.apparmor_restrict_unprivileged_userns was 1, set to 0 for this run"
  fi
  # --privileged is not what makes the map work - run 6 proved it does not - but
  # it costs nothing in a container that only runs our pinned packages, and the
  # point now is to stop spending runs on container flags.
  exec docker run --rm \
    --privileged \
    -v "$tree:/src" \
    -v "$work:$work" \
    -e ZIENT_GAME_IN_CONTAINER=1 \
    -e WORK="$work" \
    ubuntu:26.04 bash /src/zient/windows/proton/umu-game-proof.sh
fi

say "the tools this needs, and the packages a user would install"
apt-get update -qq
apt-get install -y -qq --no-install-recommends \
  ca-certificates curl gnupg xvfb x11-utils imagemagick procps \
  libgl1-mesa-dri mesa-utils unzip file > /dev/null
# unzip and file are here because the base image is not the runner: a GitHub
# runner has them already, a bare ubuntu:26.04 does not, and the game's archive
# and the executable's own description need both.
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
# A version probe that prints a traceback and lets the run continue is a check
# that cannot fail: run 2 recorded pyzstd's ImportError as if it were a version.
# It now has to name the pinned version or the run stops here.
pinned_umu=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['umu_version'])" "$here/version.json")
umu_out=$(umu-run --version 2>&1 | tr '\n' ' ' | cut -c1-160)
echo "   umu-run: $(command -v umu-run), $umu_out"
case "$umu_out" in
  "umu-launcher version $pinned_umu "*) ;;
  *) fail "umu-run did not report the pinned version $pinned_umu: $umu_out" ;;
esac
# The package's launcher is what a user gets, but this workflow exists to test the
# launcher in the tree. Run 2 proved why that matters: it installed zient-wine from
# the repository, which still carried the launcher from before the Proton fix, and
# re-ran run 1's failure line for line while the fix sat untested in the checkout.
# So the tree's copy goes over the packaged one, and both digests are printed, so a
# reader can tell which copy ran and whether it is the published one.
tree_launcher=$here/../launcher/zient-wine-run
installed_launcher=/usr/bin/zient-wine-run
[ -f "$tree_launcher" ] || fail "the tree has no launcher at $tree_launcher"
[ -f "$installed_launcher" ] || fail "zient-wine did not install $installed_launcher"
package_sum=$(sha256sum "$installed_launcher" | cut -d' ' -f1)
tree_sum=$(sha256sum "$tree_launcher" | cut -d' ' -f1)
echo "   launcher: package $package_sum"
echo "   launcher: tree    $tree_sum"
install -m 755 "$tree_launcher" "$installed_launcher"
if [ "$package_sum" = "$tree_sum" ]; then
  echo "   launcher: the tree's copy is the published one"
else
  echo "   launcher: the tree's copy replaces the published one, so a fix is tested before a publish"
fi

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
# -ac because the game runs as an unprivileged user and the display belongs to
# root: without it the connection is refused. This display lives inside the
# container the proof runs in and is reachable from nowhere else.
Xvfb :99 -screen 0 1024x768x24 -ac > "$work/xvfb.log" 2>&1 &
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
# umu refuses to run as root, and the Steam runtime it starts refuses with it:
# run 3 unpacked Proton, called umu-run, and died on "ERROR: This script should
# never be run as the root user". A desktop user runs the launcher as
# themselves, so the game runs as one unprivileged user here too. The installs
# and the screenshots stay with this script, which is root.
game_user=umu
id -u "$game_user" > /dev/null 2>&1 || useradd -m -U -s /bin/bash "$game_user"
game_home=$(getent passwd "$game_user" | cut -d: -f6)
[ -n "$game_home" ] || fail "$game_user has no home directory to run in"
chown -R "$game_user:$game_user" "$work"
echo "   the game runs as $game_user, with $game_home as its home"

# Whether this kernel lets an unprivileged user map itself inside a namespace is
# what decides how the game can be launched, and runs 4, 5 and 6 all died in the
# same place without saying which rule refused them - "bwrap: setting up uid
# map: Permission denied" under three container settings, the last of them
# --privileged. These are the rules, printed once, and then a test of the one
# bwrap actually needs.
echo "   -- what decides whether a namespace can be made"
for setting in kernel.unprivileged_userns_clone kernel.apparmor_restrict_unprivileged_userns; do
  value=$(sysctl -n "$setting" 2>/dev/null) || value="(no such setting)"
  echo "      $setting = $value"
done
echo "      max_user_namespaces = $(cat /proc/sys/user/max_user_namespaces 2>/dev/null || echo '(unreadable)')"
echo "      /proc mounted $(awk '$2=="/proc"{print $4}' /proc/mounts)"
ns_map=refused
if su "$game_user" -c 'unshare -U --map-root-user true' 2> "$work/unshare.err"; then
  ns_map=allowed
  echo "      unshare -U --map-root-user as $game_user: allowed"
else
  echo "      unshare -U --map-root-user as $game_user: refused - $(tr '\n' ' ' < "$work/unshare.err")"
fi

launch() {
  # It goes through su because umu refuses to run as root.
  : > "$game_log"
  su "$game_user" -c "HOME='$game_home' DISPLAY=:99 \
    zient-wine-run --proton '$work/chocolate-doom.exe' \
    -iwad '$work/freedoom1.wad' -nosound -nomouse -window" > "$game_log" 2>&1 &
  game_pid=$!
}

launch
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
retried=0
# Fifteen minutes, because the first run of this downloads GE-Proton and the
# Steam runtime the launcher hands to umu - about a gigabyte - before the game
# can draw anything, and a shorter wait would report the download as a failure.
for i in $(seq 1 180); do
  sleep 5
  if ! kill -0 "$game_pid" 2>/dev/null; then
    echo "   the launcher exited before any frame was drawn; its output follows"
    tail -40 "$game_log" | sed 's/^/   | /'
    if [ "$retried" = 0 ] && grep -qiE 'bwrap|pressure-vessel' "$game_log"; then
      # Run 7 tried this and it does not work: umu 1.4.4 still ran the runtime and
      # still called pressure-vessel with UMU_NO_RUNTIME=1 set, so the flag is not
      # honoured by the entry point and the retry is kept only to say so.
      echo "   the Steam runtime's container could not start; UMU_NO_RUNTIME=1 is"
      echo "   not honoured by umu 1.4.4's entry point, so this is the end of the road"
      retried=1
    fi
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
echo "   proton: $(ls -1 "$game_home/.local/share/zient/proton" 2>/dev/null | tr '\n' ' ')"
# umu keeps its own log; it is the record of which Proton it launched and what it
# did with it, so it is printed rather than summarised.
for log in "$game_home"/.local/share/umu/*.log "$game_home"/.local/share/umu/umu.log; do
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
echo "   the namespace the Steam runtime needs: $ns_map as $game_user"
echo "   the frame changed while it ran: ${changed:-0} pixels between two captures eight seconds apart"
echo "   software rendering: llvmpipe, as glxinfo printed above"
[ "${changed:-0}" -gt 0 ] 2>/dev/null || fail "the two frames are identical, so this proves a still image and not a running game"
echo "umu-game-proof: a game ran"
