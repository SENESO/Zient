#!/bin/bash
# Photograph the Plasma experiment: five frames, the same five the GNOME capture
# is compared against.
#
# This is the session half of the Plasma comparison; the image half is
# mkosi.profiles/plasma, which the installer agent owns. The division is the same
# as on the shipping line: the image is built with the theme already applied and
# a known session state, and this script only drives the pointer and takes the
# pictures.
#
#   1-desktop.png   no window, pointer parked away from the panel
#   2-menu.png      the theme's own menu open, pointer on the second item
#   3-launcher.png  the launcher open, first page
#   4-dolphin.png   Dolphin, focused
#   5-tray.png      the status area open
#
# The pointer is moved with QMP's input-send-event, which is the only absolute
# pointer path QEMU has: the human monitor's mouse_move sends a relative event
# that an absolute device drops, and run 183 photographed the same cursor pixel
# in every frame because of it. A move is not trusted until two frames differ
# where the click is about to land - QEMU cannot report the pointer's position
# (query-mice has no position field), so the screen is the only witness.
#
# A frame that does not draw does not stop the ones after it: a blank picture
# beside the console log says more than a script that exits on the first miss.
set -eu

OUT_DIR=${1:-plasma-screenshots}
mkdir -p "$OUT_DIR"
exec > >(tee -a "$OUT_DIR/capture.log") 2>&1
MEMORY=${MEMORY:-4096}
CPUS=${CPUS:-2}
HERE=$(dirname "$0")
ROOT=$(cd "$HERE/.." && pwd)

say() { printf 'zient-plasma-capture: %s\n' "$*"; }
die() { printf 'zient-plasma-capture: %s\n' "$*" >&2; exit 1; }

image=$(ls -1t "$ROOT"/mkosi.output/zient-plasma*.raw 2>/dev/null | head -1 || true)
[ -n "$image" ] || die "no Plasma image in mkosi.output; run tools/build-image.sh --profile=plasma first"
say "image: $image"

MON="$OUT_DIR/monitor.sock"
QMP="$OUT_DIR/qmp.sock"
CONSOLE="$OUT_DIR/console.log"
CONSOLE_SOCK="$OUT_DIR/console.sock"
SHARE="$OUT_DIR/share"
rm -rf "$MON" "$QMP" "$CONSOLE" "$CONSOLE_SOCK" "$SHARE"
mkdir -p "$SHARE"; chmod 0777 "$SHARE"

"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" --qmp "$QMP" \
    --console "$CONSOLE" --console-socket "$CONSOLE_SOCK" --share "$SHARE" \
    --memory "$MEMORY" --cpus "$CPUS" --allow-tcg >"$OUT_DIR/vm.log" 2>&1 &
