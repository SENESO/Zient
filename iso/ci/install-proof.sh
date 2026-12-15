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

# The Users page's fields, in the same frame's pixels. The name box is directly
# under "What is your name?", the password box under "Password" and the second
# one under "Repeat Password". Clicking a field where it is beats clicking its
# label and hoping the label is the right one and the offset the right length:
# run 64 typed the name at the fifth offset it tried, and run 65 at none of them.
NAME_X=${NAME_X:-415}
NAME_Y=${NAME_Y:-213}
PASS_X=${PASS_X:-378}
PASS_Y=${PASS_Y:-388}
REPEAT_X=${REPEAT_X:-550}
REPEAT_Y=${REPEAT_Y:-388}
DISK=""
MEMORY=4096
CPUS=2
# What the installer will put on the machine. The username is not "zient":
# that is the account the live medium itself ships, and the installer deletes
# it, so the two must not collide.
FULLNAME="Zient User"
USERNAME="zientuser"
PASSWORD="zient-installer-proof-42"

say() { printf '\n=== %s  %s\n' "$(date -u +%H:%M:%S)" "$*"; }
DIED=""
die() { DIED=1; printf '\n!!! %s\n' "$*" >&2; exit 1; }

# A proof that dies without saying why is worse than one that fails loudly. Run
# 99 ended one step after the passwords were accepted, with nothing in its own
# log: the script runs under set -eu, and a command substitution that comes back
# non-zero inside an assignment ends the shell before any message is printed. So
# every substitution that can fail carries its own fallback, and this trap is
# the backstop for the one that will be written next.
#
# The trap cannot name the line - POSIX sh does not put it in $LINENO - so the
# log is what a person reads: the last say() before this line is the step that
# was running. It is called from cleanup(), which is already on EXIT, because a
# second trap on the same signal replaces the first.
explain_exit() {
    rc=$1
    if [ "$rc" -ne 0 ] && [ -z "$DIED" ]; then
        say "the proof stopped with status $rc without saying why; the step above is where it was"
    fi
}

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
    # A frame with a time in its name is the proof waiting for something, and a
    # wait takes one every half minute: most of them are the same picture as the
    # one before, byte for byte. When this one is, the file is removed and the
    # earlier name is what gets published - a run's worth of identical waiting
    # frames is most of what made the results branch 101 MB.
    case $name in
        *-[0-9][0-9][0-9][0-9][0-9][0-9].png)
            [ -f "$OUT/$name" ] || return 0
            sum=$(sha256sum "$OUT/$name" 2>/dev/null | cut -d' ' -f1 || true)
            # An unreadable hash used to compare equal to another unreadable
            # hash, so the frame was deleted as a duplicate: a missing picture
            # reported as a duplicate picture, which is the opposite of what
            # this file is for. Nothing is deleted on a hash nobody could read.
            if [ -z "$sum" ]; then
                say "WARNING: could not hash $name, so it is kept rather than called a duplicate"
                return 0
            fi
            for earlier in "$OUT"/"$(printf '%s' "$name" | sed 's/-[0-9]\{6\}\.png$//')"-[0-9]*.png; do
                [ -f "$earlier" ] || continue
                [ "$earlier" = "$OUT/$name" ] && continue
                earlier_sum=$(sha256sum "$earlier" 2>/dev/null | cut -d' ' -f1 || true)
                [ -n "$earlier_sum" ] || continue
                if [ "$earlier_sum" = "$sum" ]; then
                    say "$name is the same frame as $(basename "$earlier"); not keeping it"
                    rm -f "$OUT/$name"
                    return 0
                fi
            done
            ;;
    esac
    # Photographed here, published with the rest of the stage. Publishing every
    # photo as it is taken put a push on the results branch every thirty
    # seconds, and a run that shares that branch with another workflow spends
    # its luck on races instead of on the install.
}

