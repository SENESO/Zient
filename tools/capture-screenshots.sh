#!/bin/bash
# Boot the built image headless and take the screenshots.
#
# Everything this script says is also written to $OUT_DIR/capture.log, so a run
# that dies before its first photograph still leaves the reason in the
# artifacts. Runs 77, 79 and 81 published nothing but an empty console, and
# there was no way to tell where they stopped.
#
# The guest is driven through the monitor socket, but the timing comes from the
# guest's own console: a picture is only worth taking once the thing that draws
# it has started. Waiting a fixed number of seconds instead is what produced a
# run whose only screenshots were the boot menu, twice.
#
#   0-boot.png      the boot menu, as the guest shows it
#   1-firstrun.png  the session as it first appears, with the first-run window
#   2-desktop.png   the same desktop with the first-run window closed
#   3-overview.png  Super, for the overview and the blur behind it
#   4-window.png    Files, started inside the session over the serial console
#   5-store.png     the store, started the same way
#
# There is no login screen to photograph: the image signs its own account in.
# The first-run window has to be closed before the app shots, because while it
# holds focus the keystrokes go into its own widgets: run 27 and run 29 both
# photographed its language dropdown instead of the window they asked for.
#
# A shot that never draws does not stop the ones after it: the point of the run
# is to learn what the guest is doing, and a blank frame next to the console log
# says more than a job that exits on the first miss.
set -eu

OUT_DIR=${1:-screenshots}
mkdir -p "$OUT_DIR"
exec > >(tee -a "$OUT_DIR/capture.log") 2>&1
MEMORY=${MEMORY:-4096}
CPUS=${CPUS:-2}
HERE=$(dirname "$0")
ROOT=$(cd "$HERE/.." && pwd)

say() { printf 'zient: %s\n' "$*"; }
die() { printf 'zient: %s\n' "$*" >&2; exit 1; }

