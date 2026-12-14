#!/bin/sh
# Prove an installed Zient updates itself with nobody touching it.
#
#   iso/ci/update-proof.sh --disk mkosi.output/installed.img --repo mkosi.output/repo/www --version 26.04.2
#
# What happens: the repository is republished with a newer zient-desktop, an
# HTTP server offers it at the address the installed system's apt is pointed at,
# and the machine boots. Nothing is clicked and nothing is typed to make the
# update happen - the timer that shipped in the image does it. The two photos
# are of the same terminal on that machine: the version it has when it boots,
# and the version it has later without anyone having asked for anything.
#
# The photo is the point. A log on the host saying "the guest updated" is a claim
# about a machine; a picture of the machine's own screen saying 26.04.2 is the
# machine.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
VMCTL="python3 $HERE/vmctl.py"

DISK=""
OUT=$ROOT/screenshots
REPO=""
VERSION=26.04.2
PORT=8080
PASSWORD=zient2026
WAIT_FOR_UPDATE=${WAIT_FOR_UPDATE:-600}

say() { printf '\n=== %s  %s\n' "$(date -u +%H:%M:%S)" "$*"; }
die() { printf '\n!!! %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --disk) DISK=$2; shift 2 ;;
        --out) OUT=$2; shift 2 ;;
        --repo) REPO=$2; shift 2 ;;
        --version) VERSION=$2; shift 2 ;;
        --port) PORT=$2; shift 2 ;;
        -h|--help) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ -n "$DISK" ] || die "pass --disk, the disk the installer wrote"
[ -f "$DISK" ] || die "no disk at $DISK"
[ -n "$REPO" ] || die "pass --repo, the directory to serve as the repository root"
# The disk has to be one the installer actually wrote. An install that failed
# still leaves the empty disk it was about to write to, and updating nothing is
# not a proof of anything: the install stage leaves this file behind when it
# finished.
[ -f "$OUT/install-proof.txt" ] || die "the install stage did not finish, so there is no installed system to update; see $OUT"
mkdir -p "$OUT"
# Absolute from here on: the HTTP server and the guests run from other
# directories, and a relative path stops meaning the same place after a cd.
OUT=$(cd "$OUT" && pwd)

# --- the newer release -----------------------------------------------------
# The repository the installed machine was pointed at is republished with a
# higher version of the one package that says which release this is. That is
# what a real update is: the same address, a new index, a new package.
say "publishing zient-desktop $VERSION into $REPO"
GNUPGHOME=${GNUPGHOME:-$ROOT/mkosi.output/gnupg} \
    "$ROOT/repo/build-repo.sh" --out "$REPO/apt" --version "$VERSION" || \
    die "could not republish the repository"

say "serving $REPO on port $PORT"
(cd "$REPO" && python3 -m http.server "$PORT" --bind 0.0.0.0 >"$OUT/repo-http.log" 2>&1) &
HTTP_PID=$!
sleep 2
curl -fsS "http://127.0.0.1:$PORT/apt/dists/resolute/InRelease" >/dev/null \
    || die "the repository is not answering on port $PORT"

QMP=$OUT/qmp-update.sock
cleanup() {
    [ -S "$QMP" ] && $VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true
    kill "$HTTP_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# --- the machine -----------------------------------------------------------
say "booting the installed system"
$VMCTL start --disk "$DISK" --qmp "$QMP" --serial "$OUT/serial-update.log" \
    --memory 4096 --cpus 2 --log "$OUT/qemu-update.log"

waited=0
until [ "$waited" -ge 600 ]; do
    if $VMCTL shot --qmp "$QMP" --out "$OUT/10-update-booting.png" --retry 1 --wait 0 --min-colours 400 >/dev/null 2>&1; then
        say "desktop after ${waited}s"
        break
    fi
    sleep 15
    waited=$((waited + 15))
done
[ "$waited" -lt 600 ] || die "the installed system never drew a desktop"
sleep 20

# Signed in already, unless gdm is showing a login screen; then it is answered
# with the password the installer was given.
$VMCTL ocr --qmp "$QMP" > "$OUT/10-update-session-check.txt" 2>&1 || true
if grep -qi "sign in\|password\|log in" "$OUT/10-update-session-check.txt"; then
    say "a login screen is up; signing in"
    $VMCTL type --qmp "$QMP" --text "$PASSWORD"
    sleep 1
    $VMCTL key --qmp "$QMP" --keys ret
    sleep 15
fi

# A terminal is the only place a version number can be read. GNOME opens one
# from the overview: Super, then its name, then Enter. That is the person
# looking at the machine, not the person updating it.
open_terminal() {
    $VMCTL key --qmp "$QMP" --keys esc >/dev/null 2>&1 || true
    sleep 1
    $VMCTL key --qmp "$QMP" --keys meta_l
    sleep 3
    $VMCTL type --qmp "$QMP" --text "terminal"
    sleep 2
    $VMCTL key --qmp "$QMP" --keys ret
    sleep 8
}

run() {
    $VMCTL type --qmp "$QMP" --text "$1"
    sleep 1
    $VMCTL key --qmp "$QMP" --keys ret
    sleep "$2"
}

open_terminal
shot() { $VMCTL shot --qmp "$QMP" --out "$OUT/$1" --retry 3 --wait 3 || say "WARNING: $1 did not draw"; }

say "what the machine has now"
# One line, because a terminal window is small and the number has to be legible
# in the photo.
run "echo ZIENT NOW \$(cat /usr/share/zient/release) \$(dpkg-query -W zient-desktop)" 3
shot 11-before-update.png
# What the photo says, in words, so the report does not depend on someone
# looking at a picture: if the timer has already fired by the time this runs,
# the before photo is not a before and that has to be visible.
$VMCTL ocr --qmp "$QMP" > "$OUT/11-before-update.txt" 2>&1 || true
grep -q '26\.04\.1' "$OUT/11-before-update.txt" \
    && say "the machine is still on 26.04.1; the before photo is a before" \
    || say "WARNING: the machine is no longer on 26.04.1 at the first photo"

say "waiting ${WAIT_FOR_UPDATE}s for the timer to do its work, touching nothing"
sleep "$WAIT_FOR_UPDATE"

say "what the machine has after"
run "echo ZIENT NOW \$(cat /usr/share/zient/release) \$(dpkg-query -W zient-desktop)" 3
shot 12-after-update.png
run "systemctl list-timers zient-update.timer --no-pager | head -3" 3
shot 13-timer.png
run "journalctl -u zient-update.service --no-pager | tail -12" 4
shot 14-update-journal.png

say "done"