# Click the word, and say what is on screen afterwards. Every screen in the
# sequence is followed by a photo, so the log and the pictures line up.
advance() {
    name=$1
    marker=$2
    # A third argument is a phrase that must be GONE for this to be the page it
    # claims to be. The sidebar carries every step's name on every page, so a
    # word like "Summary" is on screen long before the Summary page is; the
    # question that only the previous page asks is what proves it left.
    gone=${3:-}
    # An empty marker used to mean "do not check", and that is how run 91 came to
    # photograph the Users page as 6-summary.png, press Next on it and fail three
    # steps later with a serial log that said nothing. A proof that cannot say
    # where it is has to stop, because everything after it is fiction.
    if [ -z "$marker" ]; then
        die "advance $name was called with no marker: a page that cannot be named cannot be confirmed"
    fi
    # The page is confirmed by a word that only that page has, not by "the
    # screen changed". A page that has not turned still changes: the clock in the
    # top bar ticks, and the map on the location page redraws. Runs 60, 61 and 62
    # each published a set of frames one page behind their names because of it.
    #
    # "Next" is only ever the button to press, and it is pressed by position
    # first: it has sat at 1017,669 in every frame since the window settled, and
    # the word itself is the part tesseract cannot be relied on to read.
    tries=0
    while [ "$tries" -lt 8 ]; do
        screen=$($VMCTL ocr --qmp "$QMP" 2>/dev/null || true)
        if printf '%s\n' "$screen" | grep -qi -- "$marker" \
           && { [ -z "$gone" ] || ! printf '%s\n' "$screen" | grep -qi -- "$gone"; }; then
            say "on the $name page (saw '$marker'${gone:+, and '$gone' is gone})"
            sleep 2
            shot "$name"
            return 0
        fi
        tries=$((tries + 1))
        if ! $VMCTL clicktext --qmp "$QMP" --text "Next" --clicks 1 --retry 1 --wait 1 >/dev/null 2>&1; then
            $VMCTL click --qmp "$QMP" --x "$NEXT_X" --y "$NEXT_Y" >/dev/null 2>&1 || true
        fi
        sleep 3
    done
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-$name.txt" 2>&1 || true
    die "could not reach the $name page; see $OUT/failed-$name.txt"
}

