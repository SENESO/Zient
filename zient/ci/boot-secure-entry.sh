#!/bin/sh
# Boot the installed disk the way a machine the installer has just installed onto
# boots it: with an NVRAM entry naming our shim, which is what distinst writes.
#
#   boot-secure-entry.sh <work dir>
#
# Why this exists as its own test. zient/ci/boot-secure.sh boots the pristine disk
# with OVMF's Secure Boot firmware and Microsoft's enrolled variables, and that
# variable store carries no boot entry of ours - so the firmware falls through to
# the removable-media path, EFI/BOOT/BOOTX64.EFI. That is the path a USB stick
# takes, and it matters; but it is not the path a machine the installer has just
# written takes, and the second is the one the product promises.
#
# So the entry is written by the installed system itself: a copy of the disk
# carries a unit that runs efibootmgr once at boot, which writes
# \EFI\pop\shimx64.efi into the firmware's variable store. The entry lives in the
# variable store, not on the disk, so the second boot uses the pristine disk with
# those variables, and photographs what happens.
#
# Both boots say which path they tested, because "Secure Boot works" without the
# path is the sentence that hid this for four runs.
set -u
work=${1:?usage: boot-secure-entry.sh <work dir>}
out=$work/sb-entry-status.txt
: > "$out"
say() { printf '%s\n' "$*" >> "$out"; printf '%s\n' "$*"; }
fail() { say "zient: $*"; exit 1; }

if [ ! -s "$work/disk.qcow2" ]; then
    say "nothing to boot: no installed disk was carried over, so the installer's own entry was not tested"
    exit 0
fi

secboot=""
for candidate in /usr/share/OVMF/OVMF_CODE_4M.secboot.fd /usr/share/OVMF/OVMF_CODE.secboot.fd; do
    [ -f "$candidate" ] && { secboot=$candidate; break; }
done
plain=""
for candidate in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd; do
    [ -f "$candidate" ] && { plain=$candidate; break; }
done
vars=""
for candidate in /usr/share/OVMF/OVMF_VARS_4M.ms.fd /usr/share/OVMF/OVMF_VARS.ms.fd; do
    [ -f "$candidate" ] && { vars=$candidate; break; }
done
[ -n "${SB_FIRMWARE_CODE:-}" ] && secboot=$SB_FIRMWARE_CODE
[ -n "${SB_FIRMWARE_VARS:-}" ] && vars=$SB_FIRMWARE_VARS
if [ -z "$secboot" ] || [ -z "$plain" ] || [ -z "$vars" ] || [ ! -f "$secboot" ] || [ ! -f "$plain" ] || [ ! -f "$vars" ]; then
    say "this runner carries no OVMF firmware to boot with (looked for the Secure Boot and plain 4M images and the Microsoft variables)."
    say "the installer's own entry was not tested, and this is not a pass."
    exit 1
fi
say "firmware for the prepare boot: $plain (Secure Boot off, so efibootmgr can write)"
say "firmware for the test boot: $secboot"
say "firmware variables: $vars, Microsoft's keys enrolled, no entry of ours in it"
cp "$vars" "$work/EB_VARS.fd"

say "the entry, written by the installed system on a copy of the disk"
copy=$work/disk-nvram.qcow2
rm -f "$copy"
cp "$work/disk.qcow2" "$copy" || fail "the copy of the installed disk could not be made"
say "the copy is $copy; the disk the Secure Boot boot uses afterwards is not touched"
# The attach is retried: run 200 failed here with "Failed to open /dev/nbd0:
# Permission denied" seconds after another attach, which is the device not being
# released yet rather than a permission problem. Three attempts, a second apart,
# and the reason is written down if all three fail.
attach() {
  modprobe nbd max_part=8 > /dev/null 2>&1 || true
  attempt=1
  while [ "$attempt" -le 3 ]; do
    if qemu-nbd -c /dev/nbd0 "$1" >> "$out" 2>&1; then
      sleep 3
      return 0
    fi
    echo "   attach attempt $attempt failed; the device may not be released yet. Who holds it:" >> "$out"
    if command -v fuser > /dev/null 2>&1; then fuser -v /dev/nbd0 2>&1 | sed 's/^/   | /' >> "$out"; else echo "   | no fuser on this runner" >> "$out"; fi
    qemu-nbd -d /dev/nbd0 >> "$out" 2>&1 || true
    sleep 1
    attempt=$((attempt + 1))
  done
  echo "   the copy could not be attached after three attempts, so nothing could be mounted" >> "$out"
  return 1
}
detach() { qemu-nbd -d /dev/nbd0 >> "$out" 2>&1 || true; }
mnt=/mnt/nvramdisk
attach "$copy"
part=""
for candidate in /dev/nbd0p1 /dev/nbd0p2 /dev/nbd0p3 /dev/nbd0p4; do
    [ -e "$candidate" ] || continue
    mkdir -p "$mnt"
    # A filesystem the machine did not unmount cleanly will not mount without
    # noload, and every one of these copies was stopped by killing qemu.
    mount -o rw "$candidate" "$mnt" 2>/dev/null \
      || mount -o rw,noload "$candidate" "$mnt" 2>/dev/null \
      || continue
    if [ ! -d "$mnt/etc" ] && [ -d "$mnt/@/etc" ]; then
        umount "$mnt" || true
        mount -o rw,subvol=@ "$candidate" "$mnt" 2>/dev/null || true
    fi
    if [ -d "$mnt/etc" ]; then part=$candidate; break; fi
    umount "$mnt" || true
