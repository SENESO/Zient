#!/bin/sh
# Take a picture of a running guest, through its monitor socket.
#
# UNTESTED: no guest has ever run on the machine this was written on. It sends
# the monitor's screendump command, checks the picture is not a blank frame, and
# retries, because a desktop takes a while to draw and a black PNG in the
# artifacts looks like a broken system when it is only an early one.
#
#   tools/vm-screenshot.sh /tmp/zient-monitor.xxxx.sock 1-desktop.png
#   tools/vm-screenshot.sh --wait 20 --retry 12 SOCKET OUT.png
set -eu

WAIT=10
RETRY=1

while [ $# -gt 0 ]; do
    case $1 in
        --wait) WAIT=$2; shift 2 ;;
        --retry) RETRY=$2; shift 2 ;;
        -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) break ;;
    esac
done

SOCKET=${1:?pass the monitor socket printed by run-vm.sh}
OUT=${2:?pass the png to write}

[ -S "$SOCKET" ] || { printf 'zient: %s is not a socket; is the guest running?\n' "$SOCKET" >&2; exit 1; }

grab() {
    PPM=${OUT%.png}.ppm
    python3 - "$SOCKET" "$PPM" <<'PY'
import socket, sys, time
sock_path, target = sys.argv[1], sys.argv[2]
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sock_path)
client.settimeout(5)
time.sleep(0.3)
client.recv(65536)
client.sendall(("screendump %s\n" % target).encode())
time.sleep(1.5)
client.recv(65536)
client.close()
PY
    [ -s "$PPM" ] || return 1
    # A frame that is one flat colour is a desktop that has not drawn yet.
    python3 - "$PPM" <<'PY'
import sys
path = sys.argv[1]
with open(path, "rb") as handle:
    data = handle.read()
if not data.startswith(b"P6"):
    sys.exit(1)
# P6 header: magic, width height, maxval, then binary. Tolerate comments.
parts, index = [], 2
while len(parts) < 3:
    while index < len(data) and data[index:index + 1].isspace():
        index += 1
    if data[index:index + 1] == b"#":
        while data[index:index + 1] != b"\n":
            index += 1
        continue
    start = index
    while index < len(data) and not data[index:index + 1].isspace():
        index += 1
    parts.append(int(data[start:index]))
width, height, maxval = parts
index += 1
pixels = data[index:]
step = max(1, (width * height) // 4000)
seen = set()
for i in range(0, width * height, step):
    offset = i * 3
    if offset + 2 < len(pixels):
        seen.add(pixels[offset:offset + 3])
sys.exit(0 if len(seen) > 24 else 1)
PY
}

attempt=1
while [ "$attempt" -le "$RETRY" ]; do
    [ "$attempt" -gt 1 ] && sleep "$WAIT"
    if grab; then
        if command -v ffmpeg >/dev/null 2>&1; then
            ffmpeg -loglevel error -y -i "${OUT%.png}.ppm" "$OUT"
            rm -f "${OUT%.png}.ppm"
            printf 'zient: %s (attempt %d)\n' "$OUT" "$attempt"
        else
            printf 'zient: ffmpeg is missing, left the raw picture at %s\n' "${OUT%.png}.ppm"
        fi
        exit 0
    fi
    printf 'zient: attempt %d drew a blank or missing frame, waiting %ss\n' "$attempt" "$WAIT" >&2
    attempt=$((attempt + 1))
done

printf 'zient: gave up on %s after %d attempts; the guest never drew a desktop\n' "$OUT" "$RETRY" >&2
exit 1