fill() {
    label=$1
    text=$2
    # The field is directly below its label, not to the right of it: run 61
    # clicked the word "name" and then 220, 120, 320 and 40 pixels to its right,
    # which is the row of the next question, and the only reason anything was
    # typed at all is that the login field caught it. The offsets are pairs now,
    # and the first one is straight below.
    for offset in "0 24" "0 44" "0 0" "120 24" "220 0"; do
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
        screen=$($VMCTL ocr --qmp "$QMP" 2>/dev/null || true)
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

fill_at() {
    label=$1
    x=$2
    y=$3
    text=$4
    $VMCTL click --qmp "$QMP" --x "$x" --y "$y" >/dev/null 2>&1 || true
    sleep 1
    $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
    $VMCTL type --qmp "$QMP" --text "$text"
    sleep 1
    screen=$($VMCTL ocr --qmp "$QMP" 2>/dev/null || true)
    landed=1
    for word in $text; do
        printf '%s\n' "$screen" | grep -qi -- "$word" || landed=0
    done
    if [ "$landed" = "1" ]; then
        say "typed '$text' into the $label field at $x,$y"
        return 0
    fi
    say "the $label field at $x,$y did not take '$text'"
    return 1
}

fill_secret_at() {
    label=$1
    x=$2
    y=$3
    text=$4
    # Dots, so nothing can be read back. The position is the only evidence.
    $VMCTL click --qmp "$QMP" --x "$x" --y "$y" >/dev/null 2>&1 || true
    sleep 1
    $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
    $VMCTL type --qmp "$QMP" --text "$text"
    sleep 1
    say "typed the password into the $label field at $x,$y"
    return 0
}

cleanup() {
    rc=$?
    if [ -S "$QMP" ]; then
        $VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true
    fi
    explain_exit "$rc"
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
advance 2-locale.png "Zone"

say "keyboard"
advance 3-keyboard.png "model"

say "disk: erase and install, already selected"
advance 4-disk.png "Erase"

# --- the password pair, and the box under it -------------------------------
type_in_chunks() {
    rest=$1
    while [ -n "$rest" ]; do
        piece=$(printf '%s' "$rest" | cut -c1-6)
        rest=$(printf '%s' "$rest" | cut -c7-)
        $VMCTL type --qmp "$QMP" --text "$piece"
        sleep 0.3
    done
}

clear_field() {
    $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
    $VMCTL key --qmp "$QMP" --keys backspace >/dev/null 2>&1 || true
}

# The page is the only thing that can compare two password boxes, and it does:
# "Your passwords do not match!" appears under them the moment they differ. That
# is the read-back, and it is better than counting dots. Both boxes are cleared
# and retyped together on every attempt, because typing a second time on top of
# half a box is how run 91's two boxes came to hold different text - 17 dots in
# one and 13 in the other, for a 24-character passphrase typed in one burst.
# Three attempts, then it fails here rather than on a page it cannot leave.
fill_password_pair() {
    attempt=0
    while [ "$attempt" -lt 3 ]; do
        attempt=$((attempt + 1))
        clear_field
        type_in_chunks "$PASSWORD"
        $VMCTL key --qmp "$QMP" --keys tab >/dev/null 2>&1 || true
        clear_field
        type_in_chunks "$PASSWORD"
        sleep 1
        screen=$($VMCTL ocr --qmp "$QMP" 2>/dev/null || true)
        if printf '%s\n' "$screen" | grep -qi 'do not match'; then
            say "attempt $attempt: the page says the two boxes do not match; clearing both and typing again"
            $VMCTL key --qmp "$QMP" --keys shift,tab >/dev/null 2>&1 || true
            continue
        fi
        if printf '%s\n' "$screen" | grep -qi 'too short'; then
            say "attempt $attempt: the page says the password is too short; clearing both and typing again"
            $VMCTL key --qmp "$QMP" --keys shift,tab >/dev/null 2>&1 || true
            continue
        fi
        say "the page accepts the password in both boxes (attempt $attempt)"
        return 0
    done
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-password.txt" 2>&1 || true
    shot 5-account-password-failed.png
    die "the two password boxes would not agree after 3 attempts; see 5-account-password-failed.png"
}

# The brightest pixel inside the square before "Log in automatically without
# asking for the password". A tick is a light glyph on a dark square, which no
# amount of OCR will report, so the square is measured instead.
#
# Every way this can fail to measure returns empty rather than an error. Run 99
# died here without a word in its own log: the walk runs under set -eu, the
# measurement returned 1 when the label was not where it expected, and a bare
# exit status in an assignment ended the run silently one step after the
# passwords were accepted.
autologin_brightness() {
    words=$($VMCTL ocr --qmp "$QMP" 2>/dev/null || true)
    row=$(printf '%s\n' "$words" | awk 'tolower($1)=="automatically" && $2=="at" {split($3,a,","); print a[2]; exit}')
    if [ -z "${row:-}" ]; then
        say "the autologin label is not in the OCR, so its box cannot be measured"
        return 0
    fi
    left=$(printf '%s\n' "$words" | awk -v ry="$row" '$2=="at" {split($3,a,","); if (a[2]>=ry-10 && a[2]<=ry+10 && (min=="" || a[1]<min)) min=a[1]} END{if (min!="") print min}')
    if [ -z "${left:-}" ]; then
        say "no words on the autologin row, so its box cannot be measured"
        return 0
    fi
    BOX_X=$((left - 17))
    BOX_Y=$((row))
    $VMCTL probe --qmp "$QMP" --x $((left - 26)) --y $((row - 9)) --w 18 --h 18 2>/dev/null \
        | sed -n 's/.*brightest=\([0-9]*\).*/\1/p'
    return 0
}

# Ticked, Calamares wants a home directory for the account it is about to log
# into by itself, which is a better explanation of run 91's "No Home Directory"
# than the passwords were. So it is asserted before Next, and if it is ticked it
# is unticked deliberately and said so. A box that cannot be measured is said so
# and left alone: guessing would tick it.
assert_autologin_unticked() {
    before=$(autologin_brightness || true)
    case "${before:-}" in
        ''|*[!0-9]*)
            say "the autologin box could not be measured; leaving it alone and carrying on"
            return 0
            ;;
    esac
    if [ "$before" -lt 170 ]; then
        say "the autologin box is unticked (brightest pixel in it: $before)"
        return 0
    fi
    say "the autologin box reads as ticked (brightest pixel in it: $before); clicking it off"
    $VMCTL click --qmp "$QMP" --x "$BOX_X" --y "$BOX_Y" >/dev/null 2>&1 || true
    sleep 1
    after=$(autologin_brightness || true)
    case "${after:-}" in
        ''|*[!0-9]*) after=$before ;;
    esac
    if [ "$after" -lt "$before" ]; then
        say "the autologin box is unticked now (brightest pixel in it: $after)"
        return 0
    fi
    # The click made it brighter or changed nothing, which means the reading is
    # what is wrong here, not the box. Put it back and carry on rather than
    # dying on my own misreading.
    say "the box did not get darker (was $before, now $after); it may have been empty, so it is clicked back"
    $VMCTL click --qmp "$QMP" --x "$BOX_X" --y "$BOX_Y" >/dev/null 2>&1 || true
    sleep 1
    $VMCTL ocr --qmp "$QMP" > "$OUT/autologin-state.txt" 2>&1 || true
    return 0
}

