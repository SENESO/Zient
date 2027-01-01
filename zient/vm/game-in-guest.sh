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
# A long step that says nothing and a long step that has hung produce the same
# record. Run 176's guest printed nothing at all between the apt-update note and
# the console's timeout - forty minutes in which working and stuck looked
# identical - so every long step now says it is still in it, once a minute, to
# the console and to game.log. fd 8 is the console, saved before any redirect.
exec 8>&1
run_with_heartbeat() {
  local name=$1; shift
  local start pid rc=0 line
  start=$(date +%s)
  "$@" &
  pid=$!
  while kill -0 "$pid" 2>/dev/null; do
    sleep 60
    kill -0 "$pid" 2>/dev/null || break
    line="   still in $name: $(( $(date +%s) - start ))s elapsed"
    printf '%s\n' "$line" >&8
    printf '%s\n' "$line" >> "$share/game.log"
  done
  wait "$pid" || rc=$?
  line="   $name returned $rc after $(( $(date +%s) - start ))s"
  printf '%s\n' "$line" >&8
  printf '%s\n' "$line" >> "$share/game.log"
  return "$rc"
}
fail() {
  echo "umu-game-proof: $*" >&2
  echo "umu-game-proof: $*" >> "$share/game.log"
  exit 1
}

: > "$share/game.log"
say "what this system says it is"
note "$(timeout 20 uname -srm)"
note "$(timeout 20 head -1 /etc/os-release 2>/dev/null)"
# Three facts, kept apart: a version, "absent", "reader-failed", or "blocked".
# Run 166's guest sat inside dpkg-query -W zient-wine for the rest of the run,
# because zient-probe had started on the same boot and held the dpkg lock. A read
# that never answered was one `||` away from being reported as a package that was
# not installed, which is the worst version of the week's rule: a check that did
# not run wearing the answer of a check that did. zient/vm/read-package.sh does
# the reading and the telling apart, and zient/ci/check-the-checks.sh drives all
# four of its answers without dpkg.
package_reads=""
for pkg in zient-wine zient-wine-runtimes python3-umu-launcher; do
  answer=$(sh "$share/read-package.sh" "$pkg" 20)
  note "$pkg: $answer"
  case $answer in
    blocked*|reader-failed*)
      note "$pkg: that is not a statement about the package, and the proof does not claim one"
      package_reads="$package_reads $pkg"
      ;;
  esac
done
[ -z "$package_reads" ] || note "the package state could not be read for:$package_reads"

