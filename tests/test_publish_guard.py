"""The publish refuses the two silent successes that cost a night of frames.

A publish that wrote "final: 0 screenshots" while its own capture log listed
the window as present, and a run that died before capture replacing the last
good publish with an empty one. Both are refusals now, and this runs the real
script against a stub git so the refusal is behaviour, not a string in a file.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLISH = ROOT / "tools/ci-publish.sh"

STUB = """#!/bin/sh
case "$1" in
    clone) for last; do :; done; mkdir -p "$last"; exit 0 ;;
    -C) shift; shift; [ "$1" = push ] && echo "push" >> "$PUSH_LOG"; exit 0 ;;
esac
exit 0
"""

LOG = """zient: capture steps:
zient:   0-boot.png: present, 8564 bytes, bd714355a6332ca5
zient:   5-store.png: present, 295035 bytes, 0d084d2e2aa3beab
zient:   9-final-frame.png: MISSING
"""


class ThePublishGuard(unittest.TestCase):
    def run_publish(self, frames, capture_log):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "screenshots").mkdir()
        for name in frames:
            (tmp / "screenshots" / name).write_bytes(b"\x89PNG\r\n\x1a\n")
        if capture_log is not None:
            (tmp / "screenshots" / "capture.log").write_text(capture_log, encoding="utf-8")
        bindir = tmp / "bin"
        bindir.mkdir()
        (bindir / "git").write_text(STUB, encoding="utf-8")
        (bindir / "git").chmod(0o755)
        env = dict(os.environ, TOKEN="t", REPOSITORY="o/r", RUN="1",
                   RUNNER_TEMP=str(tmp), PUSH_LOG=str(tmp / "pushes.txt"),
                   PATH="%s:%s" % (bindir, os.environ.get("PATH", "")))
        result = subprocess.run(["sh", str(PUBLISH), "--final"], cwd=tmp, env=env,
                                capture_output=True, text=True)
        pushes = (tmp / "pushes.txt").read_text() if (tmp / "pushes.txt").exists() else ""
        return result, pushes

    def test_it_refuses_when_the_log_names_a_frame_the_publish_lacks(self):
        result, pushes = self.run_publish(["0-boot.png"], LOG)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("does not have them", result.stdout)
        self.assertIn("5-store.png", result.stdout)
        self.assertEqual(pushes, "", "it pushed a publish it had just refused")

    def test_a_run_that_captured_nothing_leaves_the_last_publish_alone(self):
        # Two rules that both hold: the branch keeps the last good run, and a
        # run with nothing to show for itself is red rather than green. The
        # publish used to exit 0 here, which is how a build with no frames
        # looked healthy for two runs; it now exits 1 and still pushes nothing.
        result, pushes = self.run_publish([], "zient: capture steps:\nzient:   5-store.png: MISSING\n")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("previous publish is left as it was", result.stdout)
        self.assertEqual(pushes, "", "an empty run replaced the branch")

    def test_a_complete_capture_publishes(self):
        result, pushes = self.run_publish(["0-boot.png", "5-store.png"], LOG)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("push", pushes)