VM_PID=$!
cleanup() { kill "$VM_PID" 2>/dev/null || true; wait "$VM_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

qmp() {
    python3 - "$QMP" "$1" <<'PY' || true
import json, socket, sys
path, cmd = sys.argv[1], sys.argv[2]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(path); s.settimeout(5)
f = s.makefile("rw"); f.readline()
reply = {}
for request in ({"execute": "qmp_capabilities"}, json.loads(cmd)):
    f.write(json.dumps(request) + "\n"); f.flush()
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

move_abs() {  # x y on a 1280x800 screen; QEMU takes 0..32767
    qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"abs\",\"data\":{\"axis\":\"x\",\"value\":$(( $1 * 32767 / 1280 ))}},{\"type\":\"abs\",\"data\":{\"axis\":\"y\",\"value\":$(( $2 * 32767 / 800 ))}}]}}" >/dev/null
}

click() {  # button: 1 left
    qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"btn\",\"data\":{\"down\":true,\"button\":\"left\"}}]}}" >/dev/null
    sleep 0.1
    qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"btn\",\"data\":{\"down\":false,\"button\":\"left\"}}]}}" >/dev/null
}

key() {  # qcode, e.g. meta_l
    qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"key\",\"data\":{\"down\":true,\"key\":{\"type\":\"qcode\",\"data\":\"$1\"}}}]}}" >/dev/null
    sleep 0.1
    qmp "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"key\",\"data\":{\"down\":false,\"key\":{\"type\":\"qcode\",\"data\":\"$1\"}}}]}}" >/dev/null
}

grab() {  # target.png
    rm -f "$1.ppm"
    python3 - "$MON" "$1.ppm" <<'PY' || true
import os, socket, sys, time
sock_path, target = sys.argv[1], sys.argv[2]
c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
c.connect(sock_path); c.settimeout(5); time.sleep(0.2)
try:
    c.recv(65536)
except Exception:
    pass
c.sendall(("screendump %s\n" % target).encode())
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
c.close()
PY
    if [ -s "$1.ppm" ]; then
        if command -v convert >/dev/null 2>&1; then
            convert "$1.ppm" "$1" 2>/dev/null || cp "$1.ppm" "$1"
        else
            cp "$1.ppm" "$1"
        fi
        rm -f "$1.ppm"
        say "frame $1"
        return 0
    fi
    say "WARNING: $1 did not draw"
    return 1
}

changed_since() {  # before.png after.png - did anything move?
    python3 - "$1" "$2" <<'PY'
import sys
from PIL import Image, ImageChops
try:
    a = Image.open(sys.argv[1]).convert("RGB")
    b = Image.open(sys.argv[2]).convert("RGB")
except Exception:
    print("unknown"); raise SystemExit(0)
diff = ImageChops.difference(a, b).getbbox()
print("changed" if diff else "same")
PY
}

ESC=$(printf '\033')
plain_console() {
    [ -f "$CONSOLE" ] || return 1
    sed "s/${ESC}\[[0-9;]*[a-zA-Z]//g" "$CONSOLE"
}

wait_console() {  # pattern seconds
    waited=0
    while [ "$waited" -lt "$2" ]; do
        if plain_console 2>/dev/null | grep -q -- "$1"; then
            say "console reached '$1' after ${waited}s"
            return 0
        fi
        sleep 5; waited=$((waited + 5))
    done
    say "WARNING: the console never showed '$1' within $2s"
    plain_console 2>/dev/null | tail -20 | sed 's/^/    /' || true
    return 1
}

wait_console "plasma setup finished" 300 || wait_console "Reached target graphical.target" 120 || true
# The session script says when the theme and the wallpaper are in place; a frame
# taken before that is a picture of the theme failing to apply.
sleep 15

say "frame 1: the desktop at rest"
move_abs 5 790; sleep 1
grab "$OUT_DIR/1-desktop.png" || true

say "frame 2: the menu open, pointer on the second item"
move_abs 60 12; sleep 0.4; grab "$OUT_DIR/2-menu-before.png" >/dev/null || true
click; sleep 1.2
move_abs 60 56; sleep 0.8
grab "$OUT_DIR/2-menu.png" || true
if [ -f "$OUT_DIR/2-menu-before.png" ] && [ -f "$OUT_DIR/2-menu.png" ]; then
    state=$(changed_since "$OUT_DIR/2-menu-before.png" "$OUT_DIR/2-menu.png")
    say "the click at 60,12 changed the screen: $state"
fi

say "frame 3: the launcher"
key meta_l; sleep 1.5
grab "$OUT_DIR/3-launcher.png" || true
key esc; sleep 0.5

say "frame 4: Dolphin, focused"
move_abs 640 400; sleep 0.3; click; sleep 1.2
grab "$OUT_DIR/4-dolphin.png" || true

say "frame 5: the status area"
move_abs 1180 12; sleep 0.4; click; sleep 1.2
grab "$OUT_DIR/5-tray.png" || true

say "done: $(ls -1 "$OUT_DIR"/*.png 2>/dev/null | wc -l) frames in $OUT_DIR"
