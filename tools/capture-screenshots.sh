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
QMP="$OUT_DIR/qmp.sock"
CONSOLE="$OUT_DIR/console.log"
CONSOLE_SOCK="$OUT_DIR/console.sock"
rm -f "$MON" "$QMP" "$CONSOLE"

SHARE="$OUT_DIR/share"
rm -rf "$SHARE"
mkdir -p "$SHARE"
# 9p with security_model=none lets the guest ask for any uid, and the guest
# sequence runs as zient (1000). A directory owned by the runner at 0755 is
# then not writable by it, which is one of the two reasons a run can end with
# "the guest wrote no stage markers at all".
chmod 0777 "$SHARE"
# Reference art belongs to the capture host, not the image. The guest only
# sees it on the temporary 9p share when taking comparison screenshots.
mkdir -p "$SHARE/reference"
install -m 0644 "$ROOT/ci/reference/finder-window.png" "$SHARE/reference/finder-window.png"
# The guest appends to these from several processes; created here, world
# writable, so the guest never has to create them itself.
: > "$SHARE/stage.txt"; chmod 0666 "$SHARE/stage.txt"
: > "$SHARE/trace.txt"; chmod 0666 "$SHARE/trace.txt"

say "booting $image"
"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" --qmp "$QMP" \
    --console "$CONSOLE" --console-socket "$CONSOLE_SOCK" --share "$SHARE" --capture \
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

# The guest's pointing device is the vmmouse, and it is absolute: the monitor's
# `mouse_move dx dy` sends a relative event, which an absolute device drops. In
# run 183 the cursor sat on the same pixel in every frame - desktop, status
# menu, app grid, dock - while the harness asked for the control centre, the
# launcher and the dock in turn, so every click landed wherever the pointer
# already was, and status-menu.png was a picture of a menu that never opened.
# input-send-event addresses the absolute axes in 0..32767, which is the only
# way to put this pointer somewhere on purpose - and it exists only in QMP, not
# in the human monitor: run 190 sent it to the monitor and QEMU answered
# "unknown command: 'input-send-event'", so no absolute event was ever
# delivered. The events go over the control socket now.
#
# The move is not trusted until it is proved, and QEMU cannot say where the
# pointer is: query-mice reports each device's name, index, current and absolute
# (qapi/ui.json, MouseInfo) and no position at all. Run 191 is what that costs -
# every event was accepted, {"return": {}} each time, and the read-back could
# read nothing, so the guard refused every click and no menu ever opened.
#
# The proof comes from the screen instead: a frame before the move, a frame
# after it, and the cursor's own pixels are the difference. A move that did
# nothing leaves the two frames identical; a move that landed puts changed
# pixels exactly where the click is about to be sent.
qmp() {  # json command, prints QEMU's reply
    python3 - "$QMP" "$1" <<'PY' || true
import json, socket, sys
path, cmd = sys.argv[1], sys.argv[2]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(path)
s.settimeout(5)
f = s.makefile("rw")
f.readline()
reply = {}
for request in ({"execute": "qmp_capabilities"}, json.loads(cmd)):
    f.write(json.dumps(request) + "\n")
    f.flush()
    while True:
        line = f.readline()
        if not line:
            break
        reply = json.loads(line)
        if "return" in reply or "error" in reply:
            break
print(json.dumps(reply))
PY
}

grab_ppm() {  # path - one raw frame, waiting for the file to stop growing
    rm -f "$1"
    python3 - "$MON" "$1" <<'PY' || true
import os, socket, sys, time
sock_path, target = sys.argv[1], sys.argv[2]
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sock_path)
client.settimeout(5)
time.sleep(0.2)
try:
    client.recv(65536)
except Exception:
    pass
client.sendall(("screendump %s\n" % target).encode())
size = -1
for _ in range(50):
    time.sleep(0.2)
    try:
        now = os.path.getsize(target)
    except OSError:
        continue
    if now == size and now > 0:
        break
    size = now
client.close()
PY
    [ -s "$1" ]
}

wait_stage_done() {  # stage [seconds] - the guest says when a stage's own work is finished
    stage=$1
    limit=${2:-60}
    waited=0
    while [ "$waited" -lt "$limit" ]; do
        if [ -f "$SHARE/stage-done.txt" ] \
           && awk -v want="$stage" '$1 == want { found = 1 } END { exit !found }' "$SHARE/stage-done.txt"; then
            say "the guest finished $stage: $(awk -v want="$stage" '$1 == want' "$SHARE/stage-done.txt" | tail -1)"
            return 0
        fi
        sleep 2
        waited=$((waited + 2))
    done
    say "WARNING: the guest never reported $stage done in ${limit}s, so the click is judged against a still screen and nothing else"
    return 1
}

settle_screen() {  # path - a frame of a screen that has stopped moving
    attempt=0
    while [ "$attempt" -lt 8 ]; do
        attempt=$((attempt + 1))
        grab_ppm "$1" || return 1
        sleep 1
        grab_ppm "$1.next.ppm" || return 1
        if [ "$(sha256sum < "$1")" = "$(sha256sum < "$1.next.ppm")" ]; then
            rm -f "$1.next.ppm"
            return 0
        fi
    done
    rm -f "$1.next.ppm"
    return 1
}