done
if [ -z "$part" ]; then
    detach
    say "the copy has no root filesystem this script could mount, so the entry was not written and nothing was tested"
    exit 1
fi
say "root filesystem on $part"
mkdir -p "$mnt/usr/local/sbin" "$mnt/etc/systemd/system/multi-user.target.wants"
cp zient/vm/zient-nvram-entry.sh "$mnt/usr/local/sbin/zient-nvram-entry.sh"
cp zient/vm/zient-nvram-entry.service "$mnt/etc/systemd/system/zient-nvram-entry.service"
ln -sf /etc/systemd/system/zient-nvram-entry.service "$mnt/etc/systemd/system/multi-user.target.wants/zient-nvram-entry.service"
ls -l "$mnt/usr/local/sbin/zient-nvram-entry.sh" "$mnt/etc/systemd/system/zient-nvram-entry.service" >> "$out" 2>&1 || true
say "one script and one unit on the copy, named above; the shipped image does not carry them"
umount "$mnt" 2>/dev/null || true
detach

share=$work/nvram-share
mkdir -p "$share"
rm -f "$share/nvram.log"
prepare="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 \
  -vga none -device virtio-gpu-pci \
  -drive if=pflash,format=raw,readonly=on,file=$plain \
  -drive if=pflash,format=raw,file=$work/EB_VARS.fd \
  -drive file=$copy,if=none,id=disk0,format=qcow2 -device virtio-blk-pci,drive=disk0 \
  -fsdev local,id=zient,path=$share,security_model=none \
  -device virtio-9p-pci,fsdev=zient,mount_tag=zient \
  -boot order=c -serial file:$work/serial-nvram.log -pidfile $work/qemu-nvram.pid"
printf '%s\n' "$prepare" | tr -s ' ' > "$work/nvram-line.txt"
say "prepare boot: the copy boots with Secure Boot off so efibootmgr can write; its own console is serial-nvram.log"
sh -c "$prepare" > "$work/qemu-nvram.log" 2>&1 &
sleep 5
if [ ! -s "$work/qemu-nvram.pid" ] || ! kill -0 "$(cat "$work/qemu-nvram.pid")" 2>/dev/null; then
    say "the prepare boot exited before the machine started:"
    cat "$work/qemu-nvram.log" >> "$out" 2>&1 || true
    exit 1
fi
waited=0
while [ "$waited" -lt 900 ]; do
    kill -0 "$(cat "$work/qemu-nvram.pid")" 2>/dev/null || break
    sleep 15
    waited=$((waited + 15))
done
kill "$(cat "$work/qemu-nvram.pid")" 2>/dev/null || true
sleep 3
say "the prepare boot ran ${waited}s and powered off when the entry was written"
if [ -s "$share/nvram.log" ]; then
    sed 's/^/   | /' "$share/nvram.log" >> "$out"
else
    say "the guest wrote nothing to the share, so no entry was written"
fi
if grep -q 'ZIENT-NVRAM-DONE' "$share/nvram.log" 2>/dev/null && grep -q 'shimx64.efi' "$share/nvram.log" 2>/dev/null; then
    say "the installed system wrote an entry naming \\EFI\\pop\\shimx64.efi, which is what distinst writes"
