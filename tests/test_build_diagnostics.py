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
            # Six, not three: apt's retries are immediate, and three of them
            # were all spent inside one bad minute of the archive in run
            # 50201845581. The setting has to span the outage, not fit inside it.
            self.assertIn('Acquire::Retries "6"', body, path)
            self.assertIn('Acquire::http::Timeout "30"', body, path)
            self.assertIn('Acquire::https::Timeout "30"', body, path)
            self.assertIn('Acquire::http::Pipeline-Depth "0"', body, path)

    def test_the_build_runs_python_unbuffered(self):
        # mkosi is python and buffers when its output is a pipe, which it is.
        body = (ROOT / "tools" / "build-image.sh").read_text(encoding="utf-8")
        self.assertIn("export PYTHONUNBUFFERED=1", body)

class TheMirrorDiagnosis(unittest.TestCase):
    """A crawl and a wedge look the same in a tail; the rate is the difference.

    Run 50020468387 spoke every thirty seconds for thirty minutes and was called
    stuck. It was crawling: 29 packages fetched against 214 "Ign:" lines, 500s
    and a timeout from snapshot.ubuntu.com itself. The stamper now says that
    while the build runs, with the numbers it measured, and again in one line
    when the build ends.
    """

    # A clock that starts near zero, like a fresh runner's: the first diagnosis
    # has to be allowed to speak at once. It was not, because the "last said"
    # time started at 0.0 and was compared with a monotonic clock that also
    # starts near zero, which muted the line for the first five minutes of every
    # build - exactly the window where a crawl needs naming.
    FRESH_CLOCK = (
        "import importlib.util, sys, time\n"
        "spec = importlib.util.spec_from_file_location('stamp', sys.argv[1])\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "clock = [100.0]\n"
        "time.monotonic = lambda: clock[0]\n"
        "sys.exit(module.main(sys.argv[2:]))\n")

    def run_stamp(self, lines, *args):
        result = subprocess.run(
            [sys.executable, "-c", self.FRESH_CLOCK, str(STAMP)] + list(args),
            input="\n".join(lines) + "\n", capture_output=True, text=True, timeout=60)
        return result.stdout + result.stderr

    @staticmethod
    def crawl(fetches, failures):
        lines = []
        for index in range(fetches):
            lines.append("Get:%d http://snapshot.ubuntu.com/ubuntu/pin resolute/main amd64 pkg%d" % (index, index))
            if index < failures:
                lines.append("   500  Internal Server Error [IP: 185.125.189.36 443]")
        return lines

    def test_a_crawling_build_is_named_with_its_rate(self):
        out = self.run_stamp(self.crawl(8, 5), "--diagnose-mirror", "--mirror-failures", "3")
        self.assertIn("the pinned mirror is degraded", out)
        self.assertIn("This build is crawling, not hung", out)
        self.assertRegex(out, r"\d+ fetch failures in the last \d+ minutes and \d+ packages fetched, [\d.]+ a minute")

    def test_a_healthy_archive_says_nothing_about_degradation(self):
        out = self.run_stamp(self.crawl(40, 0), "--diagnose-mirror")
        self.assertNotIn("degraded", out)

    def test_it_says_it_once_not_on_every_failing_line(self):
        out = self.run_stamp(self.crawl(12, 12), "--diagnose-mirror", "--mirror-failures", "2")
        self.assertEqual(1, out.count("the pinned mirror is degraded"), out)

    def test_the_line_is_off_unless_it_is_asked_for(self):
        # The stamper is also the thing that makes any log readable; a build
        # log full of diagnosis lines would be its own problem.
        out = self.run_stamp(self.crawl(8, 5), "--mirror-failures", "3")
        self.assertNotIn("degraded", out)

    def test_a_finished_log_summarises_its_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "build.log"
            log.write_text("\n".join([
                "10:00:00 Get:1 http://snapshot.ubuntu.com/ubuntu/pin pkg1",
                "10:00:30    500  Internal Server Error [IP: 185.125.189.36 443]",
                "10:01:00 Get:2 http://snapshot.ubuntu.com/ubuntu/pin pkg2",
                "10:02:00 Get:3 http://snapshot.ubuntu.com/ubuntu/pin pkg3",
            ]) + "\n", encoding="utf-8")
            out = self.run_stamp([], "--summarise", str(log))
        self.assertIn("3 packages fetched, 1 fetch failures in 2.0 minutes (1.5 packages a minute)", out)

    def test_a_log_that_is_not_there_says_so(self):
        out = self.run_stamp([], "--summarise", "/nonexistent/mkosi-build.log")
        self.assertIn("there is no readable log", out)