pointer_moved_to() {  # before.ppm after.ppm x y - prints "x y" where the cursor is now
    python3 - "$1" "$2" "$3" "$4" <<'PY'
import sys


def read_ppm(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"P6"):
        raise SystemExit(0)
    index, parts = 2, []
    while len(parts) < 3:
        while data[index:index + 1].isspace():
            index += 1
        if data[index:index + 1] == b"#":
            while data[index:index + 1] != b"\n":
                index += 1
            continue
        start = index
        while not data[index:index + 1].isspace():
            index += 1
        parts.append(int(data[start:index]))
    index += 1
    width, height, _ = parts
    return width, height, data[index:index + width * height * 3]


width, height, before = read_ppm(sys.argv[1])
width_after, height_after, after = read_ppm(sys.argv[2])
if not before or not after or (width, height) != (width_after, height_after):
    raise SystemExit(0)
want = (int(sys.argv[3]), int(sys.argv[4]))
stride = width * 3
changed = []
for y in range(height):
    row = y * stride
    if before[row:row + stride] == after[row:row + stride]:
        continue
    for x in range(width):
        pixel = row + x * 3
        if (abs(before[pixel] - after[pixel])
                + abs(before[pixel + 1] - after[pixel + 1])
                + abs(before[pixel + 2] - after[pixel + 2])) > 60:
            changed.append((x, y))
if not changed:
    print("nothing")
    raise SystemExit(0)
# The cursor is the change nearest the place the click is about to land, and its
# tip is the point the absolute event addressed, so the nearest changed pixel to
# that point is where the pointer is.
best = min(changed, key=lambda p: max(abs(p[0] - want[0]), abs(p[1] - want[1])))
print("%d %d" % best)
PY
}

pointer_move() {  # x y [what the position came from]
    px=$(( $1 * 32767 / 1279 ))
    py=$(( $2 * 32767 / 799 ))
    if ! grab_ppm "$OUT_DIR/.pointer-before.ppm"; then
        say "FAILED: no frame before the move, so a move cannot be proved and no click is sent"
        : > "$OUT_DIR/.pointer-failed"
        return 1
    fi
    say "pointer event: $(qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"abs\",\"data\":{\"axis\":\"x\",\"value\":$px}},{\"type\":\"abs\",\"data\":{\"axis\":\"y\",\"value\":$py}}]}}" | cut -c1-160)"
    sleep 0.3
    if ! grab_ppm "$OUT_DIR/.pointer-after.ppm"; then
        say "FAILED: no frame after the move, so a move cannot be proved and no click is sent"
        : > "$OUT_DIR/.pointer-failed"
        return 1
    fi
    got=$(pointer_moved_to "$OUT_DIR/.pointer-before.ppm" "$OUT_DIR/.pointer-after.ppm" "$1" "$2")
    # The note is what the position was read off, on the click's own line. Run
    # 283's click came from the cluster's rightmost ink, which was the control
    # centre's one-pixel glyph, and "the click changed nothing" then reads the
    # same whether the aim was the button or a pixel beside it. The extent is
    # printed above as well; this is the line a reader lands on first.
    say "pointer at ${got:-unreadable}, asked for $1 $2${3:+ ($3)}"
    # Three pixels at 1280x800 is about a cursor's own tip. The hot spot sits a
    # little inside the arrowhead, so a move that reports two pixels off is the
    # cursor being drawn from a slightly different origin than the one I assumed,
    # and failing that would have us chasing a phantom. Ten pixels off is the aim
    # being wrong, and that is a real fault: it fails here, before the click.
    case $got in
        nothing)
            say "FAILED: the frame did not change, so the pointer never moved and no click is sent"
            : > "$OUT_DIR/.pointer-failed"
            return 1
            ;;
        *" "*)
            gx=${got%% *}
            gy=${got##* }
            if [ "$gx" -ge $(( $1 - 3 )) ] && [ "$gx" -le $(( $1 + 3 )) ] \
               && [ "$gy" -ge $(( $2 - 3 )) ] && [ "$gy" -le $(( $2 + 3 )) ]; then
                return 0
            fi
            say "FAILED: the cursor is at $gx $gy, not at $1 $2, so no click is sent from here"
            : > "$OUT_DIR/.pointer-failed"
            return 1
            ;;
        *)
            say "FAILED: the frames could not be compared, so a move cannot be trusted and no click is sent"
            : > "$OUT_DIR/.pointer-failed"
            return 1
            ;;
    esac
}

pointer_click() {  # press and release, apart, because one instant is not a click
    qmp '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":true,"button":"left"}}]}}' >/dev/null
    sleep 0.2
    qmp '{"execute":"input-send-event","arguments":{"events":[{"type":"btn","data":{"down":false,"button":"left"}}]}}' >/dev/null
}

# A click that leaves the screen unchanged is a failed click, not a menu that is
# not wired: the two look identical in a photograph, and run 183 published the
# second as if it were the first. But "the frame changed" was still too weak:
# run 192's launcher click changed the frame by closing the control centre and
# focusing a window, and that was read as the application grid opening. A click
# is judged now by where the change is, in tools/frame-diff.py - the panel's own
# region for a menu, the desktop and not the dock's row for an overview.

