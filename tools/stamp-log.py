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
import collections
import re
import sys
import threading
import time

# What a degraded archive looks like in apt's own words. Run 50020468387's log
# is the reference: 214 "Ign:" lines against 29 fetches, "500 Internal Server
# Error" three times, "Connection timed out" once, and every gap one heartbeat
# wide. A build doing that is not wedged, it is crawling, and the difference is
# worth naming while it is happening.
MIRROR_FAILURE = re.compile(
    r'500\s+Internal Server Error|Connection timed out|Could not connect|'
    r'Temporary failure|Failed to fetch|Hash Sum mismatch', re.IGNORECASE)
MIRROR_FETCH = re.compile(r'\bGet:\d+\b')


def summarise(path, window):
    """One line about an existing stamped log: how fast it fetched, how often it failed."""
    lines = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError as error:
        return "there is no readable log at %s (%s)" % (path, error)
    if not lines:
        return "the log at %s is empty" % path
    fetches = sum(1 for line in lines if MIRROR_FETCH.search(line))
    failures = sum(1 for line in lines if MIRROR_FAILURE.search(line))
    stamps = [line.split(" ", 1)[0] for line in lines
              if line[:8].count(":") == 2 and line.split(" ", 1)[0].replace(":", "").isdigit()]
    span = ""
    if len(stamps) >= 2:
        def seconds(value):
            parts = [int(part) for part in value.split(":")]
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        minutes = max((seconds(stamps[-1]) - seconds(stamps[0])) / 60.0, 0.1)
        span = " in %.1f minutes (%.1f packages a minute)" % (minutes, fetches / minutes)
    return ("%d packages fetched, %d fetch failures%s" % (fetches, failures, span))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--also", help="a file to append the same stamped lines to")
    parser.add_argument("--idle-heartbeat", type=float, default=30.0,
                        help="seconds of silence before a heartbeat line (default 30)")
    parser.add_argument("--diagnose-mirror", action="store_true",
                        help="say out loud when the archive is failing fetches and the build is crawling")
    parser.add_argument("--mirror-window", type=float, default=600.0,
                        help="seconds of history the diagnosis looks at (default 600)")
    parser.add_argument("--mirror-failures", type=int, default=5,
                        help="fetch failures inside the window that make it degraded (default 5)")
    parser.add_argument("--mirror-repeat", type=float, default=300.0,
                        help="seconds before the same diagnosis is said again (default 300)")
    parser.add_argument("--summarise", metavar="FILE",
                        help="print the fetch rate and failure count of an existing stamped log and exit")
    args = parser.parse_args(argv)

    if args.summarise:
        print(summarise(args.summarise, args.mirror_window))
        return 0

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

    # Rolling history for the mirror diagnosis: how many fetches and how many
    # failures happened inside the window, so the line can carry a rate rather
    # than an adjective.
    fetches = collections.deque()
    failures = collections.deque()
    # Far enough in the past that the first diagnosis can speak at once; a
    # monotonic clock starts near zero on a fresh boot, so 0.0 would mute it.
    last_said = [-1e9]

    def note(text):
        now = time.monotonic()
        if MIRROR_FETCH.search(text):
            fetches.append(now)
        if MIRROR_FAILURE.search(text):
            failures.append(now)
        while fetches and now - fetches[0] > args.mirror_window:
            fetches.popleft()
        while failures and now - failures[0] > args.mirror_window:
            failures.popleft()
        if not args.diagnose_mirror:
            return
        if len(failures) < args.mirror_failures:
            return
        if now - last_said[0] < args.mirror_repeat:
            return
        last_said[0] = now
        minutes = max(args.mirror_window / 60.0, 0.1)
        rate = len(fetches) / minutes
        emit("-- the pinned mirror is degraded: %d fetch failures in the last %d minutes "
             "and %d packages fetched, %.1f a minute. This build is crawling, not hung. --"
             % (len(failures), int(minutes), len(fetches), rate))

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
            text = line.rstrip("\n")
            emit(text)
            note(text)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        if also is not None:
            also.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
