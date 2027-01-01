#!/usr/bin/env python3
"""Drive the guest's serial console.

The VM proof has no other way in: the image boots to a greeter, so the only
channel that answers without a desktop is the serial console. This connects to
qemu's serial socket, waits for a shell, mounts the host's 9p share, runs the
guest script, and passes its exit code back.

Everything the guest says is written to the log and echoed, so a run that stops
half way still leaves the reason in the record.
"""
import argparse
import re
import socket
import sys
import threading
import time

# A prompt is not required to end its line. Run 168 printed
# "root@runnervmdxvd2:/# " with systemd's own status text continuing on the same
# line, so a pattern anchored to the end of the line never matched and the
# console waited its full thirty minutes while a root shell sat there. The bash
# prompt is matched by its shape - user@host:path# - and a getty's by "login:".
PROMPT = r"(?m)(?:login: ?$|[\w.-]+@[\w.-]+:[^\n#]*# )"
MOUNT_OK = r"ZIENT-MOUNT-OK"
MOUNT_FAIL = r"ZIENT-MOUNT-FAIL"
GUEST_EXIT = r"ZIENT-GUEST-EXIT=(\d+)"


class Console:
    def __init__(self, path, log_path, connect_timeout):
        deadline = time.time() + connect_timeout
        while True:
            try:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.connect(path)
                break
            except OSError as err:
                if time.time() > deadline:
                    raise SystemExit(f"console: no serial socket at {path} after {connect_timeout}s: {err}")
                time.sleep(1)
        self.buf = ""
        self.lock = threading.Lock()
        self.log = open(log_path, "a", encoding="utf-8", errors="replace")
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while True:
            try:
                data = self.sock.recv(4096)
            except OSError:
                return
            if not data:
                return
            text = data.decode("utf-8", "replace")
            with self.lock:
                self.buf += text
                self.log.write(text)
                self.log.flush()
            sys.stdout.write(text)
            sys.stdout.flush()

    def expect(self, pattern, timeout, start=0):
        deadline = time.time() + timeout
        rx = re.compile(pattern)
        while time.time() < deadline:
            with self.lock:
                match = rx.search(self.buf, start)
            if match:
                return match
            time.sleep(1)
        raise TimeoutError(f"console: waited {timeout}s for {pattern}")

    def send(self, line):
        self.sock.sendall((line + "\n").encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--socket", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--share-tag", default="zient")
    ap.add_argument("--script", required=True, help="path of the guest script, inside the share")
    ap.add_argument("--user", default="", help="live user to log in as, if the guest asks")
    ap.add_argument("--boot-timeout", type=int, default=1800)
    ap.add_argument("--run-timeout", type=int, default=2700)
    args = ap.parse_args()

    con = Console(args.socket, args.log, connect_timeout=300)
    print("console: connected", flush=True)

    try:
        match = con.expect(PROMPT, args.boot_timeout)
    except TimeoutError as err:
        print(f"console: {err}; the guest never reached a prompt", flush=True)
        return 2
    print(f"console: prompt seen: {match.group(0)!r}", flush=True)

    # The kernel command line asks for a debug shell on this console, which is
    # root with no password. If the medium ignores that, a getty asks for a
    # login instead, and then the live user is tried with the passwords a live
    # medium is known to use - named here as guesses, not as facts.
    if "login:" in match.group(0):
        candidates = [args.user] if args.user else []
        candidates += ["pop-os", "ubuntu", "live"]
        for user in candidates:
            con.send(user)
            try:
                con.expect(r"(?i)password:", 60)
            except TimeoutError:
                continue
            for password in ["", user, "ubuntu", "pop-os", "live", "changeme"]:
                con.send(password)
                try:
                    con.expect(r"(?m)^(?:.*[#$] ?$)", 60)
                    print(f"console: logged in as {user!r} with {'an empty password' if password == '' else 'a guess that worked'}", flush=True)
                    match = None
                    break
                except TimeoutError:
                    pass
            if match is None:
                break
        if match is not None:
            print("console: no login worked; the passwords tried are in the log", flush=True)
            return 3

    con.send(f"mount -t 9p -o trans=virtio,version=9p2000.L {args.share_tag} /mnt "
             f"&& echo {MOUNT_OK} || echo {MOUNT_FAIL}")
    try:
        seen = con.expect(f"({MOUNT_OK}|{MOUNT_FAIL})", 120)
    except TimeoutError as err:
        print(f"console: {err}", flush=True)
        return 4
    if seen.group(0) == MOUNT_FAIL:
        print("console: the guest could not mount the 9p share; its own error is above", flush=True)
        return 5

    con.send(f"bash /mnt/{args.script}; echo ZIENT-GUEST-EXIT=$?")
    try:
        done = con.expect(GUEST_EXIT, args.run_timeout)
    except TimeoutError as err:
        print(f"console: {err}; the guest script did not finish", flush=True)
        return 6
    code = int(done.group(1))
    print(f"console: the guest script exited {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