say "account"
# The partition page comes before this one and its radio is already on "Erase
# disk", so the page only needs its Next pressed. Without this line the walk
# photographs the partition page as 4-disk.png and then tries to type a name
# into it - which is what run 57's "could not type into 'name'" was, on a run
# that had not even left the welcome page.
# The marker is the third question on the Users page, not the "Repeat
# Password" placeholder: that placeholder is drawn greyed until a login name
# exists, and tesseract does not read it at all (run 63's dump of the page it
# could not recognise is the Users page, with every question on it but no
# "Repeat").
advance 5-account.png "computer?"
fill_at "name" "$NAME_X" "$NAME_Y" "$FULLNAME" || fill "your" "$FULLNAME"
# Tab through the rest of the form, not a click on each box.
#
# The password boxes are disabled until the login name has been set, and a click
# on a disabled box does nothing at all - the focus stays where it was. Run 81
# clicked the password box at 378,388, the focus never left the name field, and
# the password replaced the name: the frame reads "zient-installer-proof-42"
# where the name should be, with the login name derived from it as "zie".
#
# Tab walks the form in its own order - login name, computer name, password,
# repeat password - whatever is enabled and wherever the boxes are drawn.
# Wait for the page to have set the login name itself before walking on. The
# password boxes are disabled until it has, and a fixed delay is a guess: the
# name is typed, the page derives the login name from it, and only then is the
# rest of the form usable. "zientu" is what it derives from "Zient User".
$VMCTL wait-text --qmp "$QMP" --text "zientu" --timeout 30 --wait 2 >/dev/null 2>&1 || \
    say "the login name has not appeared yet; walking on anyway"
$VMCTL key --qmp "$QMP" --keys tab >/dev/null 2>&1 || true
$VMCTL key --qmp "$QMP" --keys tab >/dev/null 2>&1 || true
$VMCTL key --qmp "$QMP" --keys tab >/dev/null 2>&1 || true
fill_password_pair
assert_autologin_unticked
shot 5-account-filled.png
# The Summary page is named by a word the sidebar also carries, so it is only
# the Summary page when the Users page's own question is gone with it.
advance 6-summary.png "Summary" "What is your name?"

# --- 3. the install --------------------------------------------------------
say "summary: install"
# By position, not by the word. "Install" is also the name of the step in the
# sidebar on every page, and that is the one tesseract is most confident about:
# run 67 clicked it at 218,488, which is the sidebar, and nothing happened.
$VMCTL click --qmp "$QMP" --x "$NEXT_X" --y "$NEXT_Y" >/dev/null 2>&1 || true
sleep 3
shot 7-confirm.png
# Calamares asks once more before it writes, and the dialog's own button is the
# default one, so Enter takes it.
$VMCTL key --qmp "$QMP" --keys ret >/dev/null 2>&1 || true
sleep 5
shot 7-installing.png

say "waiting for the install to finish (this is the long one)"
# "Done" is on the Finish page whether the install worked or not - Calamares
# leaves the same button there when it has failed - so the wait is for "Done"
# with an eye on the error dialog. Run 75's 7-installing.png is that dialog
# ("Installation Failed ... rsync failed with error code 127") and the driver
# read "Done" straight through it and announced the install had finished.
# Fifteen minutes, not forty: the workflow bounds this step at twenty-five, and a
# wait that outlives the step never gets to photograph anything.
deadline=$(( $(date +%s) + 900 ))
finished=0
while [ "$(date +%s)" -lt "$deadline" ]; do
    if $VMCTL wait-text --qmp "$QMP" --text "Failed" --timeout 4 --wait 2 >/dev/null 2>&1; then
        $VMCTL ocr --qmp "$QMP" > "$OUT/failed-install.txt" 2>&1 || true
        shot 8-install-failed.png
        die "the install failed; see 8-install-failed.png and failed-install.txt"
    fi
    if $VMCTL wait-text --qmp "$QMP" --text "Done" --timeout 4 --wait 2 >/dev/null 2>&1; then
        finished=1
        break
    fi
    sleep 8
done
if [ "$finished" != "1" ]; then
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-finished.txt" 2>&1 || true
    shot 8-never-finished.png
    die "the install never reached its last screen"
fi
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
