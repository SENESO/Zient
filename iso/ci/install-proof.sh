#!/bin/sh
# Walk the installer from the boot menu to a booted installed system, taking a
# photo of every step.
#
#   iso/ci/install-proof.sh --iso mkosi.output/zient-installer.iso --out screenshots
#
# This is the proof the installer exists: not that the configuration parses, but
# that a machine started from the ISO, a person (this script, with a real
# pointer and a real keyboard) answered the questions, and the disk it wrote
# boots on its own afterwards. Every photo is a frame from the guest's own
# display, taken through QEMU's control socket while the guest was running.
#
# The steps are found by reading the screen, not by clicking fixed coordinates:
# see iso/ci/vmctl.py. A screen that cannot be found is a failure with a photo
# and the OCR text attached, because "it hung" is not a diagnosis.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
VMCTL="python3 $HERE/vmctl.py"

ISO=""
OUT=$ROOT/screenshots

# Where the installer's Next button is, in the frame's own pixels. The window
# sits in the same place every run once it has settled, so this is a position
# that can be clicked without reading anything. Back is at 710 and Cancel at
# 1100; Next is the middle of the three.
NEXT_X=${NEXT_X:-1017}
NEXT_Y=${NEXT_Y:-669}
DISK=""
MEMORY=4096
CPUS=2
# What the installer will put on the machine. The username is not "zient":
# that is the account the live medium itself ships, and the installer deletes
# it, so the two must not collide.
FULLNAME="Zient User"
USERNAME="zientuser"
PASSWORD="zient2026"

say() { printf '\n=== %s  %s\n' "$(date -u +%H:%M:%S)" "$*"; }
die() { printf '\n!!! %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --iso) ISO=$2; shift 2 ;;
        --out) OUT=$2; shift 2 ;;
        --disk) DISK=$2; shift 2 ;;
        --memory) MEMORY=$2; shift 2 ;;
        --cpus) CPUS=$2; shift 2 ;;
        -h|--help) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ -n "$ISO" ] || die "pass --iso"
[ -f "$ISO" ] || die "no ISO at $ISO"
mkdir -p "$OUT"
# Absolute from here on: the HTTP server and the guests run from other
# directories, and a relative path stops meaning the same place after a cd.
OUT=$(cd "$OUT" && pwd)
DISK=${DISK:-$ROOT/mkosi.output/installed.img}
rm -f "$DISK"
# 30 GB, sparse: the installer needs room for the root filesystem, and the
# partitioner needs a disk that is big enough to be worth erasing.
truncate -s 30G "$DISK"

QMP=$OUT/qmp.sock
SERIAL=$OUT/serial-live.log

shot() {
    name=$1
    $VMCTL shot --qmp "$QMP" --out "$OUT/$name" --retry 3 --wait 3 || \
        say "WARNING: $name did not draw"
    # Photographed here, published with the rest of the stage. Publishing every
    # photo as it is taken put a push on the results branch every thirty
    # seconds, and a run that shares that branch with another workflow spends
    # its luck on races instead of on the install.
}

# Click the word, and say what is on screen afterwards. Every screen in the
# sequence is followed by a photo, so the log and the pictures line up.
advance() {
    wanted=$1
    name=$2
    # --clicks 3 asks vmctl to check that the page actually turned, and to press
    # again where the word has moved if it did not. A click into a field must not
    # do that, which is why it is a flag and not the default.
    if ! $VMCTL clicktext --qmp "$QMP" --text "$wanted" --clicks 3 --retry 24 --wait 5; then
        # The button can be on screen and still unreadable: tesseract read it as
        # "ert" in run 52, could not read it at all in run 59, and in run 60 read
        # it at confidence 92 one step after failing to read it on the same page.
        before=$($VMCTL ocr --qmp "$QMP" 2>/dev/null | sort | md5sum)
        # Click where the button is. The word is the unreliable part, not the
        # button: run 60 could not read "Next" on the location page for two
        # minutes, and one step later read it on that same page at confidence 92
        # and clicked it successfully. The window has been in the same place in
        # every frame since it settled - top edge at y=140, buttons from y=652 to
        # 682 - and Next is the middle of the three at x=1017.
        say "'$wanted' is not readable on screen; clicking where the button is"
        changed=0
        for press in 1 2 3; do
            $VMCTL click --qmp "$QMP" --x "$NEXT_X" --y "$NEXT_Y" >/dev/null 2>&1 || true
            sleep 2
            after=$($VMCTL ocr --qmp "$QMP" 2>/dev/null | sort | md5sum)
            if [ "$before" != "$after" ]; then
                say "the page changed after pressing at $NEXT_X,$NEXT_Y"
                changed=1
                break
            fi
            say "press $press at $NEXT_X,$NEXT_Y did not turn the page"
        done
        if [ "$changed" != "1" ]; then
            # Nothing on the pointer or the reading worked. The button's own
            # accelerator is the last way that does not depend on either.
            say "pressing Escape and Alt+N for $name"
            $VMCTL key --qmp "$QMP" --keys esc >/dev/null 2>&1 || true
            sleep 1
            $VMCTL key --qmp "$QMP" --keys alt,n || {
                $VMCTL ocr --qmp "$QMP" > "$OUT/failed-$name.txt" 2>&1 || true
                die "could not reach $name; see $OUT/failed-$name.txt"
            }
            sleep 3
        fi
    fi
    sleep 3
    shot "$name"
}

