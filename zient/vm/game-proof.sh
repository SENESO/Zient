#!/usr/bin/env bash
# Prove a Windows game runs on the system the image ships, not in a container.
#
#   sudo zient/vm/game-proof.sh <path to our ISO>
#
# What this is for: the container proof shows the launcher, umu and Proton fit
# together in a container we control. It is a rehearsal. This one boots the ISO
# that was just built, in the same QEMU harness the build already uses, and runs
# the game on that system's own kernel and root filesystem. A frame from here is
# a frame on Zient.
#
# The guest has no desktop: the image boots to a greeter and nothing can log in
# for it. So the medium's own kernel is booted with a serial console and
# multi-user.target, the work happens over that console, and the frames come
# back through a 9p share. Everything the test installs inside the guest - Xvfb,
# ImageMagick, the game user - is scaffolding and the report says so; the
# launcher, umu, the runtimes and the kernel are the image's own.
set -euo pipefail

iso=${1:?usage: game-proof.sh <path to our ISO>}
[ -f "$iso" ] || { echo "umu-game-proof: no such ISO: $iso" >&2; exit 1; }
iso=$(cd "$(dirname "$iso")" && pwd)/$(basename "$iso")

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
work=${WORK:-$PWD/work-game}
share=$work/share
mkdir -p "$share/game"

say() { echo "== $*"; }
note() { echo "   $*"; }
fail() { echo "umu-game-proof: $*" >&2; exit 1; }

say "the medium"
note "$(basename "$iso"), $(stat -c%s "$iso") bytes"
note "sha256 $(sha256sum "$iso" | cut -d' ' -f1)"

say "what the medium carries"
mkdir -p "$work/iso" "$work/root"
mount -o loop,ro "$iso" "$work/iso" || fail "the ISO did not mount"
# A for-loop over the candidates and a -f test, not `ls ... | head -1`: under
# pipefail, ls exits 2 for the path that does not exist, the pipeline carries
# that status, the assignment fails and set -e takes the whole run with it -
# which is what build 147 did on this line before it could say anything.
squash=""
for candidate in "$work/iso/casper/filesystem.squashfs" "$work/iso/live/filesystem.squashfs"; do
  if [ -f "$candidate" ]; then squash=$candidate; break; fi
done
if [ -z "$squash" ]; then umount "$work/iso" || true; fail "no filesystem.squashfs on the medium"; fi
mount -o loop,ro "$squash" "$work/root" || { umount "$work/iso"; fail "the squashfs did not mount"; }
note "$(head -1 "$work/root/etc/os-release" 2>/dev/null || echo '(no os-release)')"
# Run 163 printed "zient-wine: not installed" over an image whose own apt-proof.txt
# shows zient-wine 11.0-zient6 installed. The reader was right; it never ran. The
# file was not executable in git, the call swallowed the error with 2>/dev/null,
# and "not installed" covered for a check that did not happen. Three things here
# now: the reader runs through sh whatever its mode, a status file that is not
# there fails the proof, and a reader that does not run fails the proof. Only the
# reader itself may say a package is not installed.
status_file=$work/root/var/lib/dpkg/status
if [ ! -f "$status_file" ]; then
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the image carries no /var/lib/dpkg/status, so its packages cannot be read at all"
fi
note "the image's own dpkg status lists $(grep -c '^Package:' "$status_file" || echo 0) packages"
for package in zient-wine zient-wine-runtimes python3-umu-launcher; do
  if ! version=$(sh "$here/../ci/dpkg-version.sh" "$status_file" "$package"); then
    umount "$work/root" || true
    umount "$work/iso" || true
    fail "the version reader did not run for $package; this is not the same as the package being absent"
  fi
  note "$package: $version"
done
kernel=""; initrd=""
for folder in casper live; do
  if [ -d "$work/iso/$folder" ]; then
    for candidate in "$work/iso/$folder"/vmlinuz*; do
      if [ -f "$candidate" ]; then kernel=$candidate; break; fi
    done
    for candidate in "$work/iso/$folder"/initrd*; do
      if [ -f "$candidate" ]; then initrd=$candidate; break; fi
    done
  fi
  [ -n "$kernel" ] && [ -n "$initrd" ] && break