say "the network this guest was given"
# Nothing had ever exercised it in a guest, and the proof needs it twice: apt for
# the scaffolding and umu's 599 MB GE-Proton download. If user-mode NAT gives no
# DNS, that costs forty-five minutes to learn one line, so it is asked here in
# twenty seconds and the resolver's own words are kept either way.
note "resolv.conf:" 
sed 's/^/   | /' /etc/resolv.conf 2>/dev/null >> "$share/game.log" || note "   | (no /etc/resolv.conf)"
if network=$(sh "$share/require-network.sh" github.com https://github.com/robots.txt 2>&1); then
  printf '%s\n' "$network" | sed 's/^/   /' >> "$share/game.log"
  note "$(printf '%s' "$network" | sed -n '1p')"
else
  printf '%s\n' "$network" | sed 's/^/   /' >> "$share/game.log"
  # Nothing after the bounded retries, so this is not a timing problem any more.
  # The harness deliberately does not write a DNS server over it: a guest with no
  # working network is a defect in Zient's own network bring-up, and a proof that
  # patched it here would run green over a system that cannot resolve anything.
  # Two facts, both said: the product's networking failed, and nothing was
  # written to paper over it.
  note "the guest's own networking gave no DNS after twelve attempts over 120s"
  note "nothing was written over it: no DNS server was added by the harness, so this proof is red for that reason"
  # The facts are above, in require-network's own words. What kind of fault this
  # is - the product's networking, or a harness that asked too early - is decided
  # from those lines, not asserted here.
  fail "the guest cannot resolve anything on its own networking: $network"
fi

# The launcher and umu are the product; if the image does not carry them there
# is nothing to prove and the reason is the finding.
command -v zient-wine-run > /dev/null || fail "the image does not install zient-wine-run"
command -v umu-run > /dev/null || fail "the image does not install umu-run"

say "AppArmor in this guest, and what its absence would mean for the frame"
# Build 136's frame and run 176's console both carry
# "[FAILED] Failed to start apparmor.service - Load AppArmor profiles" and both
# stop at "See 'systemctl status apparmor.service' for details". The reason has
# never been in a record, so it is asked here in systemd's and the parser's own
# words rather than assumed.
#
# It is not cosmetic. umu's bwrap is confined by a profile an installed system
# loads, so if this guest has no profiles at all, bwrap here is not running under
# the confinement it will run under there - and a frame from this guest would be
# evidence about the Wine and Proton path, not evidence that a game runs on the
# system we ship. That distinction is written into the verdict, not left to be
# inferred.
{
  echo "== the kernel's own answer about AppArmor"
  printf '   /sys/module/apparmor/parameters/enabled: '; cat /sys/module/apparmor/parameters/enabled 2>&1
  printf '   kernel: '; uname -r
  echo "== the profiles the kernel has loaded"
  if [ -r /sys/kernel/security/apparmor/profiles ]; then
    echo "   profiles loaded: $(wc -l < /sys/kernel/security/apparmor/profiles)"
    head -10 /sys/kernel/security/apparmor/profiles | sed 's/^/   /'
  else
    echo "   /sys/kernel/security/apparmor/profiles is not readable, so no profile count is claimed"
    ls -la /sys/kernel/security 2>&1 | head -10 | sed 's/^/   /'
  fi
  echo "== what systemd says about the unit"
  printf '   is-active: '; systemctl is-active apparmor.service 2>&1
  printf '   is-enabled: '; systemctl is-enabled apparmor.service 2>&1
  systemctl status apparmor.service --no-pager -l -n 0 2>&1 | head -25 | sed 's/^/   /'
  echo "== the unit's own journal from this boot, which is where the reason is"
  journalctl -u apparmor.service -b --no-pager -n 40 2>&1 | tail -40 | sed 's/^/   /'
  echo "== the profiles this image carries, and what it disables"
  ls /etc/apparmor.d 2>&1 | head -25 | sed 's/^/   /'
  echo "   -- /etc/apparmor.d/disable:"
  ls /etc/apparmor.d/disable 2>&1 | head -10 | sed 's/^/   /'
  echo "== the profile bwrap is confined by"
  ls -l /etc/apparmor.d/bwrap-userns-restrict /etc/apparmor.d/disable/bwrap-userns-restrict 2>&1 | sed 's/^/   /'
  echo "== aa-status"
  timeout 30 aa-status 2>&1 | head -20 | sed 's/^/   /'
  echo "== whether an unprivileged bwrap is confined at all"
  sysctl kernel.apparmor_restrict_unprivileged_userns 2>&1 | sed 's/^/   /'
} >> "$share/apparmor.log" 2>&1 || true
apparmor_profiles=$(wc -l < /sys/kernel/security/apparmor/profiles 2>/dev/null || echo 0)
case $apparmor_profiles in
  ''|*[!0-9]*) apparmor_profiles=0 ;;
esac
if [ "$apparmor_profiles" -gt 0 ]; then
  apparmor_active=yes
else
  apparmor_active=no
fi
note "AppArmor: ${apparmor_profiles} profiles loaded in this guest, so it is ${apparmor_active}; the whole answer is in apparmor.log"
if [ "$apparmor_active" = no ]; then
  note "an installed system loads AppArmor profiles and this guest does not, so bwrap here is not under the confinement it will be under there"
  note "a frame from this guest is evidence about the Wine and Proton path, and not evidence that a game runs on an installed Zient"
fi

say "the scaffolding this test needs, installed here and named as scaffolding"
# Two ways in. On the live medium there is no room to keep anything, so the
# scaffolding is installed at run time. On an installed system the harness
# installs it into a copy of the disk with apt in a chroot before the boot,
# which is faster, needs no network at this point, and cannot be blocked by
# whatever holds the apt lock on this boot.
if [ "${SCAFFOLDING_PREINSTALLED:-no}" = yes ]; then
  note "the harness installed Xvfb, ImageMagick, mesa-utils, x11-utils, unzip, file and ca-certificates into this copy of the disk before it booted, with apt in a chroot; the shipped image does not carry them"
  for tool in Xvfb import compare convert glxinfo unzip; do
    command -v "$tool" > /dev/null || fail "$tool is missing from this system, and the harness said it installed it"
  done
  note "the scaffolding is present; nothing was installed at run time"
