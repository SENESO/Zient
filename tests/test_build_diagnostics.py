"""A build that stops printing has to leave a time and a gap, not an absence.

Two builds wedged in the same step tonight, 55 minutes and then 38, against the
15 to 16 the step takes when it works, and the log they left was in an artifact
that needs a token to read. These tests hold the stamper to the two things that
would have made those runs readable while they were happening: every line carries
a time, and a silence prints a line saying how long it has lasted.
"""

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAMP = ROOT / "tools" / "stamp-log.py"


class TheStamp(unittest.TestCase):
    def run_stamp(self, lines, *args, delay=0.0):
        process = subprocess.Popen(
            [sys.executable, str(STAMP)] + list(args),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        for line in lines:
            process.stdin.write(line + "\n")
            process.stdin.flush()
            if delay:
                time.sleep(delay)
        process.stdin.close()
        out = process.stdout.read()
        process.wait()
        return out

    def test_every_line_carries_a_time(self):
        out = self.run_stamp(["Installing packages", "Running the post-install script"])
        lines = [line for line in out.splitlines() if line]
        self.assertEqual(2, len(lines), out)
        for line in lines:
            self.assertRegex(line, r"^\d\d:\d\d:\d\d ")
        self.assertIn("Installing packages", lines[0])
        self.assertIn("Running the post-install script", lines[1])

    def test_a_silence_prints_how_long_it_has_lasted(self):
        # The heartbeat is the whole point: a build that has stopped printing
        # says so, in the log, while it is stuck.
        out = self.run_stamp(["before the silence", "after it"], "--idle-heartbeat", "0.4",
                             delay=1.0)
        self.assertIn("before the silence", out)
        self.assertIn("after it", out)
        self.assertRegex(out, r"-- no output for \d+ seconds --")

    def test_the_same_lines_go_to_the_file_it_is_given(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "build.log"
            out = self.run_stamp(["one line"], "--also", str(log))
            self.assertEqual(out.splitlines(), log.read_text(encoding="utf-8").splitlines())
            self.assertIn("one line", log.read_text(encoding="utf-8"))


class TheBuildStep(unittest.TestCase):
    """The workflow has to use it, and has to publish the log without frames."""

    WORKFLOW = ROOT / ".github" / "workflows" / "build-image.yml"

    def setUp(self):
        self.workflow = self.WORKFLOW.read_text(encoding="utf-8")

    def test_the_build_output_goes_through_the_stamper(self):
        self.assertIn("tools/stamp-log.py --also mkosi-build.log", self.workflow)
        self.assertNotIn("sudo tools/build-image.sh 2>&1 | tee mkosi-build.log", self.workflow)

    def test_the_log_is_published_even_when_the_run_was_cancelled(self):
        # Runs 268 and 269 were cancelled inside the build step and left nothing
        # readable: --final refuses without frames, and the artifact needs a
        # token. This step is the one that leaves the log.
        self.assertIn("tools/ci-publish.sh --build-log", self.workflow)
        block = self.workflow.split("Publish the build log even when the run was cancelled", 1)[1]
        self.assertIn("if: always()", block.split("- name:", 1)[0])


class TheFetchTimeouts(unittest.TestCase):
    """A wedged download fails in ninety seconds instead of never."""

    FILES = (ROOT / "mkosi.extra/etc/apt/apt.conf.d/90-zient-fetch-timeouts",
             ROOT / "mkosi.sandbox/etc/apt/apt.conf.d/90-zient-fetch-timeouts")

    def test_both_trees_carry_the_timeouts(self):
        for path in self.FILES:
            body = path.read_text(encoding="utf-8")
            self.assertIn('Acquire::Retries "3"', body, path)
            self.assertIn('Acquire::http::Timeout "30"', body, path)
            self.assertIn('Acquire::https::Timeout "30"', body, path)
            self.assertIn('Acquire::http::Pipeline-Depth "0"', body, path)

    def test_the_build_runs_python_unbuffered(self):
        # mkosi is python and buffers when its output is a pipe, which it is.
        body = (ROOT / "tools" / "build-image.sh").read_text(encoding="utf-8")
        self.assertIn("export PYTHONUNBUFFERED=1", body)
