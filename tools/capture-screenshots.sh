#!/bin/sh
# Boot the built image headless and take the four screenshots.
#
# The guest is driven through the monitor socket only: Super for the overview,
# then Super and a typed app name for a window and the store. Every shot is
# retried until it is not a blank frame, and a shot that never draws does not
# stop the ones after it: the point of the run is to learn what the guest is
# doing, and a picture of a blank frame with the console log beside it says
# more than a job that exits on the first miss.
set -eu

OUT_DIR=${1:-screenshots}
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
rm -f "$MON"

say "booting $image"
"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" --console "$CONSOLE" \
    --memory "$MEMORY" --cpus "$CPUS" --allow-tcg >"$OUT_DIR/vm.log" 2>&1 &
VM_PID=$!

cleanup() {
    kill "$VM_PID" 2>/dev/null || true
    wait "$VM_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Ask the monitor something and print what it says. Used for the guest's run
# state, which tells a guest that is not booting apart from one that is booting
# and simply has not drawn yet.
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

tries=0
while [ ! -S "$MON" ]; do
    tries=$((tries + 1))
    [ "$tries" -gt 60 ] && die "the guest never opened its monitor socket; see $OUT_DIR/vm.log"
    sleep 2
done

say "monitor socket is up after ${tries} waits"
say "guest run state: $(monitor_cmd 'info status' | tr '\n' ' ')"
if [ -f "$CONSOLE" ]; then
    say "console log so far, last 20 lines:"
    tail -20 "$CONSOLE" | sed 's/^/    /'
fi

# The first boot runs setup and then the desktop, so it gets the longest leash.
shot() {
    name=$1
    retry=${2:-15}
    wait=${3:-20}
    "$HERE/vm-screenshot.sh" --wait "$wait" --retry "$retry" "$MON" "$OUT_DIR/$name" || {
        say "WARNING: $name never drew; keeping the last frame and moving on"
        return 1
    }
}

say "waiting for the desktop"
shot 1-desktop.png 40 15 || true
say "guest run state: $(monitor_cmd 'info status' | tr '\n' ' ')"
if [ -f "$CONSOLE" ]; then
    say "console log, last 30 lines:"
    tail -30 "$CONSOLE" | sed 's/^/    /'
fi

say "opening the overview for the blur"
"$HERE/vm-keys.sh" "$MON" super || true
shot 2-blur.png 6 10 || true

say "opening Files"
"$HERE/vm-keys.sh" "$MON" super || true
"$HERE/vm-keys.sh" "$MON" type files || true
"$HERE/vm-keys.sh" "$MON" key ret || true
shot 3-window.png 6 10 || true

say "opening the store"
"$HERE/vm-keys.sh" "$MON" super || true
"$HERE/vm-keys.sh" "$MON" type store || true
"$HERE/vm-keys.sh" "$MON" key ret || true
shot 4-store.png 6 10 || true

say "screenshots in $OUT_DIR"
ls -1 "$OUT_DIR"/*.png 2>/dev/null || say "WARNING: no screenshots were produced"