image=$(ls -1t "$ROOT"/mkosi.output/*.raw 2>/dev/null | head -1 || true)
[ -n "$image" ] || die "no image in mkosi.output; run tools/build-image.sh first"
mkdir -p "$OUT_DIR"
MON="$OUT_DIR/monitor.sock"
CONSOLE="$OUT_DIR/console.log"
CONSOLE_SOCK="$OUT_DIR/console.sock"
rm -f "$MON" "$CONSOLE"

SHARE="$OUT_DIR/share"
rm -rf "$SHARE"
mkdir -p "$SHARE"
# 9p with security_model=none lets the guest ask for any uid, and the guest
# sequence runs as zient (1000). A directory owned by the runner at 0755 is
# then not writable by it, which is one of the two reasons a run can end with
# "the guest wrote no stage markers at all".
chmod 0777 "$SHARE"
# The guest appends to these from several processes; created here, world
# writable, so the guest never has to create them itself.
: > "$SHARE/stage.txt"; chmod 0666 "$SHARE/stage.txt"
: > "$SHARE/trace.txt"; chmod 0666 "$SHARE/trace.txt"

say "booting $image"
"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" --console "$CONSOLE" \
    --console-socket "$CONSOLE_SOCK" --share "$SHARE" --capture \
    --memory "$MEMORY" --cpus "$CPUS" --allow-tcg >"$OUT_DIR/vm.log" 2>&1 &
VM_PID=$!

cleanup() {
    kill "$VM_PID" 2>/dev/null || true
    wait "$VM_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# The console is coloured, and the escape codes sit inside the strings that
# matter ("Started <esc>gdm.service"), so it is read with them stripped.
ESC=$(printf '\033')
plain_console() {
    [ -f "$CONSOLE" ] || return 1
    sed "s/${ESC}\[[0-9;]*[a-zA-Z]//g; s/${ESC}\][^$(printf '\007')]*$(printf '\007')//g" "$CONSOLE"
}

wait_for_console() {
    pattern=$1
    limit=$2
    waited=0
    while [ "$waited" -lt "$limit" ]; do
        if plain_console 2>/dev/null | grep -q -- "$pattern"; then
            say "console reached '$pattern' after ${waited}s"
            return 0
        fi
        sleep 5
        waited=$((waited + 5))
    done
    say "WARNING: the console never showed '$pattern' within ${limit}s"
    plain_console 2>/dev/null | tail -30 | sed 's/^/    /' || true
    return 1
}

monitor_cmd() {
    python3 - "$MON" "$1" <<'PY' || true
import socket, sys, time
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sys.argv[1])
client.settimeout(5)
time.sleep(0.3)
try:
    client.recv(65536)
except Exception:
    pass
client.sendall((sys.argv[2] + "\n").encode())
time.sleep(0.5)
try:
    print(client.recv(65536).decode(errors="replace").strip())
except Exception as error:
    print("no reply: %s" % error)
client.close()
PY
}

# The variables here are local and named apart from the loop's, because `name`
# in the loop is the stage's name and this function was overwriting it: after
# the picture was taken, `name` held "stage-2-desktop.png.png", so every check
# that compared it against a stage - the copy under the plain name, the store's
# copy, and the control centre's click - quietly stopped matching. Three runs
# of "the step never ran" came from this one line.
shot() {
    local shot_name=$1
    local shot_retry=${2:-6}
    local shot_wait=${3:-10}
    "$HERE/vm-screenshot.sh" --wait "$shot_wait" --retry "$shot_retry" "$MON" "$OUT_DIR/$shot_name" || {
        say "WARNING: $shot_name never drew; keeping the last frame and moving on"
        return 1
    }
}

tries=0
while [ ! -S "$MON" ]; do
    tries=$((tries + 1))
    [ "$tries" -gt 60 ] && die "the guest never opened its monitor socket; see $OUT_DIR/vm.log"
    sleep 2
done

say "monitor socket is up; guest run state: $(monitor_cmd 'info status' | tr '\n' ' ')"
shot 0-boot.png 1 0 || true

# From here the guest does the work. A systemd unit inside it opens the wizard,
# photographs it, opens the store, photographs that, records the clip and runs
# the blur smoke test, writing each picture straight into the share the host
# offered. The only thing this script does is watch stage.txt, so a stage that
# does not happen is a line in that file rather than a picture that quietly is
# not there.
# The dumb path first, and it does not depend on anything the guest runs: the
# image autostarts the wizard, the store at 20 seconds and a file manager at 30
# whenever the host asked for a capture, and the monitor photographs whatever is
# on screen at fixed offsets. If the desktop comes up at all, these four frames
# exist, whatever the share and the units did.
wait_for_console 'user@1000.service' 420 || true
say "taking the four timed frames"
# Named as fallbacks, not as the frames they resemble. Run 123 published a
# 5-store.png that was this timed frame, taken twenty-five seconds after login
# and before the guest sequence had started, and it was an empty desktop: a
# file with the right name and the wrong picture, which is worse than a missing
# one. The real store frame is the guest's store-drawn stage below.
sleep 15
shot fallback-1-firstrun.png 4 5 || true
sleep 10
shot fallback-5-store.png 4 5 || true
sleep 10
shot fallback-7-blur.png 4 5 || true
sleep 10
shot fallback-9-last-frame.png 4 5 || true

STAGE="$SHARE/stage.txt"
deadline=$((SECONDS + 300))
WOKE=""
seen=0
# One frame per stage, taken by the monitor. The guest cannot photograph itself:
# GNOME 50 answers the shell screenshot method with AccessDenied, which is what
# run 94's trace says. So the guest decides when, by writing a stage line, and
# A frame is evidence only once it is off this branch. ci-results is a single
# orphan commit per publish, so the next run's publish overwrites it: runs 134
# and 139 were both lost that way. Copy a run's frames out before pushing.
# the host takes the picture. A stage that does not happen leaves a line and no
# picture, which is exactly the difference worth seeing.
say "following the guest's stage markers, one frame per stage"
while [ "$SECONDS" -lt "$deadline" ]; do
    if [ -f "$STAGE" ]; then
        total=$(grep -c . "$STAGE" 2>/dev/null || true)
        if [ "${total:-0}" -gt "$seen" ]; then
            # Only stage lines, which start with a timestamp. The block that
            # writes the session facts appends its own shell trace, and run 96
            # photographed every line of it: forty-five frames of shell noise.
            tail -n "+$((seen + 1))" "$STAGE" | grep -E '^[0-9]{2}:[0-9]{2}:[0-9]{2} ' \
              | while IFS= read -r line; do
                name=$(printf '%s\n' "$line" | awk '{ $1 = ""; sub(/^ /, ""); print }' \
                       | sed 's/^MISSING //' | tr ' /:' '___' | cut -c1-40)
                [ -n "$name" ] || continue
                say "stage: $name"
                shot "stage-$name.png" 1 1 || true
                # The handshake. A stage the guest wants photographed in a
                # particular state says so by waiting for this file, so the
                # picture is of the state that was asked for rather than of
                # whatever the screen showed when the host caught up. Runs 127
                # and 128 both photographed the store after the maximize that
                # came two stages later, and no delay is the right length for a
                # backlog that changes length.
                if [ -s "$OUT_DIR/stage-$name.png" ]; then
                    : > "$SHARE/shot-$name.done"
                fi
                # One stage is the picture the design is judged on, and it
                # keeps the name people look for. The store waits for its own
                # ready marker before saying this, so the frame is of a drawn
                # window rather than of the second before one.
                if [ "$name" = "store-drawn" ] && [ -s "$OUT_DIR/stage-$name.png" ]; then
                    cp "$OUT_DIR/stage-$name.png" "$OUT_DIR/5-store.png"
                fi
                # The guest cannot photograph itself - GNOME 50 refuses its
                # screenshot call with AccessDenied - so every picture here is
                # the host's, and the guest's "MISSING <file>" marker is the
                # stage name, not a failure. Stripped above, so the desktop and
                # first-run frames land under the names people look for instead
                # of stage-MISSING_2-desktop.png.png.
                # The stage names carry the file's extension: the guest writes
                # "MISSING 2-desktop.png", so the name here is "2-desktop.png".
                # These patterns were exact strings without the extension, so
                # this arm never matched once - the desktop and first-run copies
                # under the plain names never happened, and the click below
                # never ran in two runs running.
                case "$name" in
                    1-firstrun*|2-desktop*|8-blur-over-window*|3-files*)
                        # The name already carries the extension the guest wrote
                        # ("MISSING 2-desktop.png"), so the copy must not add a
                        # second one. It did, and wrote 2-desktop.png.png: run
                        # 182's publish listed 2-desktop.png as missing and the
                        # frame people look for was never there - for every name
                        # in this list, not only the desktop.
                        case "$name" in
                            *.png) kept="$name" ;;
                            *)     kept="$name.png" ;;
                        esac
                        if [ -s "$OUT_DIR/stage-$name.png" ]; then
                            cp "$OUT_DIR/stage-$name.png" "$OUT_DIR/$kept"
                            say "kept $kept"
                        else
                            # Not a warning. A stage the guest announced and the
                            # host did not photograph leaves the name people
                            # look for missing, and the summary below fails the
                            # run for it rather than leaving a green build with
                            # no picture.
                            say "FAILED: nothing at stage-$name.png, so $kept is missing"
                        fi
                        # The control centre's own click, taken from the desktop
                        # stage so it cannot be missed: a frame of the desktop
                        # proves the bar draws, and only a frame of an open menu
                        # proves the button opens one. The guest writes the
                        # button's centre from the shell's journal; the click is
                        # the monitor's, because the guest cannot move a Wayland
                        # pointer. A miss leaves a picture of the desktop and the
                        # log says what the monitor was asked to do.
                        case "$name" in
                        2-desktop*)
                            coords=$(cat "$SHARE/status-geometry.txt" 2>/dev/null || true)
                            say "control centre at ${coords:-unknown}"
                            say "pointing devices: $(monitor_cmd 'info mice' | tr '\n' ' ')"
                            if [ -n "${coords:-}" ]; then
                                monitor_cmd "mouse_move ${coords}" >/dev/null
                                monitor_cmd 'mouse_button 1' >/dev/null
                                monitor_cmd 'mouse_button 0' >/dev/null
                                sleep 2
                                shot "status-menu.png" 1 1 || true
                                monitor_cmd 'mouse_button 1' >/dev/null
                                monitor_cmd 'mouse_button 0' >/dev/null
                                sleep 1
                            fi
                            # The application grid, from the launcher's own
                            # click: the one picture that shows which icons the
                            # system draws rather than saying so.
                            launcher=$(cat "$SHARE/dock-geometry.txt" 2>/dev/null || true)
                            say "launcher at ${launcher:-unknown}"
                            if [ -n "${launcher:-}" ]; then
                                monitor_cmd "mouse_move ${launcher}" >/dev/null
                                monitor_cmd 'mouse_button 1' >/dev/null
                                monitor_cmd 'mouse_button 0' >/dev/null
                                sleep 3
                                shot "app-grid.png" 1 1 || true
                                monitor_cmd 'sendkey esc' >/dev/null
                                sleep 2
                            fi
                            # The dock under the pointer, so the magnification
                            # the extension has had since run 101 is finally in
                            # a picture instead of in a claim.
                            say "dock magnification: $(monitor_cmd 'mouse_move 640 745' | tr '\n' ' ')"
                            sleep 1
                            shot "dock-magnified.png" 1 1 || true
                            monitor_cmd 'mouse_move 200 400' >/dev/null
                            sleep 1
                            : > "$SHARE/desktop-extra.done"
                            ;;
                        esac
                        ;;
                esac
            done
            seen=$total
        fi
    fi
    if [ -f "$STAGE" ] && grep -q ' suspend$' "$STAGE" && [ -z "$WOKE" ]; then
        say "the guest suspended; waking it"
        monitor_cmd 'system_wakeup' >/dev/null || say "WARNING: system_wakeup was refused"
        WOKE=1
    fi
    if [ -f "$STAGE" ] && grep -q ' done$' "$STAGE"; then
        say "the guest finished its sequence"
        break
    fi
    if ! kill -0 "$VM_PID" 2>/dev/null; then
        say "WARNING: the guest exited before it finished; see vm.log"
        break
    fi
    sleep 2
done

if [ -f "$STAGE" ]; then
    say "stage markers:"
    sed 's/^/    /' "$STAGE"
else
    say "WARNING: the guest wrote no stage markers at all"
fi

# The monitor's screendump is the independent fallback: it works whether or not
# the guest cooperates. If the guest produced nothing, this is what is left.
shot 9-final-frame.png 2 5 || true

say "stopping the guest"
kill "$VM_PID" 2>/dev/null || true
sleep 2

# Collect what the guest wrote.
for produced in "$SHARE"/*.png "$SHARE"/*.webm "$SHARE"/*.log; do
    # An empty file is not a picture. The guest's own screenshot attempt leaves a
    # zero-byte file when GNOME refuses it, and run 125's collection copied that
    # over the store frame the host had already saved under the same name.
    [ -s "$produced" ] || continue
    [ -f "$produced" ] || continue
    mv "$produced" "$OUT_DIR/"
done
# Everything the guest wrote for us: the stage markers, the session facts, the
# wizard's header tree, and the markers the opener and the unit leave behind.
for produced_txt in "$SHARE"/*.txt; do
    [ -f "$produced_txt" ] || continue
    cp "$produced_txt" "$OUT_DIR/$(basename "$produced_txt")"
done

if ! ls "$OUT_DIR"/*.png >/dev/null 2>&1; then
    say "WARNING: no photographs came out of the guest"
fi

# Every step, and whether its picture exists - and whether it is a picture at
# all. A step that never ran leaves no error anywhere: it leaves an absence, and
# three runs of "the step never ran" cost a day because the absence was read as
# a success. Two names with one digest are one photograph, which means a step
# caught the wrong state rather than a new one.
say "capture steps:"
pairs=$(mktemp)
incomplete=""
for expected in 0-boot.png 1-firstrun.png 2-desktop.png 3-files.png 5-store.png \
                8-blur-over-window.png status-menu.png app-grid.png dock-magnified.png \
                9-final-frame.png; do
    if [ ! -s "$OUT_DIR/$expected" ]; then
        say "  $expected: MISSING"
        incomplete="$incomplete $expected"
        continue
    fi
    digest=$(sha256sum "$OUT_DIR/$expected" 2>/dev/null | cut -c1-16 || true)
    if [ -z "$digest" ]; then
        say "  $expected: present, but its hash could not be read"
        incomplete="$incomplete $expected(unreadable-hash)"
        continue
    fi
    say "  $expected: present, $(wc -c < "$OUT_DIR/$expected") bytes, $digest"
    printf '%s %s\n' "$digest" "$expected" >> "$pairs"
done
sort "$pairs" | awk 'NF == 2 { if ($1 == last) printf "  DUPLICATE: %s is the same picture as %s\n", $2, prev; last = $1; prev = $2 }' \
    | while IFS= read -r line; do say "$line"; done
rm -f "$pairs"

# A frame that is not there, or whose bytes cannot be hashed, is a failed
# capture: it used to be a line in this summary and the run still went green,
# which is how a build with no desktop frame looked healthy for two runs.
if [ -n "$incomplete" ]; then
    die "the capture is incomplete:$incomplete. A stage that was announced and not photographed is a failure, not a footnote."
fi

# The clip comes out of the share as a file. Eight frames are cut from it as
# well: a video that will not decode still leaves a record of what moved.
if [ -s "$OUT_DIR/6-motion.webm" ]; then
    say "recording is $(wc -c < "$OUT_DIR/6-motion.webm") bytes"
    if command -v ffmpeg >/dev/null 2>&1; then
        ffmpeg -loglevel error -y -i "$OUT_DIR/6-motion.webm" -vf fps=8 "$OUT_DIR/6-motion-%02d.png" 2>/dev/null || true
    fi
else
    say "WARNING: the guest wrote no clip"
fi

say "screenshots in $OUT_DIR"
ls -1 "$OUT_DIR"/*.png 2>/dev/null || say "WARNING: no screenshots were produced"
