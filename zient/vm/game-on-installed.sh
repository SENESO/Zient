#!/usr/bin/env bash
# The game proof on an installed system, on a copy of the installed disk.
#
#   sudo zient/vm/game-on-installed.sh <installed disk.qcow2>
#
# Why this exists: the live-medium proof is a rehearsal. It boots the ISO's
# squashfs with a writable overlay on the ISO's own kernel, reaches the network
# through QEMU's user-mode NAT, has no room to hold a Proton runtime, and runs
# with no AppArmor profiles loaded - so a green frame from it is green about a
# system nobody installs. This one boots the installed system: its own kernel,
# its own root filesystem, its own boot chain, its own AppArmor, real space.
#
# It runs on its own copy of the installed disk, because the harness installs
# scaffolding into it: Xvfb, ImageMagick, mesa-utils, x11-utils, unzip, file and
# ca-certificates, plus a unit that runs the proof at boot. The disk the greeter
# and Secure Boot frames come from is not touched, and this record says what was
# put on this copy.
#
# The guest half is zient/vm/game-in-guest.sh, unchanged: the same script the
# live proof runs, told that its scaffolding is already installed.
#
# What it proves when it passes: a Windows game drew two frames through Proton on
# an installed Zient, with no GPU, and the frames differ. What it does not prove:
# that any other game runs, or that a GPU behaves the same.
set -uo pipefail

