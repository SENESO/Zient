#!/usr/bin/env python3
"""Run commands in a guest through its serial console.

The monitor socket can press keys, but it can only press them at whatever has
the keyboard, which is why the capture photographed a language dropdown when it
asked for a window. The serial console is a login on ttyS0: commands typed here
run inside the guest, in the guest's own filesystem, and print their output
back. That is how the capture starts an application in the session, and how
anything else in this repository can be checked from inside a booted image
instead of being assumed.

  tools/vm-console.py SOCKET --login zient:zient --run "systemctl is-system-running"
  tools/vm-console.py SOCKET --login zient:zient --run "ls /tmp" --timeout 30

Exits 0 when every command ran, 1 when the login or a command timed out.
"""

import argparse
import os
import re
import socket
import sys
import time

ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07]*\x07")

PROMPTS = ("$ ", "# ")


class Console:
    def __init__(self, path, timeout=60):
        self.client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.client.connect(path)
        self.client.settimeout(1.0)
        self.timeout = timeout
        self.buffer = ""

    def read_until(self, needles, timeout=None):
        deadline = time.time() + (timeout if timeout is not None else self.timeout)
        while time.time() < deadline:
            try:
                chunk = self.client.recv(65536)
            except socket.timeout:
                continue
            if not chunk:
                break
            self.buffer += chunk.decode(errors="replace")
            for needle in needles:
                if needle in self.buffer:
                    return needle
        return None

    def send(self, text):
        self.client.sendall(text.encode())

    def line(self, text):
        self.send(text + "\n")
        time.sleep(0.4)

    def login(self, user, password):
        # The prompt was printed at boot, before anything was connected to this
        # socket, and a serial chardev only forwards what happens while a client
        # is attached. An Enter makes getty print it again.
        for _ in range(6):
            self.send("\n")
            if self.read_until(("login: ", "Password: "), 8) is not None:
                break
        else:
            print("zient: console said, last 500 characters:", file=sys.stderr)
            print(self.buffer[-500:], file=sys.stderr)
            raise SystemExit("the console never offered a login prompt")
        if "login: " in self.buffer and "Password: " not in self.buffer.split("login: ")[-1]:
            self.line(user)
        if self.read_until(("Password: ",), 30) is None:
            raise SystemExit("the console never asked for a password")
        self.line(password)
        if self.read_until(PROMPTS, 60) is None:
            raise SystemExit("the login did not reach a shell prompt")
        self.buffer = ""
        print("zient: logged in to the serial console as %s" % user)

    def run(self, command, settle=2.0):
        self.buffer = ""
        self.line(command)
        marker = "__done__%d" % int(time.time() * 1000 % 100000)
        self.line("echo %s" % marker)
        if self.read_until((marker,), self.timeout) is None:
            print("zient: command did not finish: %s" % command, file=sys.stderr)
            return None
        output = self.buffer.split(command)[-1]
        output = output.replace("echo %s" % marker, "").replace(marker, "")
        print(ANSI.sub("", output).strip())
        time.sleep(settle)
        return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("socket", help="the console socket run-vm.sh opened")
    parser.add_argument("--login", help="user:password for the ttyS0 login")
    parser.add_argument("--run", action="append", default=[], help="a command to run")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--settle", type=float, default=2.0)
    args = parser.parse_args()

    if not os.path.exists(args.socket):
        raise SystemExit("%s does not exist; is the guest running?" % args.socket)

    console = Console(args.socket, args.timeout)
    if args.login:
        user, _, password = args.login.partition(":")
        console.login(user, password)
    failed = False
    for command in args.run:
        if console.run(command, args.settle) is None:
            failed = True
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