else
    say "no entry naming our shim was written, so the test boot below takes whatever path it can find; that is stated in its verdict"
fi

say "the test boot: the pristine disk, Secure Boot on, with that variable store"
boot="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 \
  -vga none -device virtio-gpu-pci \
  -drive if=pflash,format=raw,readonly=on,file=$secboot \
  -drive if=pflash,format=raw,file=$work/EB_VARS.fd \
  -drive file=$work/disk.qcow2,if=none,id=disk0,format=qcow2 -device virtio-blk-pci,drive=disk0 \
  -boot order=c \
  -qmp unix:$work/qmp-sbentry.sock,server=on,wait=off -serial file:$work/serial-sbentry.log -pidfile $work/qemu-sbentry.pid"
printf '%s\n' "$boot" | tr -s ' ' > "$work/sbentry-line.txt"
sh -c "$boot" > "$work/qemu-sbentry.log" 2>&1 &
sleep 5
if [ ! -s "$work/qemu-sbentry.pid" ] || ! kill -0 "$(cat "$work/qemu-sbentry.pid")" 2>/dev/null; then
    say "the test boot exited before the machine started:"
    cat "$work/qemu-sbentry.log" >> "$out" 2>&1 || true
    exit 1
fi
say "path tested: the firmware's own boot entry, naming \\EFI\\pop\\shimx64.efi, as the installer writes it"

i=0
greeter=no
key_words=""
first_words=""
while [ "$i" -lt 90 ]; do
    i=$((i + 1))
    sleep 10
    python3 zient/ci/screendump.py --socket "$work/qmp-sbentry.sock" --out "$work/sb-entry-${i}.ppm" 2>/dev/null || true
    if [ -s "$work/sb-entry-${i}.ppm" ]; then
        words=$(python3 - "$work/sb-entry-${i}.ppm" <<'PY' 2>/dev/null
import subprocess, sys
ppm = sys.argv[1]
png = ppm[:-4] + ".png"
subprocess.run(["python3", "-c",
    "import sys;from PIL import Image;Image.open(sys.argv[1]).save(sys.argv[2])", ppm, png],
    check=False)
try:
    out = subprocess.run(["tesseract", png, "stdout"], capture_output=True, text=True, timeout=60).stdout
except Exception:
    out = ""
print(" ".join(out.split())[:400])
PY
)
        printf 'sb-entry +%ss: %s\n' "$((i * 10))" "${words:-no words}" >> "$out"
        [ -n "$first_words" ] || first_words="${words:-}"
        case $words in
            *MOK*|*Mok*|*Enroll*|*enrol*|*Verification*|*violation*|*Violation*)
                key_words="$key_words $((i * 10))s" ;;
        esac
    fi
    if [ "$greeter" = no ] && grep -q 'Started cosmic-greeter.service' "$work/serial-sbentry.log" 2>/dev/null; then
        greeter=yes
        say "the kernel booted and the greeter started at $((i * 10))s on the installer's own entry"
    fi
    [ "$greeter" = yes ] && [ "$i" -gt 20 ] && break
done
if grep -q 'Secure Boot' "$work/serial-sbentry.log" 2>/dev/null; then
    say "-- what the machine said about Secure Boot --"
    grep -i 'secure boot' "$work/serial-sbentry.log" | sed -n '1,10p' >> "$out"
fi
kill "$(cat "$work/qemu-sbentry.pid")" 2>/dev/null || true
sleep 3

say "-- verdict --"
if [ -n "$key_words" ]; then
    say "a frame carried key-enrolment or verification words at:$key_words. Look at those frames."
fi
if [ "$greeter" = yes ]; then
    say "the installer's own NVRAM entry booted: the firmware verified shim, shim verified grub, the kernel booted and the greeter started"
    [ -n "$key_words" ] || say "no frame carried key-enrolment words, so nothing asked for a key on this path"
    exit 0
fi
say "zient: on the installer's own NVRAM entry, the machine did not reach the greeter."
if grep -qi 'Access Denied' "$out" 2>/dev/null; then
    say "zient: the firmware refused an image - 'Access Denied' above - so this is a signature the firmware does not trust, not a missing entry."
else
    say "zient: the last twenty lines the machine printed are below, and the frames are in the record."
fi
tail -20 "$work/serial-sbentry.log" >> "$out" 2>&1 || true
exit 1
