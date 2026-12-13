#!/bin/sh
# Boot the built image headless and take the four screenshots.
#
# UNTESTED: no guest has run on the machine this was written on. This is the
# sequence the GitHub Actions workflow runs, kept here rather than in YAML so it
# can be run by hand on any host with KVM.
#
# The guest is driven through the monitor socket only: Super for the overview,
# then Super and a typed app name for a window and the store. Every shot is
# retried until it is not a blank frame.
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
rm -f "$MON"

say "booting $image"
"$HERE/run-vm.sh" --image "$image" --headless --monitor "$MON" \
    --memory "$MEMORY" --cpus "$CPUS" --allow-tcg >"$OUT_DIR/vm.log" 2>&1 &
VM_PID=$!

cleanup() {
    kill "$VM_PID" 2>/dev/null || true
    wait "$VM_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

tries=0
while [ ! -S "$MON" ]; do
    tries=$((tries + 1))
    [ "$tries" -gt 60 ] && die "the guest never opened its monitor socket; see $OUT_DIR/vm.log"
    sleep 2
done

say "waiting for the desktop"
shot() {
    name=$1
    "$HERE/vm-screenshot.sh" --wait 20 --retry 15 "$MON" "$OUT_DIR/$name" || {
        say "WARNING: $name never drew; keeping the log and moving on"
        return 1
    }
}

# The first boot runs setup and then the desktop; give it a long leash.
shot 1-desktop.png

say "opening the overview for the blur"
"$HERE/vm-keys.sh" "$MON" super
shot 2-blur.png

say "opening Files"
"$HERE/vm-keys.sh" "$MON" super
"$HERE/vm-keys.sh" "$MON" type files
"$HERE/vm-keys.sh" "$MON" key ret
shot 3-window.png

say "opening the store"
"$HERE/vm-keys.sh" "$MON" super
"$HERE/vm-keys.sh" "$MON" type store
"$HERE/vm-keys.sh" "$MON" key ret
shot 4-store.png

say "screenshots in $OUT_DIR"
ls -1 "$OUT_DIR"/*.png 2>/dev/null || say "WARNING: no screenshots were produced"
