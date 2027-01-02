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
  echo "== which profile fails to load, asked of the parser rather than guessed"
  # The journal says "There was an error while loading profiles from
  # /etc/apparmor.d" and "At least one profile failed to load". It does not say
  # which one, and a name inferred from that line would be an inference. So each
  # profile is compiled and not loaded: apparmor_parser -Q skips the kernel load
  # and -T skips the cache, so nothing is written and nothing is enforced.
  #
  # The control profile below is ours and must compile. If the flags mean
  # something else on this parser, the control is refused and the record says so
  # instead of printing a count that means nothing.
  if command -v apparmor_parser > /dev/null 2>&1; then
    printf 'profile zient-dry-run /does/not/exist {}\n' > /tmp/zient-dry-run.profile
    if ctl=$(timeout 20 apparmor_parser -Q -T /tmp/zient-dry-run.profile 2>&1); then
      asked=0; failed=0; stopped=no
      deadline=$(( $(date +%s) + 240 ))
      for p in /etc/apparmor.d/*; do
        [ -f "$p" ] || continue
        if [ "$(date +%s)" -ge "$deadline" ]; then
          echo "   stopped after 240s with ${asked} profile(s) asked; the rest were not asked"
          stopped=yes
          break
        fi
        asked=$((asked + 1))
        if ! perr=$(timeout 10 apparmor_parser -Q -T "$p" 2>&1); then
          failed=$((failed + 1))
          printf '   FAILS: %s\n' "${p#/etc/apparmor.d/}"
          printf '%s\n' "$perr" | head -8 | sed 's/^/      /'
        fi
      done
      echo "   profiles asked: ${asked}, profiles that fail to compile: ${failed}"
      [ "$stopped" = no ] || echo "   the count is over the profiles that were asked, not over the whole directory"
    else
      echo "   apparmor_parser would not run with -Q -T on a control profile, so no profile is named here; its own words:"
      printf '%s\n' "$ctl" | head -5 | sed 's/^/      /'
    fi
    rm -f /tmp/zient-dry-run.profile
  else
    echo "   apparmor_parser is not on this system, so the failing profile cannot be named from here"
  fi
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
# The unit, kept apart from the profiles. On this image the profiles are loaded
# and the unit still reports failed. A service that says failed on every boot is
# a defect to fix whether or not its work got done, so it gets its own line here
# and its own fix; it does not decide the game's verdict.
apparmor_unit=$(systemctl is-active apparmor.service 2>/dev/null || true)
case $apparmor_unit in
  active) note "apparmor.service: active" ;;
  *) note "product defect: apparmor.service is ${apparmor_unit:-unreadable} while ${apparmor_profiles} profiles are loaded anyway; the journal's own reason, and the profile that fails to compile, are in apparmor.log" ;;
esac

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
# apt.log is the record of every attempt, in order, and it is appended to rather
# than rewritten: run 185's retry truncated the attempt that failed, so the file
# a reader opened could not say why anything failed, and the note beside it named
# a lock the file no longer showed.
: > "$share/apt.log"
# Ours, and ours to answer for: this proof masks packagekit on the console
# (live-cmdline.sh), and apt's /etc/apt/apt.conf.d/20packagekit post-invoke hook
# then cannot reach it. Run 185's apt.log opens with the GDBus line about the
# masked unit and apt exits 100 - so a reader takes 100 for a failed update when
# the update worked. The hook is dropped here, and the note says whose it was.
if [ -e /etc/apt/apt.conf.d/20packagekit ]; then
  rm -f /etc/apt/apt.conf.d/20packagekit
  note "the packagekit hook /etc/apt/apt.conf.d/20packagekit is dropped in this guest: the proof masks packagekit, and that hook makes apt exit 100 after an update that succeeded"
else
  note "this image carries no /etc/apt/apt.conf.d/20packagekit, so apt's exit code is its own"
fi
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
  # Each attempt writes its own file, and that file is then copied into apt.log
  # under a heading. The attempt's words are what decides what happened, so they
  # survive the attempt that follows it.
  attempt_log=$share/apt-update-$attempt.log
  if run_with_heartbeat "apt-get update (attempt ${attempt})" \
      timeout -k 30 "$apt_update_budget" apt-get -o DPkg::Lock::Timeout="$apt_lock_wait" update -qq \
      > "$attempt_log" 2>&1; then
    rc=0
  else
    rc=$?
  fi
  {
    echo "== apt-get update (attempt ${attempt}) at $(date -u +%H:%M:%S): exit ${rc}"
    sed 's/^/   | /' "$attempt_log"
  } >> "$share/apt.log"
  if [ "$rc" -eq 0 ]; then
    apt_ok=yes
    break
  fi
  if grep -qi 'could not get lock\|unable to lock' "$attempt_log" 2>/dev/null; then
    note "apt update attempt ${attempt} met a lock, and its own words are kept in apt.log; waiting up to ${apt_lock_wait}s for it, then running it again"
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
  note "apt update attempt ${attempt} exited ${rc} and its own words do not mention a lock, so no lock is claimed; they are in apt.log"
  break
done
if [ "$apt_ok" = yes ]; then
  note "apt update finished cleanly on attempt ${attempt} of ${apt_update_attempts}; every attempt's own words are in apt.log, in order"
else
  note "apt-get update did not finish cleanly after ${attempt} attempt(s), and the reason is each attempt's own words in apt.log"
fi
note "apt install begins $(date -u +%H:%M:%S)"
install_log=$share/apt-install.log
if run_with_heartbeat "the scaffolding install" \
  timeout -k 30 "$apt_install_budget" apt-get -o DPkg::Lock::Timeout="$apt_lock_wait" install -y -qq --no-install-recommends \
  xvfb imagemagick x11-utils mesa-utils libgl1-mesa-dri unzip file ca-certificates \
  > "$install_log" 2>&1; then
  install_rc=0
else
  install_rc=$?
fi
{
  echo "== apt-get install at $(date -u +%H:%M:%S): exit ${install_rc}"
  sed 's/^/   | /' "$install_log"
} >> "$share/apt.log"
[ "$install_rc" -eq 0 ] || fail "the scaffolding did not install, or it timed out after ${apt_install_budget}s; apt's own words are in apt.log under the install heading"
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
  mkdir -p "$game_home/.local/share"
  # Before the mount, not after: mkdir -p above runs as root, so if .local or
  # .local/share did not exist yet they belong to root, and the launcher's own
  # mkdir of .local/share/umu is then refused. Run 185 died exactly there -
  # PermissionError: [Errno 13] '/home/umu/.local/share/umu' - after the space
  # problem it was sent to fix. Chowning only the zient directory under them, as
  # this script did, leaves the parents root's and the launcher cannot run.
  chown -R "$game_user:$game_user" "$game_home/.local" 2>&1 || true
  # The mount point is .local/share, not .local/share/zient. Run 190 showed why:
  # our launcher keeps GE-Proton under .local/share/zient, but umu keeps its own
  # Steam runtime under .local/share/umu, and with only the zient directory on the
  # scratch disk umu's download hit the live medium's RAM overlay and died with
  # "[Errno 28] No space left on device" while fetching steamrt4 - then failed on
  # the missing toolmanifest.vdf that download would have written. Both live under
  # .local/share, so that is what the scratch disk carries.
  {
    echo "== the scratch disk the harness attached: $scratch"
    mkfs.ext4 -q -F "$scratch" 2>&1 || echo "mkfs said no"
    mount "$scratch" "$game_home/.local/share" 2>&1 || echo "mount said no"
    chown -R "$game_user:$game_user" "$game_home/.local/share" 2>&1 || true
    ls -ld "$game_home" "$game_home/.local" "$game_home/.local/share" 2>&1
    df -h "$game_home/.local/share" 2>&1
  } > "$share/scratch.log" 2>&1
  if mountpoint -q "$game_home/.local/share" 2>/dev/null; then
    note "the harness gave the guest $(df -h --output=avail "$game_home/.local/share" 2>/dev/null | tail -1) at $game_home/.local/share from $scratch, and the image does not ship that disk; the launcher's own directory and umu's Steam runtime both live there"
  else
    note "the scratch disk $scratch could not be mounted, so the runtime has only the live medium's own space; its own words are in scratch.log"
  fi
else
  note "no scratch disk was attached, so the runtime has only the live medium's own free space"
fi
# Whether the game user can write under .local/share is asked as that user, before
# the launcher runs, so an ownership mistake in this harness is named as the
# harness's and not left to arrive as the launcher's own failure five minutes
# later. Both directories the launcher and umu need are named.
# tmp is the third directory umu needs: it extracts the runtime through a temp
# directory before moving the tree into place, and a temp directory on the live
# medium's RAM overlay is the same 626 MB that was too small in the first place.
if su "$game_user" -c "mkdir -p '$game_home/.local/share/zient' '$game_home/.local/share/umu' '$game_home/.local/share/tmp'" > /dev/null 2>&1; then
  note "the game user can create the three directories it needs under .local/share: zient for the launcher, umu for its runtime, tmp for the extraction"
else
  fail "the game user cannot create its own directories under $game_home/.local/share, so the launcher cannot keep its state: this is the harness's own ownership, not the image's, and scratch.log names who owns what"
fi
# The space question, asked where umu will actually write. A disk mounted in the
# wrong place is worse than no disk: it answers the free-space question with a
# number that belongs to another directory.
note "free space under .local/share, where umu writes: $(df -h --output=avail "$game_home/.local/share" 2>/dev/null | tail -1)"

say "the game on the guest's own disk, not on the share"
# Proton refuses to launch from the share. Run 198's launcher log says it in its own
# words: "Proton: Error: unable to use parent for game drive, path /mnt", then
# "Executable is a unix path, launching with 'umu.exe'", then exit 247 with no wine
# output at all. So the two files are copied onto the guest's disk - the scratch
# disk, which has 7.4G - and the launcher is given that path. A proof about running
# a game should not depend on a 9p mount in the first place.
game_dir=$game_home/.local/share/game
mkdir -p "$game_dir"
cp "$share/game/chocolate-doom.exe" "$share/game/freedoom1.wad" "$game_dir"/ 2>&1 | sed 's/^/   /' >> "$share/game.log"
chown -R "$game_user:$game_user" "$game_dir" 2>&1 || true
if [ ! -s "$game_dir/chocolate-doom.exe" ] || [ ! -s "$game_dir/freedoom1.wad" ]; then
  fail "the game could not be staged onto the guest's disk, so the launcher was not asked to run it"
fi
note "the game is staged at $game_dir on the guest's disk, with $(df -h --output=avail "$game_dir" 2>/dev/null | tail -1) free beside it"

game_log=$share/launcher.log
: > "$game_log"
# TMPDIR is named for the same reason the scratch disk is: umu extracts through a
# temp directory, and the default one is on the live medium's RAM overlay.
su "$game_user" -c "HOME='$game_home' TMPDIR='$game_home/.local/share/tmp' DISPLAY=:99 \
  zient-wine-run --proton '$game_dir/chocolate-doom.exe' \
  -iwad '$game_dir/freedoom1.wad' -nosound -nomouse -window" > "$game_log" 2>&1 &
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
# A defect in the reporting path is its own line, not a traceback for the reader to
# decode. The cause was ours and it is fixed: apport reads os-release ID plus every
# ID_LIKE token and answers apt_dpkg only when "debian" is among them, and our
# ID_LIKE named only "ubuntu pop" while both of our parents name debian. umu never
# reads os-release at all. With ID_LIKE="ubuntu pop debian" apport answers apt_dpkg
# and this line should never appear again - it stays because a run built before the
# fix can still show it, and because the words a person sees come from apport's
# excepthook and replace the reason their game failed with a request for a file
# they cannot fix.
# Why a launcher failure is a fact and not a number. Run 198 exited 247 with no
# wine output: that could be the unix-path launch failing exactly as Proton warned,
# or the process being killed in a 4 GB emulated guest while it built a prefix. The
# kernel says which when it kills something, memory says whether it was close, and
# umu writes its own logs that this record did not carry at all.
launcher_failure_evidence() {
  {
    echo "== the kernel's own record, which is where an out-of-memory kill names its victim"
    dmesg 2>/dev/null | tail -40
    echo "== memory at this moment"
    free -m 2>/dev/null || head -5 /proc/meminfo 2>/dev/null
    echo "== umu's own logs"
    umu_logs=$(ls -1 "$game_home"/.local/share/umu/*.log 2>/dev/null || true)
    if [ -n "$umu_logs" ]; then
      for f in $umu_logs; do
        echo "-- $f (last 60 lines)"
        tail -60 "$f"
      done
    else
      echo "(no log under $game_home/.local/share/umu)"
    fi
    echo "== the prefix Proton built, if it built one"
    ls -1 "$game_home/.local/share/zient/wine/prefixes" 2>/dev/null || echo "(no prefix directory)"
  } >> "$share/game.log" 2>&1
}
umu_defect_line() {
  [ -f "$game_log" ] || return 0
  grep -qi 'Could not determine system package manager' "$game_log" || return 0
  note "product defect, and not the game's: apport cannot name this system's package manager from /etc/os-release, so when the launcher fails the reporting path fails too and the words a person sees ask them to supply /etc/os-release - a file they cannot fix - instead of saying why their game failed. apport reads ID plus every ID_LIKE token and wants \"debian\" among them; our ID_LIKE is \"ubuntu pop debian\" since the identity fix, so a run that still shows this is on an image built before it"
}
for i in $(seq 1 $((frame_budget / 5))); do
  sleep 5
  if ! kill -0 "$game_pid" 2>/dev/null; then
    note "the launcher exited before any frame was drawn; its output follows"
    launcher_failure_evidence
    umu_defect_line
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
  launcher_failure_evidence
  umu_defect_line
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