# The variables here are local and named apart from the loop's, because `name`
# in the loop is the stage's name and this function was overwriting it: after
# the picture was taken, `name` held "stage-2-desktop.png.png", so every check
# that compared it against a stage - the copy under the plain name, the store's
# copy, and the control centre's click - quietly stopped matching. Three runs
# of "the step never ran" came from this one line.
firstrun_until_painted() {  # stage name - poll the wizard's rect, keep a frame with contents
    polled=$1
    attempt=0
    while [ "$attempt" -lt 15 ]; do
        attempt=$((attempt + 1))
        # A bare name: shot() prepends $OUT_DIR itself, and passing a path wrote
        # to screenshots/screenshots/... in run 356, where every attempt failed
        # and the fifteen wasted seconds cost the sequence its later frames.
        candidate=".firstrun-poll-$attempt.png"
        if ! shot "$candidate" 1 1; then
            say "the monitor wrote no login frame on attempt $attempt"
            continue
        fi
        if python3 "$HERE/frame-diff.py" --frame "$OUT_DIR/$candidate" \
                --contents-region 320,99,960,659 --edges-min 2 \
                --label "the login wizard's rect, attempt $attempt"; then
            cp "$OUT_DIR/$candidate" "$OUT_DIR/$polled"
            # The name the copy arm below reads, so the frame kept here is the
            # one that survives it rather than the bare stage frame.
            cp "$OUT_DIR/$candidate" "$OUT_DIR/stage-$polled.png"
            say "the login wizard is on screen at attempt $attempt; that frame is kept"
            rm -f "$OUT_DIR/.firstrun-poll-"*.png
            return 0
        fi
        sleep 1
    done
    say "the login wizard's rect never gained contents in fifteen seconds; the frame taken at the stage line stands"
    rm -f "$OUT_DIR/.firstrun-poll-"*.png
    return 1
}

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
# Retried like every other frame, and for the same reason: one attempt at the
# moment the monitor socket appears photographs whatever the guest happens to be
# drawing, and a frame that is still black is thrown away as "never drew". Two
# runs lost 0-boot.png that way (262 and 266, both "gave up after 1 attempts"),
# while every other frame in this script has retried for years.
shot 0-boot.png 8 2 || true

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

# Does the order file say this stage is meant to change what is on screen?
# Only the stages that say so are held to it: the boot, the store and the blur
# stages are legitimately the same picture twice, and a rule that failed every
# repeated frame would fail every run.
stage_changes() {  # <stage name>
    [ -s "$SHARE/stage-order.txt" ] || { echo no; return 0; }
    while IFS=$(printf '\t') read -r entry flags; do
        case "$entry" in ''|'#'*) continue ;; esac
        [ "$entry" = "$1" ] || continue
        case " ${flags:-} " in
            *" changes "*) echo yes ;;
            *) echo no ;;
        esac
        return 0
    done < "$SHARE/stage-order.txt"
    echo no
}

