#!/usr/bin/env python3
"""Press a key combination in the guest through qemu's own monitor.

    zient/ci/key.py --socket work/qmp.sock --keys meta_l,esc

Kept in a file for the same reason screendump.py is: a heredoc inside a YAML
block scalar is one indentation mistake away from not being a workflow.
"""
import argparse
import json
import socket
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--socket", required=True)
    parser.add_argument("--keys", help="qcode names, comma separated")
    parser.add_argument("--click", help="move the pointer there and click, as X,Y")
    arguments = parser.parse_args()

    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(20)
    try:
        sock.connect(arguments.socket)
    except OSError as error:
        print("no qmp socket at %s: %s" % (arguments.socket, error))
        return 1
    sock.recv(65536)

    def qmp(command):
        sock.sendall((json.dumps(command) + "\n").encode())
        time.sleep(1.0)
        return sock.recv(65536).decode("utf-8", "replace")

    qmp({"execute": "qmp_capabilities"})

    # A click, for when the shortcut has to reach the desktop rather than
    # whatever window happens to hold focus.
    if arguments.click:
        x_text, y_text = arguments.click.split(",")
        x, y = int(x_text), int(y_text)
        qmp({"execute": "input-send-event", "arguments": {"events": [
            {"type": "abs", "data": {"axis": "x", "value": x}},
            {"type": "abs", "data": {"axis": "y", "value": y}},
        ]}})
        qmp({"execute": "input-send-event", "arguments": {"events": [
            {"type": "btn", "data": {"down": True, "button": "left"}},
        ]}})
        qmp({"execute": "input-send-event", "arguments": {"events": [
            {"type": "btn", "data": {"down": False, "button": "left"}},
        ]}})
        print("clicked %d,%d" % (x, y))

    if arguments.keys:
        keys = [{"type": "qcode", "data": name.strip()} for name in arguments.keys.split(",") if name.strip()]
        if not keys:
            print("no keys given")
            return 2
        print(qmp({"execute": "send-key", "arguments": {"keys": keys, "hold-time": 100}}).strip()[:300])
    if not arguments.keys and not arguments.click:
        print("nothing to do: give --keys or --click")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