disk=${1:-}
[ -n "$disk" ] || { echo "usage: game-on-installed.sh <installed disk.qcow2>"; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
work=${WORK:-$PWD/work-game-installed}
share=$work/share
out=$work/status.txt
bound=${GAME_BOUND:-3600}
mkdir -p "$work" "$share/game"
: > "$out"

say() { printf '== %s\n' "$*"; printf '== %s\n' "$*" >> "$out"; }
note() { printf '   %s\n' "$*"; printf '   %s\n' "$*" >> "$out"; }
fail() {
  printf 'installed-game-proof: %s\n' "$*"
  printf 'installed-game-proof: %s\n' "$*" >> "$out"
  exit 1
}

say "the disk, and its own copy"
if [ ! -s "$disk" ]; then
  fail "no installed disk was given, so nothing was booted and nothing is proven"
fi
copy=$work/disk-game.qcow2
rm -f "$copy"
cp "$disk" "$copy" || fail "the copy of the installed disk could not be made"
note "this runs on $copy, a copy of the installed disk"
note "the disk the greeter and Secure Boot frames come from is not touched by this proof"

say "the game, and its free content"
if ! sh "$here/fetch-game.sh" "$share/game" >> "$out" 2>&1; then
  fail "the game or its content could not be fetched or did not match its pinned hash; its own words are above"
fi
note "chocolate-doom.exe and freedoom1.wad are the pinned files"
cp "$here/game-in-guest.sh" "$share/game-in-guest.sh"
cp "$here/read-package.sh" "$share/read-package.sh"
cp "$here/require-network.sh" "$share/require-network.sh"
chmod 755 "$share/game-in-guest.sh"
note "the guest half, and the two readers it uses, are on the share the guest mounts"

say "the scaffolding, installed into this copy before it boots"
# In a chroot rather than in the running guest: it is faster, it needs no network
# at boot, and it cannot be blocked by whatever holds the apt lock on that boot.
attach() {
  modprobe nbd max_part=8 > /dev/null 2>&1 || true
  attempt=1
  while [ "$attempt" -le 3 ]; do
    if qemu-nbd -c /dev/nbd0 "$1" >> "$out" 2>&1; then
      sleep 3
      return 0
    fi
    echo "   attach attempt $attempt failed; the device may not be released yet" >> "$out"
    qemu-nbd -d /dev/nbd0 >> "$out" 2>&1 || true
    sleep 1
    attempt=$((attempt + 1))
  done
  echo "   the copy could not be attached after three attempts, so nothing could be mounted" >> "$out"
  return 1
}
detach() { qemu-nbd -d /dev/nbd0 >> "$out" 2>&1 || true; }
# qemu-nbd -d returns as soon as the device is detached, and the process behind it
# can still hold the image for a moment after that. Run 204's boot then failed with
# 'Failed to get "write" lock' on disk-game.qcow2 and the harness could only say
# "qemu exited before the installed system started". So the image is waited for,
# and when it is still held the holder is named instead of the question being asked.
holder_of() {
  if command -v fuser > /dev/null 2>&1; then
    fuser -v "$1" 2>&1 | sed 's/^/   | /'
  else
    echo "   | no fuser on this runner, so the holder of $1 cannot be named"
  fi
}
wait_released() {
  waited=0
  while [ "$waited" -lt "${2:-10}" ]; do
    if ! fuser "$1" > /dev/null 2>&1; then
      [ "$waited" -gt 0 ] && echo "   the image was released after ${waited}s" >> "$out"
      return 0
    fi
    sleep 1
    waited=$((waited + 1))
  done
  echo "   $1 is still held after ${2:-10}s; who holds it:" >> "$out"
  holder_of "$1" >> "$out" 2>&1
  return 1
}
mnt=/mnt/gamedisk
attach "$copy"
part=""
for candidate in /dev/nbd0p1 /dev/nbd0p2 /dev/nbd0p3 /dev/nbd0p4; do
  [ -e "$candidate" ] || continue
  mkdir -p "$mnt"
  mount -o rw "$candidate" "$mnt" 2>/dev/null || continue
  if [ ! -d "$mnt/etc" ] && [ -d "$mnt/@/etc" ]; then
    umount "$mnt" || true
    mount -o rw,subvol=@ "$candidate" "$mnt" 2>/dev/null || true
  fi
  if [ -d "$mnt/etc" ]; then part=$candidate; break; fi
  umount "$mnt" || true
done
if [ -z "$part" ]; then
  detach
  fail "the copy of the installed disk has no root filesystem this script could mount, so nothing was installed and nothing was booted"
fi
note "root filesystem on $part, mounted read-write"
for dir in dev dev/pts proc sys; do mount --bind "/$dir" "$mnt/$dir" 2>/dev/null || true; done
cp /etc/resolv.conf "$mnt/etc/resolv.conf.zient-harness" 2>/dev/null || true
mount --bind /etc/resolv.conf "$mnt/etc/resolv.conf" 2>/dev/null || true
note "the packages this copy will get: xvfb imagemagick x11-utils mesa-utils libgl1-mesa-dri unzip file ca-certificates"
if ! chroot "$mnt" /bin/sh -c 'apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends xvfb imagemagick x11-utils mesa-utils libgl1-mesa-dri unzip file ca-certificates' >> "$out" 2>&1; then
  for dir in dev/pts dev proc sys; do umount "$mnt/$dir" 2>/dev/null || true; done
  umount "$mnt" 2>/dev/null || true
  detach
  fail "the scaffolding did not install into the copy; apt's own words are above"
fi
for tool in Xvfb import compare convert glxinfo unzip; do
  if ! chroot "$mnt" /bin/sh -c "command -v $tool" > /dev/null 2>&1; then
    for dir in dev/pts dev proc sys; do umount "$mnt/$dir" 2>/dev/null || true; done
    umount "$mnt" 2>/dev/null || true
    detach
    fail "$tool is not in the copy after the install, so the scaffolding claim is false"
  fi
done
note "the scaffolding is in the copy, checked by command -v inside its own chroot"

say "the unit that runs the proof in the installed system"
mkdir -p "$mnt/usr/local/sbin" "$mnt/etc/systemd/system/multi-user.target.wants"
cp "$here/zient-game-proof.sh" "$mnt/usr/local/sbin/zient-game-proof.sh"
cp "$here/zient-game-proof.service" "$mnt/etc/systemd/system/zient-game-proof.service"
link=$mnt/etc/systemd/system/multi-user.target.wants/zient-game-proof.service
ln -sf /etc/systemd/system/zient-game-proof.service "$link"
# The enable link is the only thing that makes the unit run, and until now it was
# the one part of this scaffolding that was written and never read back. Run 190
# printed the script and the unit, the link was not there, and the run then waited
# the full bound for a machine that had nothing to do: an hour of a queue spent on
# a three-second check. So the link is listed with the other two files and the job
# stops here if it is missing.
ls -l "$mnt/usr/local/sbin/zient-game-proof.sh" "$mnt/etc/systemd/system/zient-game-proof.service" "$link" >> "$out" 2>&1 || true
ls -l "$mnt/etc/systemd/system/multi-user.target.wants" >> "$out" 2>&1 || true
if [ ! -L "$link" ]; then
  for dir in dev/pts dev proc sys; do umount "$mnt/$dir" 2>/dev/null || true; done
  umount "$mnt" 2>/dev/null || true
  detach
  fail "the enable link $link is not on the disk, so the unit would never run and the boot would be a silent wait for a machine with nothing to do. Nothing was booted"
fi
note "two files and one enable link, all named above; the shipped image does not carry them"
for dir in dev/pts dev proc sys; do umount "$mnt/$dir" 2>/dev/null || true; done
umount "$mnt" 2>/dev/null || true
detach

say "boot the installed system with the share attached"
wait_released "$copy" 10 || note "the copy is still held; qemu may fail to take its lock, and who holds it is above"
code=$(ls /usr/share/OVMF/OVMF_CODE_4M.fd 2>/dev/null || ls /usr/share/OVMF/OVMF_CODE.fd)
cp "$(ls /usr/share/OVMF/OVMF_VARS_4M.fd 2>/dev/null || ls /usr/share/OVMF/OVMF_VARS.fd)" "$work/OVMF_VARS-game.fd"
: > "$share/game.log"
rm -f "$share/frame1.png" "$share/frame2.png" "$share/frame-poll.png"
boot="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 \
  -vga none -device virtio-gpu-pci \
  -drive if=pflash,format=raw,readonly=on,file=$code \
  -drive if=pflash,format=raw,file=$work/OVMF_VARS-game.fd \
  -drive file=$copy,if=none,id=disk0,format=qcow2 -device virtio-blk-pci,drive=disk0 \
  -fsdev local,id=zient,path=$share,security_model=none \
  -device virtio-9p-pci,fsdev=zient,mount_tag=zient \
  -nic user,model=virtio-net-pci \
  -serial file:$work/serial-installed-game.log \
  -serial file:$work/serial-game-log.txt -pidfile $work/qemu-game.pid"
printf '%s\n' "$boot" | tr -s ' ' > "$work/qemu-line.txt"
sh -c "$boot" > "$work/qemu.log" 2>&1 &
sleep 5
if [ ! -s "$work/qemu-game.pid" ] || ! kill -0 "$(cat "$work/qemu-game.pid")" 2>/dev/null; then
  cat "$work/qemu.log" >> "$out" 2>&1 || true
  # A lock failure says what failed and not who held it. Name the holder.
  echo "   who holds $copy at the moment the boot failed:" >> "$out"
  holder_of "$copy" >> "$out" 2>&1
  echo "   who holds /dev/nbd0:" >> "$out"
  holder_of /dev/nbd0 >> "$out" 2>&1
  fail "qemu exited before the installed system started"
fi
note "qemu pid $(cat "$work/qemu-game.pid"), serial in serial-installed-game.log, the guest's own log growing in the share"

say "wait for the guest to finish, up to ${bound}s"
waited=0
while [ "$waited" -lt "$bound" ]; do
  if grep -q 'ZIENT-GUEST-EXIT=' "$share/guest-console.log" 2>/dev/null; then
    note "the guest wrote its exit marker after ${waited}s"
    break
  fi
  if ! kill -0 "$(cat "$work/qemu-game.pid")" 2>/dev/null; then
    note "the machine stopped after ${waited}s"
    break
  fi
  sleep 10
  waited=$((waited + 10))
  if [ $((waited % 300)) -eq 0 ]; then
    note "${waited}s: still running; the last thing the guest wrote is '$(tail -1 "$share/game.log" 2>/dev/null | cut -c1-100)'"
  fi
done
if kill -0 "$(cat "$work/qemu-game.pid")" 2>/dev/null; then
  note "the guest had not finished after ${bound}s, so the machine was stopped"
  kill "$(cat "$work/qemu-game.pid")" 2>/dev/null || true
fi
sleep 5

say "the log the guest wrote on its second serial port, which needs no mount"
# The disk log needs the copy mounted again, and mounting the copy again needs nbd,
# and nbd is not reliable in these jobs: run 200 listed the enable link correctly,
# the guest wrote nothing for an hour, and the read-back failed with
# "/dev/nbd0 disconnected" and "the copy's root filesystem could not be mounted
# again, so the disk log was not read". So the wrapper writes the same lines to a
# second serial port as well - ttyS1, which the shipped zient-watch does not own -
# and qemu puts them straight into a file on the runner. No nbd, no mount, nothing
# that can be unavailable.
if [ -s "$work/serial-game-log.txt" ]; then
  echo "   -- the guest's own account, from its second serial port" >> "$out"
  sed 's/^/   | /' "$work/serial-game-log.txt" >> "$out"
else
  note "the guest wrote nothing on its second serial port either, so the unit did not start at all"
fi

say "the disk's own log, which is the only channel that survives this proof's silence"
# The installed system runs zient-watch, which owns ttyS0 from about one second in,
# so this proof never sees its own boot messages on the console: a machine that
# started the unit and a machine that never did look identical from here. The
# wrapper writes to /var/log/installed-game-proof.log on the disk before it touches
# the share, and this reads it back. Three states that were reported as one become
# three records: no file at all (the unit never started), a file that stops at the
# mount (the unit started and the share failed), and a file with the exit code (the
# proof ran and said how it ended).
attach "$copy"
mkdir -p "$mnt"
if mount -o ro "$part" "$mnt" 2>/dev/null \
   || mount -o ro,noload "$part" "$mnt" 2>/dev/null \
   || { umount "$mnt" 2>/dev/null || true; mount -o ro,subvol=@ "$part" "$mnt" 2>/dev/null; } \
   || { umount "$mnt" 2>/dev/null || true; mount -o ro,noload,subvol=@ "$part" "$mnt" 2>/dev/null; }; then
  if [ -s "$mnt/var/log/installed-game-proof.log" ]; then
    echo "   -- /var/log/installed-game-proof.log, read back from the disk" >> "$out"
    sed 's/^/   | /' "$mnt/var/log/installed-game-proof.log" >> "$out"
  else
    note "the disk carries no /var/log/installed-game-proof.log, so the unit never started at all"
  fi
  umount "$mnt" 2>/dev/null || true
else
  note "the copy's root filesystem could not be mounted again, so the disk log was not read"
fi
detach

say "what came back"
for frame in frame1.png frame2.png; do
  if [ -s "$share/$frame" ]; then
    note "$frame: $(stat -c%s "$share/$frame") bytes"
  else
    note "$frame: absent"
  fi
done
if [ -s "$share/game.log" ]; then
  echo "   -- the guest's own log, last 60 lines" >> "$out"
  tail -60 "$share/game.log" | sed 's/^/   | /' >> "$out"
fi
if [ -s "$share/guest-console.log" ]; then
  echo "   -- what the guest printed on its own console, last 40 lines" >> "$out"
  tail -40 "$share/guest-console.log" | sed 's/^/   | /' >> "$out"
fi

say "verdict"
if grep -q 'umu-game-proof: a game ran on the image' "$share/game.log" 2>/dev/null; then
  note "the guest reported a game ran"
else
  fail "the guest did not report a game running; the reason is in game.log and guest-console.log above"
fi
[ -s "$share/frame1.png" ] && [ -s "$share/frame2.png" ] \
  || fail "the guest reported success but one of the two frames is missing, so this proves nothing"
lit1=$(convert "$share/frame1.png" -colorspace Gray -threshold 8% -format '%[fx:mean]' info: 2>/dev/null || echo 0)
lit2=$(convert "$share/frame2.png" -colorspace Gray -threshold 8% -format '%[fx:mean]' info: 2>/dev/null || echo 0)
changed=$(compare -metric AE "$share/frame1.png" "$share/frame2.png" null: 2>&1 | tr -dc '0-9' || true)
note "frame1 lit fraction $lit1, frame2 lit fraction $lit2, ${changed:-0} pixels between them"
awk -v a="$lit1" -v b="$lit2" 'BEGIN { exit !(a > 0.02 && b > 0.02) }' \
  || fail "a frame is not lit above 0.02 (frame1 $lit1, frame2 $lit2), so a picture of a black screen is not evidence"
[ "${changed:-0}" -gt 0 ] 2>/dev/null \
  || fail "the two frames are identical, so this proves a still image and not a running game"
note "a Windows game drew two frames through Proton on an installed Zient, with no GPU"
printf 'installed-game-proof: a game ran on the installed system\n' | tee -a "$out"
exit 0