done
[ -n "$kernel" ] && [ -n "$initrd" ] || {
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the medium carries no kernel and initrd to boot"
}
note "kernel $(basename "$kernel"), initrd $(basename "$initrd")"
# Run 156 handed qemu a path inside the ISO mount and unmounted the ISO first, so
# qemu could not open the kernel the script had just found: "could not open kernel
# file '.../work-game/iso/casper/vmlinuz.efi': No such file or directory", and the
# guest never started. Take both files out of the mount while it is still there,
# and stop if either copy is missing - the guest must never start from a kernel we
# did not verify we had.
cp "$kernel" "$work/vmlinuz" || {
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the medium's kernel did not copy out of the mount"
}
cp "$initrd" "$work/initrd" || {
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the medium's initrd did not copy out of the mount"
}
[ -s "$work/vmlinuz" ] && [ -s "$work/initrd" ] || {
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the copies of the medium's kernel and initrd are empty"
}
kernel=$work/vmlinuz
initrd=$work/initrd
note "booting the copies: $kernel ($(stat -c%s "$kernel") bytes), $initrd ($(stat -c%s "$initrd") bytes)"
# The command line comes from the medium's own boot config, not from this
# script's memory of the base. Run 163 booted with a hardcoded "boot=casper",
# which is what config/pop-os/22.04.mk and 24.04.mk carry; the 26.04 tree boots
# with dracut's live module, so the guest's initrd went looking for a root that
# was not there, fell into the dracut emergency shell, and never reached a
# prompt. The medium already knows how it boots. Read it there.
boot_cfg=""
while IFS= read -r candidate; do
  [ -n "$candidate" ] || continue
  if grep -q '^[[:space:]]*linux[[:space:]]' "$candidate" 2>/dev/null; then boot_cfg=$candidate; break; fi
done <<BOOTCFG
$(find "$work/iso" -type f \( -name grub.cfg -o -name loopback.cfg \) 2>/dev/null || true)
BOOTCFG
if [ -z "$boot_cfg" ]; then
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the medium carries no boot config with a kernel line, so its own command line cannot be read"
fi
# The instrumented units are masked by the names the image actually carries,
# read from its own systemd directory while it is still mounted. Run 168 masked
# zient-probe.service and the probe ran anyway: the image starts it from
# zient-probe-late.timer, and its output kept the console busy enough that the
# debug shell's prompt was never seen, so the guest script never started.
extra_masks=""
for unit in \
  "$work/root"/etc/systemd/system/zient-*.service "$work/root"/etc/systemd/system/zient-*.timer "$work/root"/etc/systemd/system/zient-*.path \
  "$work/root"/usr/lib/systemd/system/zient-*.service "$work/root"/usr/lib/systemd/system/zient-*.timer "$work/root"/usr/lib/systemd/system/zient-*.path; do
  [ -e "$unit" ] || continue
  extra_masks="$extra_masks systemd.mask=$(basename "$unit")"
done
# One mask per unit name, however many directories the image lists it in: a unit
# a package ships lives in /usr/lib/systemd/system, and one pulled in by a
# dependency rather than enabled sits only there. *.path units are masked too -
# they start their service without a wants/ symlink anywhere.
extra_masks=$(printf '%s\n' $extra_masks | sort -u | tr '\n' ' ')
note "instrumented units masked off the console:$extra_masks"
if ! append=$(EXTRA_MASKS="$extra_masks" sh "$here/live-cmdline.sh" "$boot_cfg"); then
  umount "$work/root" || true
  umount "$work/iso" || true
  fail "the medium's command line could not be read from $boot_cfg"
fi
note "boot config $boot_cfg"
note "command line $append"
umount "$work/root" || true
umount "$work/iso" || true

say "the game, and its free content"
# The same two files the container proof uses, pinned to the same digests, so a
# frame here and a frame there are the same game.
if [ ! -f "$share/game/chocolate-doom.exe" ]; then
  curl -fsSL -o "$work/doom.zip" \
    https://github.com/chocolate-doom/chocolate-doom/releases/download/chocolate-doom-3.0.1/chocolate-doom-3.0.1-win32.zip
  unzip -q -o "$work/doom.zip" -d "$work/doom"
  found=$(find "$work/doom" -name 'chocolate-doom.exe' -print -quit 2>/dev/null || true)
  [ -n "$found" ] || fail "the Chocolate Doom archive has no chocolate-doom.exe"
  cp "$found" "$share/game/chocolate-doom.exe"
fi
if [ ! -f "$share/game/freedoom1.wad" ]; then
  curl -fsSL -o "$work/freedoom.zip" \
    https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip
  unzip -q -o "$work/freedoom.zip" -d "$work/freedoom"
  found=$(find "$work/freedoom" -name 'freedoom1.wad' -print -quit 2>/dev/null || true)
  [ -n "$found" ] || fail "the Freedoom archive has no freedoom1.wad"
  cp "$found" "$share/game/freedoom1.wad"
fi
exe_sum=$(sha256sum "$share/game/chocolate-doom.exe" | cut -d' ' -f1)
wad_sum=$(sha256sum "$share/game/freedoom1.wad" | cut -d' ' -f1)
[ "$exe_sum" = "08c06b45d3d3cc6b28130e3397eee18a01eed2f4ef8896964a79efdc27a8761f" ] \
  || fail "chocolate-doom.exe is not the pinned file"
[ "$wad_sum" = "7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d" ] \
  || fail "freedoom1.wad is not the pinned file"
note "chocolate-doom.exe $exe_sum"
note "freedoom1.wad $wad_sum"

cp "$here/game-in-guest.sh" "$share/game-in-guest.sh"
cp "$here/read-package.sh" "$share/read-package.sh"
cp "$here/require-network.sh" "$share/require-network.sh"
chmod 755 "$share/game-in-guest.sh"