else
# None of this ships in the image and none of it is what is being tested: Xvfb
# gives the game a display without a session, ImageMagick takes and compares the
# frames. If the image ever carries them, this install is a no-op.
# A package manager that blocks is a fact of its own too: apt waits on the same
# lock dpkg-query does. Both are bounded, and a timeout says so by name.
#
# Something in the image holds the apt lock at boot and we do not yet know what:
# run 174 met "It is held by process 1440 (apt-get)" and run 176 met the same
# thing from pid 1666. 176 looked at the lock first and found it free, then lost
# the update to a holder that appeared in between - so a look at the lock before
# the update is a look at the wrong moment. The wait now happens at the update:
# name the holder, wait for it, and run the update again.
#
# The budgets are named here so the console's run budget in game-proof.sh can be
# chosen above their sum. Run 174 spent 2700s of console against 2700s of guest
# bounds, so the console always gave up first and the record blamed the guest.
apt_update_budget=300
apt_update_attempts=2
apt_lock_wait=180
apt_install_budget=1200
frame_budget=$(( 180 * 5 ))
guest_bounds=$(( apt_update_attempts * (apt_update_budget + apt_lock_wait) + apt_install_budget + frame_budget ))
note "this guest's own bounds: ${guest_bounds}s (apt update ${apt_update_attempts} x (${apt_update_budget} + ${apt_lock_wait}), install ${apt_install_budget}, frames ${frame_budget})"
apt_holders() {
  printf '   | apt processes at this moment (pid ppid elapsed command):\n'
  timeout 20 ps -eo pid,ppid,etimes,args 2>/dev/null \
    | grep -E '[a]pt-get|[a]pt install|[a]pt update|[d]pkg |[u]nattended' \
    | cut -c1-160 | sed 's/^/   | /' || printf '   | (nothing in this guest is running apt)\n'
  printf '   | running units whose name could be running apt:\n'
  timeout 20 systemctl list-units --type=service --state=running --no-pager --no-legend 2>/dev/null \
    | grep -iE 'apt|dpkg|unattended|packagekit|esm|update-notifier' | cut -c1-160 | sed 's/^/   | /' \
    || printf '   | (no running unit is named for apt)\n'
  for f in /var/lib/apt/lists/lock /var/lib/dpkg/lock /var/lib/dpkg/lock-frontend; do
    [ -e "$f" ] || continue
    timeout 10 fuser "$f" 2>/dev/null | tr -d ' ' | while read -r pid; do
      [ -n "$pid" ] || continue
      printf '   | %s held by pid %s (%s)\n' "$f" "$pid" \
        "$(tr -d '\0' < "/proc/$pid/cmdline" 2>/dev/null | cut -c1-120)"
      # A pid is not a name. Every run that costs an hour and says only
      # "something else did it" is an hour spent to learn nothing, so the unit is
      # read three ways: from the cgroup, from ps, and from systemd itself.
      printf '   |    unit, from its cgroup: %s\n' \
        "$(sed -n 's#.*/\([^/]*\.service\)$#\1#p; s#.*/\([^/]*\.scope\)$#\1#p' "/proc/$pid/cgroup" 2>/dev/null | head -1)"
      printf '   |    unit, from ps: %s\n' \
        "$(timeout 10 ps -o unit= -p "$pid" 2>/dev/null | tr -d ' ')"
      printf '   |    parent: pid %s (%s)\n' \
        "$(awk '{print $4}' "/proc/$pid/stat" 2>/dev/null)" \
        "$(tr -d '\0' < "/proc/$(awk '{print $4}' "/proc/$pid/stat" 2>/dev/null)/cmdline" 2>/dev/null | cut -c1-120)"
      timeout 20 systemctl status -n 0 --no-pager "$pid" 2>&1 | head -6 | sed 's/^/   |    /'
    done
  done
}
note "apt update begins $(date -u +%H:%M:%S)"
apt_holders >> "$share/game.log" 2>&1 || true
apt_ok=no
attempt=0
while [ "$attempt" -lt "$apt_update_attempts" ]; do
  attempt=$((attempt + 1))
  # The lock has to be free for fifteen seconds before this is worth running: one
  # look is what run 176 did, and the holder arrived right after it.
  for _ in 1 2 3; do
    if timeout 10 fuser /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend > /dev/null 2>&1; then
      note "the apt lock is held; naming the holder before the update"
      apt_holders >> "$share/game.log" 2>&1 || true
      break
    fi
    sleep 5
  done
  if run_with_heartbeat "apt-get update (attempt ${attempt})" \
      timeout -k 30 "$apt_update_budget" apt-get -o DPkg::Lock::Timeout="$apt_lock_wait" update -qq \
      > "$share/apt.log" 2>&1; then
    apt_ok=yes
    break
  fi
  if grep -qi 'could not get lock\|unable to lock' "$share/apt.log" 2>/dev/null; then
    note "apt update attempt ${attempt} met a lock; waiting up to ${apt_lock_wait}s for it, then running it again"
    apt_holders >> "$share/game.log" 2>&1 || true
    waited=0
    while [ "$waited" -lt "$apt_lock_wait" ]; do
      if timeout 10 fuser /var/lib/apt/lists/lock /var/lib/dpkg/lock-frontend > /dev/null 2>&1; then
        sleep 10
        waited=$((waited + 10))
      else
        break
      fi
    done
    note "waited ${waited}s for the apt lock"
    continue
  fi
  break
