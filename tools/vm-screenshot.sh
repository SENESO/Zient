#!/bin/sh
# Take a picture of a running guest, through its monitor socket.
#
#   tools/vm-screenshot.sh /tmp/zient-monitor.xxxx.sock 1-desktop.png
#   tools/vm-screenshot.sh --wait 20 --retry 12 SOCKET OUT.png
#
# A blank or missing frame is retried: a desktop takes a while to draw, and a
# black PNG in the artifacts looks like a broken system when it is only an
# early frame. Every attempt reports the number of distinct colours in the
# frame it got, and keeps the last frame it saw next to the output, so a run
# that never draws still shows what the guest was displaying.
set -eu

WAIT=10
RETRY=1

while [ $# -gt 0 ]; do
    case $1 in
        --wait) WAIT=$2; shift 2 ;;
        --retry) RETRY=$2; shift 2 ;;
        -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) break ;;
    esac
done

SOCKET=${1:?pass the monitor socket printed by run-vm.sh}
OUT=${2:?pass the png to write}

[ -S "$SOCKET" ] || { printf 'zient: %s is not a socket; is the guest running?\n' "$SOCKET" >&2; exit 1; }

PPM=${OUT%.png}.ppm
LAST=${OUT%.png}-last.ppm

# The picture is written by hand rather than by ffmpeg: the runner does not
# always have it, and a run whose screenshots are PPM files named .png is a run
# whose screenshots nobody can look at.
ppm_to_png() {
    python3 - "$1" "$2" <<'PY'
import struct, sys, zlib


def read_ppm(path):
    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"P6"):
        raise SystemExit("not a binary PPM")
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


def chunk(kind, body):
    return (struct.pack(">I", len(body)) + kind + body
            + struct.pack(">I", zlib.crc32(kind + body) & 0xffffffff))


width, height, pixels = read_ppm(sys.argv[1])
stride = width * 3
raw = b"".join(b"\x00" + pixels[row * stride:(row + 1) * stride] for row in range(height))
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(raw, 6))
       + chunk(b"IEND", b""))
with open(sys.argv[2], "wb") as handle:
    handle.write(png)
PY
}

# Ask the monitor for one frame, then count the distinct colours in it.
# Exits non-zero when the frame is missing or is a flat colour.
grab() {
    rm -f "$PPM"
    python3 - "$SOCKET" "$PPM" <<'PY'
import socket, sys, time
sock_path, target = sys.argv[1], sys.argv[2]
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sock_path)
client.settimeout(5)
time.sleep(0.3)
try:
    client.recv(65536)
except Exception:
    pass
client.sendall(("screendump %s\n" % target).encode())
time.sleep(2.0)
try:
    reply = client.recv(65536).decode(errors="replace").strip()
except Exception as error:
    reply = "no reply (%s)" % error
client.close()
if reply:
    print("zient: monitor said: %s" % reply.replace("\r", " ").replace("\n", " ")[:300],
          file=sys.stderr)
PY
    [ -s "$PPM" ] || { printf 'zient: the monitor wrote no frame\n' >&2; return 1; }
    colors=$(python3 - "$PPM" <<'PY'
import sys

with open(sys.argv[1], "rb") as handle:
    data = handle.read()
if not data.startswith(b"P6"):
    print(0)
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
pixels = data[index:]
step = max(1, (width * height) // 4000)
seen = set()
for i in range(0, width * height, step):
    offset = i * 3
    if offset + 2 < len(pixels):
        seen.add(pixels[offset:offset + 3])
print(len(seen))
PY
)
    printf 'zient: frame is %s, %s distinct colours\n' \
        "$(head -c 20 "$PPM" | tr -d '\0' | tr '\n' ' ' | cut -c1-20)" "${colors:-0}"
    cp "$PPM" "$LAST" 2>/dev/null || true
    [ "${colors:-0}" -gt 24 ]
}

attempt=1
while [ "$attempt" -le "$RETRY" ]; do
    [ "$attempt" -gt 1 ] && sleep "$WAIT"
    if grab; then
        ppm_to_png "$PPM" "$OUT"
        rm -f "$PPM"
        printf 'zient: %s (attempt %d)\n' "$OUT" "$attempt"
        exit 0
    fi
    printf 'zient: attempt %d of %d drew a blank or missing frame, waiting %ss\n' \
        "$attempt" "$RETRY" "$WAIT" >&2
    attempt=$((attempt + 1))
done

printf 'zient: gave up on %s after %d attempts; the last frame is %s\n' \
    "$OUT" "$RETRY" "$LAST" >&2
exit 1