STAGE="$SHARE/stage.txt"
# The host follows the guest's markers, and gives up on a guest that stops
# publishing rather than on a guest that takes its time. A flat five minutes was
# enough until the wizard grew two more steps and the Appearance panel: run 387
# hit the deadline at 04:45:32 with the sequence still running, and the summary
# read "the stage sequence stopped after: MISSING 8-fullscreen.png" - the host's
# own cutoff written down as the guest's fault. The window is silence now, not
# total time: the longest gap between two stage lines in a normal run is 55s
# (run 386, between the store stages), so three quiet minutes means something is
# wrong. The total is capped so a guest that trickles can still not run forever.
deadline=$((SECONDS + 180))
give_up=$((SECONDS + 1500))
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
while [ "$SECONDS" -lt "$deadline" ] && [ "$SECONDS" -lt "$give_up" ]; do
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
                # The login window's activation test. The guest writes the
                # window's own centre, as its shell reported it, and announces
                # this stage; the click is the monitor's, because a Wayland
                # client cannot be given a pointer by a script. It is the
                # crudest real activation there is, and the one a person makes.
                case "$name" in
                    tab-region*)
                        say "sending one Tab: $(monitor_cmd 'sendkey tab' | tr '\n' ' ')"
                        ;;
                    click-region-arrow*|click-languages-arrow*|click-network-arrow*|click-hardware-arrow*)
                        case "$name" in
                            click-region-arrow*) arrow_file=region-arrow.txt ;;
                            click-languages-arrow*) arrow_file=languages-arrow.txt ;;
                            click-network-arrow*) arrow_file=network-arrow.txt ;;
                            click-hardware-arrow*) arrow_file=hardware-arrow.txt ;;
                        esac
                        centre=$(cat "$SHARE/$arrow_file" 2>/dev/null || true)
                        case "${centre:-}" in
                            [0-9]*" "[0-9]*)
                                # Step the pointer clear of the arrow first. On
                                # every click after the first it is still sitting
                                # where the last one left it, and a move to where
                                # the cursor already is changes no pixel - run 383
                                # refused its click for exactly that reason and
                                # failed the run.
                                arrow_x=${centre%% *}
                                arrow_y=${centre##* }
                                say "stepping the pointer clear of the arrow before this click"
                                pointer_move $(( arrow_x - 120 )) $(( arrow_y - 90 )) \
                                    "a point clear of the arrow" || true
                                say "advancing the wizard at $centre"
                                pointer_move $centre "the wizard's arrow" && { pointer_click >/dev/null; sleep 2; }
                                ;;
                            *) say "FAILED: no arrow position to click ($arrow_file holds '${centre:-nothing}')" ;;
                        esac
                        ;;
                    click-login*)
                        centre=$(cat "$SHARE/login-window-centre.txt" 2>/dev/null || true)
                        case "${centre:-}" in
                            [0-9]*" "[0-9]*)
                                say "clicking the login window at $centre, from the shell's own window line"
                                if pointer_move $centre "the login window's centre"; then
                                    pointer_click >/dev/null
                                    sleep 2
                                    say "the click on the login window has been sent"
                                else
                                    say "FAILED: the pointer never reached the login window, so it was never clicked"
                                fi
                                ;;
                            *)
                                say "FAILED: no login window centre to click (the guest wrote '${centre:-nothing}')"
                                ;;
                        esac
                        ;;
                esac
                say "stage: $name"
                shot "stage-$name.png" 1 1 || true
                # A stage whose frame is byte-identical to the frame before it is
                # not a picture of a new state. Run 383 published a
                # languages-step frame that was the country list: the click it
                # followed had been refused, nothing on screen had changed, and
                # the file sat there named for a step nobody had seen. The frame
                # before the click is checked too, because a cursor that moved
                # and a click that missed leave a frame that differs from the
                # one before it while showing exactly the same page.
                if [ -s "$OUT_DIR/stage-$name.png" ]; then
                    digest=$(sha256sum "$OUT_DIR/stage-$name.png" | cut -c1-16)
                    if [ "$(stage_changes "$name")" = yes ]; then
                        if [ -n "${last_digest:-}" ] && [ "$digest" = "$last_digest" ]; then
                            say "FAILED: $name is byte-identical to ${last_name:-the frame before it}, so the screen never changed"
                            printf '%s\n' "$name" > "$OUT_DIR/.frame-identical"
                        elif [ -n "${last2_digest:-}" ] && [ "$digest" = "$last2_digest" ]; then
                            say "FAILED: $name is byte-identical to ${last2_name:-the frame before the click}, so the click changed nothing on screen"
                            printf '%s\n' "$name" > "$OUT_DIR/.frame-identical"
                        fi
                    fi
                    # The Settings stages are judged on the window itself, not
                    # on the file's name. Run 396 photographed the Files window
                    # for all five of them and every stage passed: the frames
                    # were not byte-identical because the bar's clock ticks, so
                    # the check above stayed quiet. What is asked here is the
                    # thing the stage is named for - a change in the rect the
                    # Settings window occupies - so a stage that shows the frame
                    # before it is a failed stage rather than a picture of a
                    # pane nobody saw. The rect sits inside the window a real
                    # Settings frame draws: 240,70 to 1140,690 in run 394.
                    case "$name" in
                        settings-*)
                            if [ -n "${last_name:-}" ] && [ -s "$OUT_DIR/stage-$last_name.png" ]; then
                                if ! python3 "$HERE/frame-diff.py" \
                                        --before "$OUT_DIR/stage-$last_name.png" \
                                        --after "$OUT_DIR/stage-$name.png" \
                                        --region 300,110,1080,650 \
                                        --inside-min 8 \
                                        --label "the Settings window at $name"; then
                                    say "FAILED: $name shows no Settings window: the window's rect is the same as in $last_name, so nothing of Settings reached the screen"
                                    printf '%s\n' "$name" > "$OUT_DIR/.frame-identical"
                                fi
                            fi
                            ;;
                    esac
                    last2_digest=${last_digest:-}
                    last2_name=${last_name:-}
                    last_digest=$digest
                    last_name=$name
                fi
                # The login frame is not judged on one shot. The wizard's own
                # rect is watched for up to fifteen seconds and the frame kept
                # is the one that has contents in it: a slow paint recorded as a
                # failure is the same lie as a green run that proved nothing,
                # and six runs went on that. The rect is the window the shell
                # reports, 320,99 640x560; a painted wizard measures 3.8% edges
                # there and a bare wallpaper 0.0%.
                case "$name" in
                    1-firstrun*) firstrun_until_painted "$name" ;;
                esac
                # The handshake. A stage the guest wants photographed in a
                # particular state says so by waiting for this file, so the
                # picture is of the state that was asked for rather than of
                # whatever the screen showed when the host caught up. Runs 127
                # and 128 both photographed the store after the maximize that
                # came two stages later, and no delay is the right length for a
                # backlog that changes length.
                # The desktop stage's acknowledgement waits for the host's own
                # clicks further down: the guest opens the Files window as soon
                # as it sees this file, and run 195 is what that costs when the
                # window maps under a click that has not been sent yet. Every
                # other stage is acknowledged right here.
                case "$name" in
                    2-desktop*) ;;
                    *)
                        if [ -s "$OUT_DIR/stage-$name.png" ]; then
                            : > "$SHARE/shot-$name.done"
                        fi
                        ;;
                esac
                # One stage is the picture the design is judged on, and it
                # keeps the name people look for. The store waits for its own
                # ready marker before saying this, so the frame is of a drawn
                # window rather than of the second before one.
                if [ "$name" = "store-drawn" ] && [ -s "$OUT_DIR/stage-$name.png" ]; then
                    cp "$OUT_DIR/stage-$name.png" "$OUT_DIR/5-store.png"
                fi
                # The Apps view keeps the name people look for, for the same
                # reason the store does. It comes from a stage of its own rather
                # than from a click on our dock's launcher: the dock is Ubuntu's
                # Dash to Dock now, there is no launchpad coordinate to aim at,
                # and the guest starts the window itself.
                if [ "$name" = "apps-view-window" ] && [ -s "$OUT_DIR/stage-$name.png" ]; then
                    cp "$OUT_DIR/stage-$name.png" "$OUT_DIR/app-grid.png"
                    say "app-grid.png is the guest's own Apps view frame"
                    # ...and it is measured, because a name is not a check. Run 259
                    # published the bare desktop under this name: it differed from
                    # 3-files.png by the clock and one dock icon, so the duplicate
                    # check that caught run 258 said nothing about a frame with no
                    # Apps view in it. The two numbers are measured on the real
                    # frames: the drawn store window scores 5.8% edges in this
                    # region and the wallpaper 0.5%, so 2% separates them.
                    if python3 "$HERE/frame-diff.py" --frame "$OUT_DIR/app-grid.png" \
                            --contents-region 260,140,1020,660 --edges-min 2 \
                            --label "the Apps view frame"; then
                        say "the Apps view frame has contents of its own"
                    else
                        say "FAILED: app-grid.png is drawing no contents of its own, so the Apps view was not photographed"
                        : > "$OUT_DIR/.grid-empty"
                    fi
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
                    1-firstrun*|2-desktop*|8-blur-over-window*|3-files*|8-fullscreen*)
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
                            ack_name=$name
                            # There is nothing to wait for here yet: the guest
                            # writes stage-done for open-files-early and
                            # store-ready only, and has no line for the desktop
                            # stage. Run 197 waited sixty seconds for one that
                            # never came and then clicked anyway. The moment the
                            # guest announces the desktop stage and waits for
                            # shot-2-desktop.png.done before it opens the Files
                            # window, wait_stage_done "2-desktop.png" goes in
                            # here - the function is written and unused until then.
                            coords=$(cat "$SHARE/status-geometry.txt" 2>/dev/null || true)
                            click_label="the control centre"
                            click_extent=""
                            if [ -n "${coords:-}" ]; then
                                say "control centre at $coords, from the guest's own journal"
                                click_extent="the guest's own journal line"
                            else
                                # The guest reads the button's centre out of zient-menubar's
                                # journal line, and that extension is disabled now that the
                                # bar is Unite's: the file arrives empty, the host said
                                # "unknown" and no click happened, which is why
                                # status-menu.png is missing from every run. So the position
                                # comes off the frame instead - the bar's rightmost cluster
                                # of ink, which is where the status icons are drawn. The
                                # extent is printed with it: a cluster thirteen pixels wide
                                # is a single icon and a hundred and thirty is the group, so
                                # a wrong grouping is visible rather than silent, and the
                                # frame is named for the cluster it actually clicked.
                                cluster_frame="$OUT_DIR/.bar-cluster.ppm"
                                cluster=""
                                if grab_ppm "$cluster_frame"; then
                                    cluster=$(python3 "$HERE/bar-cluster.py" "$cluster_frame" 2>&1 || true)
                                fi
                                case "$cluster" in
                                    [0-9]*" "[0-9]*" "[0-9]*" "[0-9]*)
                                        coords=$(printf '%s\n' "$cluster" | awk '{print $3, $4}')
                                        click_label="the status cluster"
                                        click_extent=$(printf '%s\n' "$cluster" \
                                            | awk '{printf "the rightmost ink of the bar runs %s-%s", $1, $2}')
                                        say "control centre at $coords, from the bar's right cluster (left right x y = $cluster); the guest gave no position"
                                        ;;
                                    *)
                                        say "FAILED: no click position for the control centre: ${cluster:-the monitor wrote no frame}"
                                        ;;
                                esac
                            fi
                            say "pointing devices: $(monitor_cmd 'info mice' | tr '\n' ' ')"
                            if [ -n "${coords:-}" ]; then
                                if pointer_move $coords "$click_extent"; then
                                    # The click is judged against a still
                                    # screen. Run 195's guest opened the Files
                                    # window between the frame before the click
                                    # and the frame after it, and 43.6% of the
                                    # screen changing was read as the menu not
                                    # working.
                                    panel_before="$OUT_DIR/.panel-before.ppm"
                                    panel_after="$OUT_DIR/.panel-after.ppm"
                                    if ! settle_screen "$panel_before"; then
                                        say "FAILED: the screen never stopped moving, so the control centre click cannot be judged"
                                        : > "$OUT_DIR/.click-failed"
                                    else
                                        pointer_click >/dev/null
                                        sleep 1
                                        grab_ppm "$panel_after" || true
                                        shot "status-menu.png" 1 1 || true
                                        # The region is the panel's own box, not the
                                        # button's. It was 870,28,1272,208 and run
                                        # 285 measured the control centre at 837-1246
                                        # by 48-283: the two toggles at the bottom sat
                                        # outside the region, so a panel that opened
                                        # exactly where it should have read as 4.6% of
                                        # the screen moving. With the panel's own box
                                        # the same two frames read 74.3% inside and
                                        # 0.3% outside.
                                        if [ ! -s "$panel_after" ]; then
                                            say "FAILED: no frame after the control centre click, so the menu cannot be proved"
                                            : > "$OUT_DIR/.click-failed"
                                        elif python3 "$HERE/frame-diff.py" \
                                                --before "$panel_before" --after "$panel_after" \
                                                --region 820,26,1276,300 \
                                                --inside-min 4 --outside-max 2 \
                                                --label "$click_label"; then
                                            say "$click_label opened: its own panel changed and the rest of the screen did not"
                                        else
                                            # frame-diff says which fault it was: 3 is
                                            # the panel changed and the rest of the
                                            # screen moved, 1 is the panel did not
                                            # change. A menu that did not open and a
                                            # window that appeared under the click
                                            # must not share a verdict.
                                            verdict=$?
                                            if [ "$verdict" = 3 ]; then
                                                say "FAILED: the control centre's own panel changed, but the screen moved under the click, so the menu is not proved"
                                            else
                                                # "Not wired" is one cause and a
                                                # panel that opened elsewhere is
                                                # another: run 277's control centre
                                                # opened in the top-left corner, so
                                                # the line above this one says what
                                                # changed instead of this one guessing.
                                                say "FAILED: the control centre click did not change its own panel, so the menu is not proved where the button is"
                                            fi
                                            : > "$OUT_DIR/.click-failed"
                                        fi
                                        pointer_click >/dev/null
                                        sleep 1
                                    fi
                                fi
                            fi
                            # Our own dropdown, from the application menu's
                            # own click. The bar's rows could be measured off a
                            # frame and the menu's rows could not, because no
                            # frame we had showed the panel open. This is the
                            # frame that fills that column, and it is judged the
                            # same way the control centre's is: the panel's own
                            # region changes and the rest of the screen does not.
                            menu=$(cat "$SHARE/appmenu-geometry.txt" 2>/dev/null || true)
                            say "app menu at ${menu:-unknown}"
                            if [ -n "${menu:-}" ]; then
                                if pointer_move $menu; then
                                    menu_before="$OUT_DIR/.menu-before.ppm"
                                    menu_after="$OUT_DIR/.menu-after.ppm"
                                    if ! settle_screen "$menu_before"; then
                                        say "FAILED: the screen never stopped moving, so the app menu click cannot be judged"
                                        : > "$OUT_DIR/.click-failed"
                                    else
                                        pointer_click >/dev/null
                                        sleep 1
                                        grab_ppm "$menu_after" || true
                                        shot "app-menu.png" 1 1 || true
                                        # The hovered item, which is the only
                                        # way to photograph the highlight's
                                        # colour: the reference's is the system
                                        # accent at rgb(0,122,255), and ours had
                                        # never been seen. The point is the
                                        # button's centre, 40 across and 33 down,
                                        # which is inside the first item of a
                                        # menu that opens below it.
                                        set -- $menu
                                        pointer_move "$(( $1 + 40 ))" "$(( $2 + 33 ))" >/dev/null || true
                                        sleep 1
                                        shot "app-menu-hover.png" 1 1 || true
                                        if [ ! -s "$menu_after" ]; then
                                            say "FAILED: no frame after the app menu click, so the menu cannot be proved"
                                            : > "$OUT_DIR/.click-failed"
                                        elif python3 "$HERE/frame-diff.py" \
                                                --before "$menu_before" --after "$menu_after" \
                                                --region 20,26,520,440 \
                                                --inside-min 4 --outside-max 2 \
                                                --label "the application menu"; then
                                            say "the application menu opened: its own panel changed and the rest of the screen did not"
                                        else
                                            verdict=$?
                                            if [ "$verdict" = 3 ]; then
                                                say "FAILED: the application menu's panel changed, but the screen moved under the click, so the menu is not proved"
                                            else
                                                say "FAILED: the app menu click did not change the panel, so the menu is not wired"
                                            fi
                                            : > "$OUT_DIR/.click-failed"
                                        fi
                                        pointer_click >/dev/null
                                        sleep 1
                                    fi
                                fi
                            fi
                            # The dock under the pointer, so the magnification
                            # the extension has had since run 101 is finally in
                            # a picture instead of in a claim.
                            say "dock magnification: $(pointer_move 640 745 | tr '\n' ' ')"
                            sleep 1
                            shot "dock-magnified.png" 1 1 || true
                            # The overview has to be closed before any later
                            # stage photographs a window. Run 233's 3-files.png
                            # was a picture of the overview with a window's
                            # thumbnail in it, and run 237's was the bare
                            # desktop: no frame this pipeline has ever taken
                            # shows an application window's titlebar, which is
                            # the thing the whole look is judged on. A click on
                            # empty desktop closes the overview, and the frame
                            # after it is kept so the next run can see whether
                            # the desktop really came back.
                            pointer_move 640 420 >/dev/null || true
                            pointer_click >/dev/null
                            sleep 1
                            shot "desktop-cleared.png" 1 1 || true
                            pointer_move 200 400 >/dev/null
                            sleep 1
                            : > "$SHARE/desktop-extra.done"
                            # Only now does the guest get its acknowledgement, so
                            # the window it opens next cannot map under a click
                            # that has not been sent yet.
                            if [ -n "${ack_name:-}" ]; then
                                : > "$SHARE/shot-$ack_name.done"
                            fi
                            # The same window from the keyboard, which is the
                            # question the click used to answer: Super opens the
                            # shell's overview, and the reference has no overview
                            # at all - so this frame now says whether pressing
                            # Super lands somewhere Mac-like or lands on GNOME.
                            key_before="$OUT_DIR/.key-before.ppm"
                            key_after="$OUT_DIR/.key-after.ppm"
                            say "the Apps view from the keyboard: Super"
                            if ! settle_screen "$key_before"; then
                                say "WARNING: the screen never stopped moving, so the Super press could not be judged"
                            else
                                monitor_cmd 'sendkey meta_l' >/dev/null
                                sleep 3
                                grab_ppm "$key_after" || true
                                shot "app-grid-key.png" 1 1 || true
                                if [ -s "$key_after" ] && python3 "$HERE/frame-diff.py" \
                                        --before "$key_before" --after "$key_after" \
                                        --region 379,718,901,784 \
                                        --contents-region 260,140,1020,660 \
                                        --outside-min 20 --inside-min 8 --min-colours 1200 --edges-min 2 \
                                        --label "the overview from Super"; then
                                    say "Super drew the shell's overview"
                                else
                                    say "Super drew nothing"
                                fi
                            fi
                            monitor_cmd 'sendkey esc' >/dev/null
                            sleep 2
                            ;;
                        esac
                        ;;
                esac
            done
            seen=$total
            # The guest said something, so it is alive: wait another three
            # minutes for the next line rather than against a fixed clock.
            deadline=$((SECONDS + 180))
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
if [ -f "$OUT_DIR/.pointer-failed" ]; then
    incomplete="$incomplete pointer(never-reached-its-target)"
