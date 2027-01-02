#!/bin/sh
# Boot the installed disk with Secure Boot ON and say what happened.
#
#   boot-secure.sh <work dir>
#
# Every boot this harness has done so far used plain OVMF with Secure Boot off,
# so the question the Secure Boot work actually asks - does a machine that
# verifies signatures boot this image, and does it ask the person for anything -
# has never been put to the image. This asks it, and the answer is read from two
# places: the machine's own serial output, and frames photographed from it.
#
# What it does not do: enrol a key, press anything, or type a password. If a MOK
# screen appears, that is the finding, not something to get past.
set -u
work=${1:?usage: boot-secure.sh <work dir>}
out=$work/sb-status.txt
: > "$out"

if [ ! -s "$work/disk.qcow2" ]; then
    echo "nothing to boot: no installed disk was carried over" >> "$out"
    exit 0
fi

code=""
for candidate in /usr/share/OVMF/OVMF_CODE_4M.secboot.fd /usr/share/OVMF/OVMF_CODE.secboot.fd; do
    [ -f "$candidate" ] && { code=$candidate; break; }
done
vars=""
for candidate in /usr/share/OVMF/OVMF_VARS_4M.ms.fd /usr/share/OVMF/OVMF_VARS.ms.fd; do
    [ -f "$candidate" ] && { vars=$candidate; break; }
done
# The paths can be overridden so that zient/ci/check-the-checks.sh can drive the
# "there is no Secure Boot firmware here" answer, which must never read as a pass.
[ -n "${SB_FIRMWARE_CODE:-}" ] && code=$SB_FIRMWARE_CODE
[ -n "${SB_FIRMWARE_VARS:-}" ] && vars=$SB_FIRMWARE_VARS
if [ -z "$code" ] || [ -z "$vars" ] || [ ! -f "$code" ] || [ ! -f "$vars" ]; then
    echo "zient: this runner carries no Secure Boot firmware (looked for OVMF_CODE_4M.secboot.fd and OVMF_VARS_4M.ms.fd)." >> "$out"
    echo "zient: the Secure Boot boot did not run, and this is not a pass." >> "$out"
    exit 1
fi
echo "firmware $code" >> "$out"
echo "firmware variables $vars (Microsoft's keys enrolled)" >> "$out"
cp "$vars" "$work/SB_VARS.fd"
# Which path this boot can take, said before anything is concluded from it. The
# variable store is Microsoft's own file: Microsoft's keys, and no boot entry of
# ours in it. A firmware with no entry for the disk falls through to the
# removable-media path, EFI/BOOT/BOOTX64.EFI - so that is what this boot tests,
# and it is the path a USB stick takes. The entry the installer writes is a
# different path and it is tested separately, by zient/ci/boot-secure-entry.sh.
echo "path tested: the removable-media fallback EFI/BOOT/BOOTX64.EFI, because these firmware variables carry Microsoft's keys and no boot entry of ours; the entry distinst writes is tested separately" >> "$out"

# Secure Boot comes from the firmware below, not from a machine property: qemu
# 8.2 has no pc-q35 secure-boot property and refuses the machine outright, which
# is what run 172 hit. The secboot OVMF image is the whole switch.
boot_cmd="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 \
  -vga none -device virtio-gpu-pci \
  -drive if=pflash,format=raw,readonly=on,file=$code \
  -drive if=pflash,format=raw,file=$work/SB_VARS.fd \
  -drive file=$work/disk.qcow2,if=none,id=disk0,format=qcow2 -device virtio-blk-pci,drive=disk0 \
  -boot order=c \
  -qmp unix:$work/qmp-sb.sock,server=on,wait=off -serial file:$work/serial-sb.log -pidfile $work/qemu-sb.pid"
printf '%s\n' "$boot_cmd" | tr -s ' ' > "$work/sb-line.txt"
sh -c "$boot_cmd" > "$work/qemu-sb.log" 2>&1 &
sleep 5
if [ ! -s "$work/qemu-sb.pid" ] || ! kill -0 "$(cat "$work/qemu-sb.pid")" 2>/dev/null; then
    echo "qemu exited before the machine started:" >> "$out"
    cat "$work/qemu-sb.log" >> "$out"
    exit 1