say "boot the medium's own kernel with a console, and nothing to log in to"
rm -f "$work/serial.sock" "$work/serial.log" "$share/frame1.png" "$share/frame2.png" "$share/game.log"
# Room for the game runtime. Run 179 reached the launcher and the launcher refused:
# "GE-Proton11-20 needs about 1714 MB free under /home/umu/.local/share/zient/proton
# and there is 617 MB". The live medium's writable layer is RAM-backed, so that
# number is a property of this harness and not of Zient - a shipped system has a
# disk under /home. So the guest gets a disk of its own, declared in the record,
# and game-in-guest.sh mounts it at the launcher's Proton directory. Eight
# gigabytes is the runtime plus the Steam runtime it pulls with it.
scratch=$work/game-scratch.qcow2
rm -f "$scratch"
qemu-img create -f qcow2 "$scratch" 8G > "$work/scratch-create.txt" 2>&1 \
  || fail "the scratch disk for the game runtime could not be made; its own words are in scratch-create.txt"
note "scratch disk: 8G at $scratch, for the Proton runtime, which this guest has no room for of its own"
qemu_cmd="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 -vga std \
  -kernel $kernel -initrd $initrd \
  -append \"$append\" \
  -drive file=$iso,media=cdrom,if=none,id=cd0 -device ide-cd,drive=cd0,bus=ide.0 \
  -drive file=$scratch,if=none,id=scratch0,format=qcow2 -device virtio-blk-pci,drive=scratch0 \
  -fsdev local,id=zient,path=$share,security_model=none \
  -device virtio-9p-pci,fsdev=zient,mount_tag=zient \
  -nic user,model=virtio-net-pci \
  -serial unix:$work/serial.sock,server=on,wait=off -pidfile $work/qemu.pid"
printf '%s\n' "$qemu_cmd" | tr -s ' ' > "$work/qemu-line.txt"
cat "$work/qemu-line.txt"
sh -c "$qemu_cmd" > "$work/qemu.log" 2>&1 &
sleep 3
if [ ! -s "$work/qemu.pid" ] || ! kill -0 "$(cat "$work/qemu.pid")" 2>/dev/null; then
  cat "$work/qemu.log"
  fail "qemu exited before the guest started"
fi
note "qemu pid $(cat "$work/qemu.pid")"

say "drive the console"
# The two budgets, and the sum they have to cover. The guest's own bounds are
# named in game-in-guest.sh and it prints their sum: two apt-update attempts at
# (300s update + 180s lock wait) = 960s, then the install 1200s, then umu's
# download and the frame loop (180 x 5s = 900s) = 3060s. 3600s covers that with
# slack. Run 174 used 2700s against 2700s of guest bounds and run 176 used 2700s
# against 3000s, so the console always gave up first and the record then blamed
# the guest for it. If either side changes, change the other with it, and
# zient/ci/check-the-checks.sh compares the two.
boot_timeout=1800
run_timeout=3600
rc=0
python3 "$here/console.py" \
  --socket "$work/serial.sock" \
  --log "$work/serial.log" \
  --share-tag zient \
  --script game-in-guest.sh \
  --boot-timeout "$boot_timeout" \
  --run-timeout "$run_timeout" || rc=$?

kill "$(cat "$work/qemu.pid")" 2>/dev/null || true
sleep 3

say "what came back"
for frame in frame1.png frame2.png; do
  if [ -s "$share/$frame" ]; then
    note "$frame: $(stat -c%s "$share/$frame") bytes, $(file -b "$share/$frame" 2>/dev/null || echo 'type unknown')"
  else
    note "$frame: absent"
  fi
done
if [ -s "$share/game.log" ]; then
  echo "   -- the guest's own log, last 60 lines"
  tail -60 "$share/game.log" | sed 's/^/   | /'
fi

say "verdict"
if [ "$rc" -ne 0 ]; then
  # 2 to 6 are the console's own return codes, not the guest's. Run 174 printed
  # "the guest script exited 6" for a guest that never exited at all, which is
  # the same fault as a check that cannot fail: the harness's timeout wearing the
  # guest's exit code.
  case $rc in
    2) fail "the guest never reached a prompt inside ${boot_timeout}s, so nothing was run" ;;
    3) fail "no login on the console worked, so nothing was run; the passwords tried are in serial.log" ;;
    4) fail "the console did not answer the 9p mount command inside 120s, so nothing was run" ;;
    5) fail "the guest could not mount the 9p share, so nothing was run; its own error is above" ;;
    6) fail "the guest did not finish inside the ${run_timeout}s run budget, so its exit code is unknown; the last thing it printed is above, and game-apt.log and game-launcher.log are in the record" ;;
    *) fail "the guest script exited $rc; the reason is in serial.log and game.log above" ;;
  esac
fi
[ -s "$share/frame1.png" ] && [ -s "$share/frame2.png" ] \
  || fail "the guest reported success but one of the two frames is missing, so this proves nothing"
note "a Windows game drew a frame through Proton on the image's own system, with no GPU"
note "the scaffolding, installed at test time and named as scaffolding: Xvfb, ImageMagick, the game user"
echo "umu-game-proof: a game ran on the image"
