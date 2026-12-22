#!/usr/bin/env python3
"""Ask qemu for one photograph of the guest's screen.

    zient/ci/screendump.py --socket work/qmp.sock --out work/frame-300.ppm

Kept in a file rather than inlined in the workflow because a heredoc inside a
YAML block scalar broke the workflow twice today: the body's indentation has to
match the block, and when it does not, the workflow is not a workflow at all.
"""
import argparse
import json
import socket
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--socket", required=True)
    parser.add_argument("--out", required=True)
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
        time.sleep(1.5)
        return sock.recv(65536).decode("utf-8", "replace")

    qmp({"execute": "qmp_capabilities"})
    print(qmp({"execute": "screendump", "arguments": {"filename": arguments.out}}).strip()[:300])
    return 0


if __name__ == "__main__":
    sys.exit(main())