fi

# Photograph on a cadence and read the words out of each frame. A MOK screen is
# blue and says so in words; a firmware refusal says so in words; the login
# screen says so in words. Nothing here is judged by colour.
i=0
start_line=no
key_words=""
greeter_words=""
greeter_at=""
while [ "$i" -lt 90 ]; do
    i=$((i + 1))
    sleep 10
    python3 zient/ci/screendump.py --socket "$work/qmp-sb.sock" --out "$work/sb-${i}.ppm" 2>/dev/null || true
    if [ -s "$work/sb-${i}.ppm" ]; then
        words=$(python3 - "$work/sb-${i}.ppm" <<'PY' 2>/dev/null
import subprocess, sys, os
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
        printf 'sb +%ss: %s\n' "$((i * 10))" "${words:-no words}" >> "$out"
        case $words in
            *MOK*|*Mok*|*Enroll*|*enrol*|*Verification*|*violation*|*Violation*)
                key_words="$key_words $((i * 10))s"
                ;;
        esac
        # The greeter's own words, which no boot message and no wallpaper carries:
        # the account name, the password field, or the date line. Run 204's frames
        # held the wallpaper and nothing else, and the verdict still said the
        # greeter started - because the unit's start line is not the same thing as
        # its screen. So the loop keeps photographing until one of these appears.
        case $words in
            *Person*|*assword*|*January*|*February*|*March*|*April*|*June*|*July*|*August*|*September*|*October*|*November*|*December*)
                greeter_words=yes
                greeter_at=$((i * 10))
                ;;
        esac
    fi
    if [ "$start_line" = no ] && grep -q 'Started cosmic-greeter.service' "$work/serial-sb.log" 2>/dev/null; then
        start_line=yes
        echo "greeter start line seen at $((i * 10))s with Secure Boot on" >> "$out"
    fi
    # Stop early only when the screen itself has said it is the login screen.
    [ "$start_line" = yes ] && [ "$greeter_words" = yes ] && break
    [ "$i" -ge 45 ] && break
done

if grep -q 'Secure Boot' "$work/serial-sb.log" 2>/dev/null; then
    echo "-- what the machine said about Secure Boot --" >> "$out"
    grep -i 'secure boot' "$work/serial-sb.log" | sed -n '1,10p' >> "$out"
fi
kill "$(cat "$work/qemu-sb.pid")" 2>/dev/null || true
sleep 3

echo "-- verdict --" >> "$out"
if [ -n "$key_words" ]; then
    echo "zient: a frame carried key-enrolment or verification words at:$key_words. Look at those frames." >> "$out"
fi
if [ "$greeter_words" = yes ]; then
    echo "a frame carries the login screen's own words at ${greeter_at}s with Secure Boot on"
elif [ "$start_line" = yes ]; then
    echo "no frame carried the login screen's own words: the greeter's unit started, and the last frame at $((i * 10))s is what the screen showed"
fi
if [ "$start_line" = yes ]; then
    echo "the kernel booted and the greeter started with Secure Boot on" >> "$out"
    if [ -z "$key_words" ]; then
        echo "no frame carried key-enrolment words, so nothing asked for a key on this path" >> "$out"
    fi
    exit 0
fi
echo "zient: with Secure Boot on, the machine did not reach the greeter." >> "$out"
echo "zient: the last twenty lines it printed are below, and the frames are in the record." >> "$out"
# What a boot that never loaded a bootloader can and cannot answer. "No MOK screen
# appeared" is true here and means nothing: nothing was loaded to ask. Run 176 is
# exactly this case - the firmware refused the disk's image and fell through to
# PXE - and a later reader must not take it as an answer about MOK either way.
if grep -qi 'Access Denied' "$out" 2>/dev/null; then
    echo "zient: the firmware found an image and refused it - its own words are 'Access Denied' above - so nothing was loaded, no shim ran, and this run answers nothing about MOK or enrolment either way." >> "$out"
else
    echo "zient: no bootloader image was loaded at all, so this run answers nothing about MOK or enrolment either way." >> "$out"
fi
tail -20 "$work/serial-sb.log" >> "$out" 2>&1 || true
exit 1