# Fill one field by finding its label and clicking the box beside it. The offset
# is tried a few times because a form can put its label above the field or to
# its left, and the only thing that tells the two apart is whether the text
# appears where it was typed.
#
# A password field cannot be checked that way: it draws dots, so what was typed
# is not on screen to read. Instead the offset that worked for the name field is
# remembered and reused, because the fields are laid out the same way.
FIELD_DX=""
FIELD_DY=""

fill() {
    label=$1
    text=$2
    # The field is directly below its label, not to the right of it: run 61
    # clicked the word "name" and then 220, 120, 320 and 40 pixels to its right,
    # which is the row of the next question, and the only reason anything was
    # typed at all is that the login field caught it. The offsets are pairs now,
    # and the first one is straight below.
    for offset in "0 0" "0 24" "0 44" "120 24" "220 0"; do
        dx=${offset%% *}
        dy=${offset##* }
        $VMCTL clicktext --qmp "$QMP" --text "$label" --dx "$dx" --dy "$dy" --retry 3 --wait 2 >/dev/null 2>&1 || continue
        $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
        $VMCTL type --qmp "$QMP" --text "$text"
        sleep 1
        # Checked word by word. The whole string never appears as one line of OCR
        # output - run 61 typed "Zient User" correctly and read it back as
        # "{Zient" and "User" on two lines, so the field looked empty and the
        # walk died with the name sitting in it.
        screen=$($VMCTL ocr --qmp "$QMP" 2>/dev/null)
        landed=1
        for word in $text; do
            printf '%s\n' "$screen" | grep -qi -- "$word" || landed=0
        done
        if [ "$landed" = "1" ]; then
            say "typed '$text' into '$label' (offset $dx,$dy)"
            FIELD_DX=$dx
            FIELD_DY=$dy
            return 0
        fi
        say "offset $dx,$dy did not land in the field for '$label'; trying the next"
    done
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-field-$label.txt" 2>&1 || true
    die "could not type into '$label'"
}

fill_secret() {
    label=$1
    text=$2
    # A password field draws dots, so what was typed cannot be read back. The
    # offset that worked for the visible field is tried first.
    for offset in "${FIELD_DX:-0} ${FIELD_DY:-24}" "0 24" "0 0" "120 24"; do
        dx=${offset%% *}
        dy=${offset##* }
        $VMCTL clicktext --qmp "$QMP" --text "$label" --dx "$dx" --dy "$dy" --retry 3 --wait 2 >/dev/null 2>&1 || continue
        $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
        $VMCTL type --qmp "$QMP" --text "$text"
        sleep 1
        say "typed the password into '$label' (offset $dx,$dy)"
        return 0
    done
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-field-$label.txt" 2>&1 || true
    die "could not find the field for '$label'"
}

cleanup() {
    if [ -S "$QMP" ]; then
        $VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT INT TERM

# --- 1. the medium boots ---------------------------------------------------
say "starting the guest from the ISO"
$VMCTL start --iso "$ISO" --disk "$DISK" --qmp "$QMP" --serial "$SERIAL" \
    --memory "$MEMORY" --cpus "$CPUS" --log "$OUT/qemu-live.log"
sleep 20
shot 0-boot.png

say "waiting for the installer to draw (live boot, then the session)"
# A photo every half minute while waiting, not one at the end: a stage that
# waits ten minutes and then fails leaves nothing to look at, and what the
# guest was showing at minute two is the whole diagnosis.
deadline=$(( $(date +%s) + 600 ))
drawn=0
while [ "$(date +%s)" -lt "$deadline" ]; do
    # Not "Next". The installer's Next button is white on our accent colour,
    # and tesseract does not read white on a mid colour: run 54 had a perfectly
    # healthy welcome page on screen for ten minutes, with Next enabled and
    # clickable, and the driver never saw it. The sidebar's own step list is
    # white on near-black and reads at confidence 95, so the page is recognised
    # by that instead, and the button is reached with Enter if it stays
    # unreadable.
    if $VMCTL wait-text --qmp "$QMP" --text "Welcome" --timeout 25 --wait 5; then
        drawn=1
        break
    fi
    shot "1-waiting-$(date -u +%H%M%S).png" || true
done
if [ "$drawn" != "1" ]; then
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-welcome.txt" 2>&1 || true
    die "the installer never drew its first screen; see serial-live.log and the 1-waiting photos"
fi
shot 1-welcome.png

# --- 2. the questions ------------------------------------------------------
say "language and location"
advance "Next" 2-locale.png

say "keyboard"
advance "Next" 3-keyboard.png

say "disk: erase and install, already selected"
advance "Next" 4-disk.png

say "account"
# The partition page comes before this one and its radio is already on "Erase
# disk", so the page only needs its Next pressed. Without this line the walk
# photographs the partition page as 4-disk.png and then tries to type a name
# into it - which is what run 57's "could not type into 'name'" was, on a run
# that had not even left the welcome page.
advance "Next" 5-account.png
fill "Full" "$FULLNAME"
fill_secret "Password" "$PASSWORD"
fill_secret "Confirm" "$PASSWORD"
shot 5-account-filled.png
advance "Next" 6-summary.png

# --- 3. the install --------------------------------------------------------
say "summary: install"
$VMCTL clicktext --qmp "$QMP" --text "Install" --retry 24 --wait 5 \
    || die "could not find the Install button on the summary"
sleep 3
shot 7-confirm.png
# Calamares asks once more before it writes. The dialog's own button says
# "Install" too, so the same click finds it; if there is no dialog the click
# lands on the progress page and does nothing.
$VMCTL clicktext --qmp "$QMP" --text "Install" --retry 3 --wait 3 >/dev/null 2>&1 || true
sleep 5
shot 7-installing.png

say "waiting for the install to finish (this is the long one)"
$VMCTL wait-text --qmp "$QMP" --text "Done" --timeout 2400 --wait 15 || {
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-finished.txt" 2>&1 || true
    shot 8-never-finished.png
    die "the install never reached its last screen"
}
shot 8-finished.png

say "finishing: the finished screen restarts the machine"
$VMCTL clicktext --qmp "$QMP" --text "Done" --retry 6 --wait 4 >/dev/null 2>&1 || true
sleep 20
$VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true
sleep 5

# --- 4. the installed system boots on its own ------------------------------
say "booting the disk the installer wrote, with no medium attached"
QMP2=$OUT/qmp-installed.sock
$VMCTL start --disk "$DISK" --qmp "$QMP2" --serial "$OUT/serial-installed.log" \
    --memory "$MEMORY" --cpus "$CPUS" --log "$OUT/qemu-installed.log"
QMP=$QMP2
trap cleanup EXIT INT TERM

# Nothing to read on a desktop, so the wait is for a picture that is actually a
# desktop: a boot screen and a login screen are both flat next to a wallpaper
# with a dock and a menu bar on it.
say "waiting for the desktop"
waited=0
until [ "$waited" -ge 600 ]; do
    if $VMCTL shot --qmp "$QMP" --out "$OUT/9-installed-booting.png" --retry 1 --wait 0 --min-colours 400 >/dev/null 2>&1; then
        say "the screen has a desktop on it after ${waited}s"
        break
    fi
    sleep 15
    waited=$((waited + 15))
done
[ "$waited" -lt 600 ] || die "the installed system never drew a desktop"
sleep 20

# The installer points gdm at the account it created, so the machine should be
# signed in already. If it is not, the login screen is answered with the
# password the installer was given: that is the person at the keyboard, not the
# update, which has not run yet.
session_check() {
    $VMCTL ocr --qmp "$QMP" > "$OUT/$1-session-check.txt" 2>&1 || true
    if grep -qi "sign in\|password\|log in" "$OUT/$1-session-check.txt"; then
        say "a login screen is up; signing in"
        $VMCTL type --qmp "$QMP" --text "$PASSWORD"
        sleep 1
        $VMCTL key --qmp "$QMP" --keys ret
        sleep 15
    fi
}
session_check installed
shot 9-installed-desktop.png

say "installed system proof"
{
    printf 'installed disk: %s\n' "$DISK"
    printf 'photos: %s\n' "$(ls -1 "$OUT"/*.png | tr '\n' ' ')"
    printf 'live serial log: %s lines\n' "$(wc -l < "$OUT/serial-live.log" 2>/dev/null || echo 0)"
} | tee "$OUT/install-proof.txt"

say "done"