done
[ "$apt_ok" = yes ] || note "apt-get update did not finish cleanly after ${attempt} attempt(s); its own words are in apt.log"
note "apt install begins $(date -u +%H:%M:%S)"
run_with_heartbeat "the scaffolding install" \
  timeout -k 30 "$apt_install_budget" apt-get -o DPkg::Lock::Timeout="$apt_lock_wait" install -y -qq --no-install-recommends \
  xvfb imagemagick x11-utils mesa-utils libgl1-mesa-dri unzip file ca-certificates \
  >> "$share/apt.log" 2>&1 || fail "the scaffolding did not install, or it timed out after ${apt_install_budget}s; apt's own words are in apt.log"
for tool in Xvfb import compare convert glxinfo unzip; do
  command -v "$tool" > /dev/null || fail "$tool is missing after the scaffolding install"
done
fi
note "apt finished $(date -u +%H:%M:%S)"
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
  timeout 10 xdpyinfo -display :99 > /dev/null 2>&1 && break
  sleep 1
done
timeout 10 xdpyinfo -display :99 > /dev/null 2>&1 || fail "Xvfb did not come up on :99"
export LIBGL_ALWAYS_SOFTWARE=1
export MESA_LOADER_DRIVER_OVERRIDE=llvmpipe
export GALLIUM_DRIVER=llvmpipe
timeout 60 glxinfo -B 2>/dev/null | grep -E 'OpenGL renderer string|OpenGL vendor string' | sed 's/^ */   /' >> "$share/game.log"
timeout 60 glxinfo -B 2>/dev/null | grep -q 'llvmpipe' || fail "glxinfo does not say llvmpipe, so the software claim cannot be made"
note "software rendering: llvmpipe, as glxinfo printed"

say "start the game through the launcher's Proton path"
# umu refuses to run as root, and so does the Steam runtime it starts. A desktop
# user runs the launcher as themselves, so the game runs as one unprivileged
# user here too. The user is scaffolding, like Xvfb: the image does not ship it.
game_user=umu
timeout 20 id -u "$game_user" > /dev/null 2>&1 || timeout 60 useradd -m -U -s /bin/bash "$game_user"
game_home=$(timeout 20 getent passwd "$game_user" | cut -d: -f6)
[ -n "$game_home" ] || fail "$game_user has no home directory"
chown -R "$game_user:$game_user" "$share/game"
note "the game runs as $game_user, with $game_home as its home"

