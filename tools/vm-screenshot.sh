#!/bin/sh
# Take one picture of a running guest, through its monitor socket.
#
# UNTESTED, like the two scripts around it: no guest has ever run here. It sends
# the monitor's screendump command and converts the result to PNG when ffmpeg is
# available, so the four screenshots in the brief come from the real system
# rather than from a rig.
#
#   tools/vm-screenshot.sh /tmp/zient-monitor.xxxx.sock 1-desktop.png
set -eu

SOCKET=${1:?pass the monitor socket printed by run-vm.sh}
OUT=${2:?pass the png to write}

[ -S "$SOCKET" ] || { printf 'zient: %s is not a socket; is the guest running?\n' "$SOCKET" >&2; exit 1; }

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
print(client.recv(65536).decode(errors="replace").strip())
client.close()
PY

[ -s "$PPM" ] || { printf 'zient: the guest wrote no %s\n' "$PPM" >&2; exit 1; }

if command -v ffmpeg >/dev/null 2>&1; then
    ffmpeg -loglevel error -y -i "$PPM" "$OUT"
    rm -f "$PPM"
    printf 'zient: %s\n' "$OUT"
else
    printf 'zient: ffmpeg is missing, left the raw picture at %s\n' "$PPM"
fi