fi
if [ -f "$OUT_DIR/.frame-identical" ]; then
    incomplete="$incomplete frame(identical:$(head -1 "$OUT_DIR/.frame-identical"))"
fi
# A step is named for the page it must show. The wizard says which page it
# switched to and the guest writes that answer next to the frame, so a frame
# that is a different page is named here rather than published under a name it
# does not deserve: run 384's languages-step frame was the network page.
for page_file in "$OUT_DIR"/*-step-page.txt; do
    [ -f "$page_file" ] || continue
    want=$(basename "$page_file" -page.txt)
    want=${want%-step}
    got=$(head -1 "$page_file")
    if [ "${got:-unknown}" = "$want" ]; then
        say "  $want-step: on the $want page, as its name says"
    else
        say "FAILED: $want-step was photographed on the ${got:-unknown} page, not the $want page"
        incomplete="$incomplete page($want-step:${got:-unknown})"
    fi
done
for expected in 0-boot.png 1-firstrun.png 2-desktop.png 3-files.png 5-store.png \
                8-blur-over-window.png status-menu.png app-grid.png dock-magnified.png \
                9-final-frame.png; do
    if [ ! -s "$OUT_DIR/$expected" ]; then
        say "  $expected: MISSING"
        incomplete="$incomplete $expected"
        continue
    fi
    if [ "$expected" = "status-menu.png" ] && [ -f "$OUT_DIR/.click-failed" ]; then
        say "  status-menu.png: present, but the check on the click before it failed"
        incomplete="$incomplete status-menu.png(click-changed-nothing)"
        continue
    fi
    if [ "$expected" = "app-grid.png" ] && [ -f "$OUT_DIR/.grid-empty" ]; then
        say "  app-grid.png: present, but the frame has no contents of its own"
        incomplete="$incomplete app-grid.png(empty)"
        continue
    fi
    if [ "$expected" = "app-grid.png" ] && [ -f "$OUT_DIR/.grid-failed" ]; then
        say "  app-grid.png: present, but the check on the click before it failed"
        incomplete="$incomplete app-grid.png(click-changed-nothing)"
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
# The first-run window is a surface this system promises, so its frame has to
# show it. 1-firstrun.png and 2-desktop.png have been byte-identical in every
# run so far, which is the capture saying no first-run window appeared in
# either frame - and it said it as a DUPLICATE line that reads like a
# bookkeeping quirk. A duplicate here is the finding, so it is named as one and
# the capture is incomplete because of it.
# Byte identity is too weak a test: the clock in the bar moves between the two
# frames, so they always differ by some bytes and run 321 passed with a bare
# desktop in both. The window is 640x560 in the middle of a 1280x800 frame, so a
# frame that really holds it differs by far more than a clock does. The count is
# printed, so the threshold is a number in the log rather than a belief.
# The wizard's own rect, from the compositor's actor line: 320,107 640x560 at
# this resolution. At the moment 2-desktop.png is taken the wizard has quit and
# nothing else has opened - Nautilus comes in 3-files and the Store after it - so
# that region is the same background in both frames unless the wizard was
# painted. Comparing whole frames does not test that: run 326 passed with
# 913142 bytes of difference and a bare desktop in 1-firstrun.png.
# The comparison is tools/frame-diff.py, not ImageMagick. magick and convert are
# not installed by build-image.yml and the harness never leans on them anywhere
# else - vm-screenshot.sh writes its PNGs in Python for the same reason - so a
# check behind "command -v magick" is a check that silently does not run, and the
# fallback underneath it was the whole-frame cmp that passed run 326 with a bare
# desktop. frame-diff.py is stdlib python3 and reads PNG, so it runs wherever the
# rest of this script runs.
#
# Its exit code is the verdict: 0 the rect changed as asked, 1 it did not, 3 it
# did and the rest of the screen moved too, 2 the frames could not be read. Only
# 1 and 2 fail this capture. 3 is not a fault here: the clock in the bar moves
# between the two frames and the dock repaints, so the rest of the screen moving
# is expected and is not what this check is about.
if [ -s "$OUT_DIR/1-firstrun.png" ] && [ -s "$OUT_DIR/2-desktop.png" ]; then
    # The status has to be caught with || , not read from $? afterwards: this
    # script runs under set -e, and frame-diff exits 1 when the rect did not
    # change - which is the answer this check exists to report. Run 336 is what
    # that costs: the assignment failed, set -e ended the capture on the spot,
    # and the gate printed no line at all while the run died with "failed at:
    # start: boot and capture".
    region_status=0
    region_line=$(python3 "$HERE/frame-diff.py" \
        --before "$OUT_DIR/1-firstrun.png" \
        --after "$OUT_DIR/2-desktop.png" \
        --region 320,107,960,667 \
        --label "the wizard's rect" \
        --inside-min 5 2>&1) || region_status=$?
    printf '%s\n' "$region_line" | while IFS= read -r line; do say "  firstrun: $line"; done
    case "$region_status" in
        0|3) ;;
        *)
            say "  firstrun: the wizard's rect is the same background in both frames (frame-diff exit $region_status), so the first-run window was not painted"
            incomplete="$incomplete firstrun(no-window)"
            ;;
    esac
fi
sort "$pairs" | awk 'NF == 2 { if ($1 == last) printf "  DUPLICATE: %s is the same picture as %s\n", $2, prev; last = $1; prev = $2 }' \
    | while IFS= read -r line; do say "$line"; done
rm -f "$pairs"

# The guest's stage sequence has to have reached its end. A run that stops early
# leaves frames and a truncated log, and for several runs that read as a green
# capture.
#
# Which stages are required is not written here. The guest ships its own
# stage-order.txt into the share at the start of every run, and that is the list
# this check enforces: the one the image was built with, not a second copy in
# this file that can drift from it the way the journal stage did.
#
# The end of the sequence is sequence-complete, which the guest writes after the
# host has saved the last frame and before the smoke test locks the session.
# Three outcomes, and each is named:
#   marker and blur-smoke   complete
#   no marker               red, naming the stage the log stopped at
#   marker but no blur-smoke red: the run died between the last frame and the lock
ORDER="$SHARE/stage-order.txt"
if [ ! -s "$ORDER" ]; then
    # No list, no check: a run that cannot say what its sequence was is not a
    # complete capture, and guessing the list here is how the two copies parted
    # company in the first place.
    incomplete="$incomplete stage-order(absent)"
    say "  the guest shipped no stage-order.txt, so the sequence cannot be checked"
elif [ -s "$SHARE/stage.txt" ]; then
    last_stage=$(tail -1 "$SHARE/stage.txt" | sed 's/^[0-9:]* //')
    while IFS='	' read -r name flags; do
        case "$name" in ''|'#'*) continue ;; esac
        case " ${flags:-} " in
            *" required "*) ;;
            *) continue ;;
        esac
        case " ${flags:-} " in
            *" marker "*)
                # A file, not a stage line: the host photographs every stage
                # line, and a marker that became a frame would be a picture of
                # nothing.
                if [ ! -f "$SHARE/$name" ]; then
                    incomplete="$incomplete marker:$name"
                    say "  the sequence never wrote its completion marker: $name"
                fi
                continue
                ;;
        esac
        if ! grep -qF -- " $name" "$SHARE/stage.txt"; then
            incomplete="$incomplete stage:$name"
            say "  the stage sequence is missing: $name"
        fi
    done < "$ORDER"
    # The marker and the smoke test come as a pair. One without the other is a
    # run that stopped in the gap between them, which is the gap this exists to
    # name rather than to round up.
    if [ -f "$SHARE/sequence-complete" ] && ! grep -q " blur-smoke" "$SHARE/stage.txt"; then
        incomplete="$incomplete stage:blur-smoke"
        say "  the completion marker is there and blur-smoke is not: the run died between the last frame and the lock"
    fi
    if [ ! -f "$SHARE/sequence-complete" ] && grep -q " blur-smoke" "$SHARE/stage.txt"; then
        incomplete="$incomplete marker:sequence-complete"
        say "  the session was locked without a completion marker: a frame is unaccounted for"
    fi
    if [ ! -f "$SHARE/sequence-complete" ]; then
        say "  the stage sequence stopped after: $last_stage"
    fi
    # The image's list and this checkout's list are the same file, so a
    # difference means the run built from a different commit than the one
    # judging it - worth a line, and worth knowing before reading the frames.
    if [ -f "$ROOT/mkosi.extra/usr/lib/zient/capture/stage-order.txt" ] \
       && ! cmp -s "$ROOT/mkosi.extra/usr/lib/zient/capture/stage-order.txt" "$ORDER"; then
        say "  the stage order in the image differs from the one in this checkout"
    fi
else
    incomplete="$incomplete stage-log(absent)"
fi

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