say "room for the runtime, which this guest does not have of its own"
# Run 179 reached the launcher and the launcher refused: "GE-Proton11-20 needs
# about 1714 MB free under /home/umu/.local/share/zient/proton and there is
# 617 MB". The live medium's writable layer is RAM-backed, so that number is a
# property of this harness, not of Zient - a shipped system has a disk under
# /home. The harness attaches one, game-proof.sh declares it, and it is mounted
# here at the launcher's own directory. Scaffolding, like Xvfb, and named as such.
note "free space before: $(df -h --output=avail "$game_home" 2>/dev/null | tail -1)"
# By serial, not by name: on the installed system the root disk is /dev/vda, and a
# scan that took the first block device would format the system under test. The
# host attaches the scratch disk with serial=zientscratch, which udev exposes as
# this path and nothing else.
scratch=/dev/disk/by-id/virtio-zientscratch
[ -b "$scratch" ] || scratch=""
if [ -n "$scratch" ]; then
  mkdir -p "$game_home/.local/share/zient"
  {
    echo "== the scratch disk the harness attached: $scratch"
    mkfs.ext4 -q -F "$scratch" 2>&1 || echo "mkfs said no"
    mount "$scratch" "$game_home/.local/share/zient" 2>&1 || echo "mount said no"
    chown -R "$game_user:$game_user" "$game_home/.local/share/zient" 2>&1 || true
    df -h "$game_home/.local/share/zient" 2>&1
  } > "$share/scratch.log" 2>&1
  if mountpoint -q "$game_home/.local/share/zient" 2>/dev/null; then
    note "the harness gave the guest $(df -h --output=avail "$game_home/.local/share/zient" 2>/dev/null | tail -1) at $game_home/.local/share/zient from $scratch, and the image does not ship that disk"
  else
    note "the scratch disk $scratch could not be mounted, so the runtime has only the live medium's own space; its own words are in scratch.log"
  fi
else
  note "no scratch disk was attached, so the runtime has only the live medium's own free space"
fi

game_log=$share/launcher.log
: > "$game_log"
su "$game_user" -c "HOME='$game_home' DISPLAY=:99 \
  zient-wine-run --proton '$share/game/chocolate-doom.exe' \
  -iwad '$share/game/freedoom1.wad' -nosound -nomouse -window" > "$game_log" 2>&1 &
game_pid=$!
note "launcher started $(date -u +%H:%M:%S), pid $game_pid, its output in launcher.log"

say "wait for a frame"
# The screen starts black, so the first screenshot with a meaningful number of
# lit pixels is the moment the game put something on it. Fifteen minutes,
# because the first run of this downloads GE-Proton and the Steam runtime - the
# guest has no cache and no GPU, so it is slower than the container proof.
shot() { timeout 60 import -display :99 -window root "$1" 2>/dev/null || return 1; }
lit() { timeout 60 convert "$1" -colorspace Gray -threshold 8% -format '%[fx:mean]' info: 2>/dev/null || echo 0; }
frame1=$share/frame1.png
frame2=$share/frame2.png
# The poll writes to a name of its own and frame1.png is made only when the lit
# fraction passes. Run 179 left a 233-byte blank frame named frame1.png on a run
# that proved nothing: a name is a claim, and an artifact that exists is read as
# evidence by anyone who did not watch it being written.
poll=$share/frame-poll.png
rm -f "$frame1" "$frame2" "$poll"
found=0
frame1_lit=0
for i in $(seq 1 $((frame_budget / 5))); do
  sleep 5
  if ! kill -0 "$game_pid" 2>/dev/null; then
    note "the launcher exited before any frame was drawn; its output follows"
    tail -40 "$game_log" | sed 's/^/   | /' >> "$share/game.log"
    rm -f "$poll"
    fail "the game did not start (see launcher.log)"
  fi
  shot "$poll" || continue
  share_lit=$(lit "$poll")
  case $((i % 3)) in 0) note "t=$((i * 5))s: lit fraction $share_lit" ;; esac
  if awk -v s="$share_lit" 'BEGIN { exit !(s > 0.02) }'; then
    found=1
    frame1_lit=$share_lit
    mv "$poll" "$frame1"
    note "frame1.png written at t=$((i * 5))s: lit fraction $frame1_lit"
    break
  fi
done
if [ "$found" != 1 ]; then
  tail -60 "$game_log" | sed 's/^/   | /' >> "$share/game.log"
  rm -f "$poll"
  fail "no frame after $((frame_budget / 60)) minutes; nothing lit above 0.02, and no frame1.png was written"
fi

sleep 8
shot "$frame2" || fail "the second screenshot failed"
changed=$(timeout 120 compare -metric AE "$frame1" "$frame2" null: 2>&1 | tr -dc '0-9' || true)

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
# The frame is what it is; what it is evidence for is narrower than the picture.
# Written last so the record ends on the limit rather than on the picture.
if [ "$apparmor_active" = no ]; then
  note "AppArmor is not active in this guest, so this frame is not evidence for an installed system"
  echo "umu-game-proof: AppArmor is not active in this guest, so this frame is not evidence for an installed system"
  echo "umu-game-proof: AppArmor is not active in this guest, so this frame is not evidence for an installed system" >> "$share/game.log"
fi
