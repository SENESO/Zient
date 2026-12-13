#!/bin/sh
# Press keys in a running guest, through its monitor socket.
#
# It drives the guest in CI (see capture-screenshots.sh). The monitor's sendkey
# command takes Linux key names; this maps the few a desktop needs and types a
# string one key at a time, which is enough to open the overview, launch an app
# by name, close a window, or press Enter.
#
#   tools/vm-keys.sh SOCKET super
#   tools/vm-keys.sh SOCKET type files
#   tools/vm-keys.sh SOCKET key ret
set -eu

SOCKET=${1:?pass the monitor socket}
shift

send() {
    python3 - "$SOCKET" "$1" <<'PY'
import socket, sys, time
sock_path, keys = sys.argv[1], sys.argv[2]
client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.connect(sock_path)
client.settimeout(5)
time.sleep(0.2)
client.recv(65536)
client.sendall(("sendkey %s\n" % keys).encode())
time.sleep(0.4)
client.recv(65536)
client.close()
PY
}

keyname() {
    case $1 in
        " ") echo spc ;;
        .) echo dot ;;
        -) echo minus ;;
        /) echo slash ;;
        *) echo "$1" ;;
    esac
}

case ${1:?usage: vm-keys.sh SOCKET super|key NAME|type TEXT} in
    super)
        # Tap Super: the overview, which is where the blur is easiest to see.
        send meta_l
        ;;
    key)
        shift
        send "$(keyname "$1")"
        ;;
    type)
        # One character at a time without `read -n`, which dash does not have:
        # under /bin/sh it failed and sent nothing at all, which is why the
        # typing meant for the overview's search never appeared.
        shift
        rest=$1
        while [ -n "$rest" ]; do
            char=$(printf '%s' "$rest" | cut -c1)
            rest=$(printf '%s' "$rest" | cut -c2-)
            send "$(keyname "$char")"
            sleep 0.15
        done
        ;;
    *)
        printf 'zient: unknown command %s\n' "$1" >&2
        exit 2
        ;;
esac
