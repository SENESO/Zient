#!/usr/bin/env python3
"""Put a time on every line of a build's output, and say when it goes quiet.

Two builds wedged in the same step tonight - 55 minutes and then 38, against the
15 to 16 the step takes when it works - and the log that would have shown where
they stopped was in an artifact that needs a token to read. What a reader needs
is the last line, its time, and how long the silence after it lasted.

So every line gets a timestamp, and when nothing arrives for a while a heartbeat
line says how long it has been. The heartbeat is the part that makes a stall
visible while it is happening: a build that has stopped printing shows
"-- no output for 300 seconds --" in the log instead of an absence.

The output goes to stdout, unbuffered, and to --also when it is given, so the
job console and the published file carry the same lines.
"""

import argparse
import sys
import threading
import time


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--also", help="a file to append the same stamped lines to")
    parser.add_argument("--idle-heartbeat", type=float, default=30.0,
                        help="seconds of silence before a heartbeat line (default 30)")
    args = parser.parse_args(argv)

    also = open(args.also, "a", buffering=1, encoding="utf-8") if args.also else None
    lock = threading.Lock()
    last_line = [time.monotonic()]

    def emit(text):
        stamp = time.strftime("%H:%M:%S", time.gmtime())
        line = "%s %s" % (stamp, text)
        with lock:
            sys.stdout.write(line + "\n")
            sys.stdout.flush()
            if also is not None:
                also.write(line + "\n")
                also.flush()

    stop = threading.Event()

    def heartbeat():
        # Check twice as often as the heartbeat is long, so a silence is reported
        # when it reaches the interval rather than whenever the next whole second
        # happens to fall.
        tick = max(0.05, min(1.0, args.idle_heartbeat / 2.0))
        while not stop.wait(tick):
            quiet = time.monotonic() - last_line[0]
            if quiet >= args.idle_heartbeat:
                emit("-- no output for %d seconds --" % int(quiet))
                last_line[0] = time.monotonic()

    ticker = threading.Thread(target=heartbeat, daemon=True)
    ticker.start()
    try:
        for line in sys.stdin:
            last_line[0] = time.monotonic()
            emit(line.rstrip("\n"))
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if also is not None:
            also.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
