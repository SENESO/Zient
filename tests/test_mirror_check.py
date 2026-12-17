"""The build asks the pinned archive whether it is there before it starts.

Two runs were lost to the mirror in one morning. 50010202078 died twenty seconds
into "Build the image" with "HTTP Error 503: Service Unavailable" from
snapshot.ubuntu.com, and 50014051301 then sat in the same step for 27 minutes
because the mirror answered when it was dispatched and had gone away by the time
apt asked it for packages. Neither run had to be discovered that way: the
question is one HTTP request, and it belongs before the disk is cleared and mkosi
is installed.

The checks here hold the script to the two things that matter - it asks for the
archive the build actually uses, read from mkosi.conf rather than a second copy,
and it fails with a named cause instead of a bare exit code - and hold the
workflow to running it before the build.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHECK = ROOT / "tools" / "check-mirror.sh"
CONF = ROOT / "mkosi.conf"
WORKFLOW = ROOT / ".github" / "workflows" / "build-image.yml"


def run(args, env=None, timeout=40):
    import os

    environment = dict(os.environ)
    environment.update(env or {})
    return subprocess.run([str(CHECK)] + list(args), capture_output=True,
                          text=True, timeout=timeout, env=environment)


class TheArchiveItAsks(unittest.TestCase):
    def test_it_asks_for_the_archive_the_build_uses(self):
        # Mirror= and Release= from mkosi.conf, joined the way an apt source is,
        # so the check cannot drift from the build by holding its own copy.
        result = run(["--print-url"])
        self.assertEqual(0, result.returncode, result.stderr)
        body = CONF.read_text(encoding="utf-8")
        mirror = [line.split("=", 1)[1] for line in body.splitlines()
                  if line.startswith("Mirror=")][-1]
        codename = [line.split("=", 1)[1] for line in body.splitlines()
                    if line.startswith("Release=")][-1]
        self.assertEqual("%s/dists/%s/Release" % (mirror.rstrip("/"), codename),
                         result.stdout.strip())

    def test_a_config_without_a_mirror_says_so(self):
        with tempfile.TemporaryDirectory() as where:
            conf = Path(where) / "mkosi.conf"
            conf.write_text("Release=resolute\n", encoding="utf-8")
            result = run([str(conf)])
        self.assertEqual(2, result.returncode, result.stdout + result.stderr)
        self.assertIn("no Mirror= line", result.stderr)


class WhenTheArchiveIsNotThere(unittest.TestCase):
    def test_an_unreachable_mirror_fails_with_the_reason(self):
        # A port nothing listens on answers immediately, so this needs no network
        # and cannot go flaky: the point is the message, not the timeout.
        with tempfile.TemporaryDirectory() as where:
            conf = Path(where) / "mkosi.conf"
            conf.write_text("Mirror=http://127.0.0.1:9/ubuntu/pin\nRelease=resolute\n",
                            encoding="utf-8")
            result = run([str(conf)], env={"CHECK_MIRROR_TIMEOUT": "2"})
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("not 200", result.stderr)
        self.assertIn("Nothing in the repository is wrong", result.stderr)
        self.assertIn("/dists/resolute/Release", result.stderr)


class TheWorkflow(unittest.TestCase):
    def setUp(self):
        self.body = WORKFLOW.read_text(encoding="utf-8")
        self.workflow = yaml.safe_load(self.body)
        self.steps = self.workflow["jobs"]["build"]["steps"]

    def test_the_check_runs_before_the_build(self):
        names = [step.get("name", "") for step in self.steps]
        check = names.index("Check the pinned mirror answers")
        build = names.index("Build the image")
        self.assertLess(check, build)
        # And before the expensive preparation, which is the point of asking
        # early: the disk clear alone costs two minutes.
        self.assertLess(check, names.index("Free disk space"))

    def test_the_stamped_log_exists_before_the_build_starts(self):
        # 50014051301 was cancelled 27 minutes in and the always() publish step
        # found no mkosi-build.log at all, so the branch kept the previous run's
        # tail. An empty file lets the publish step say the log was empty.
        build = self.steps[[step.get("name") for step in self.steps].index("Build the image")]
        self.assertIn(": > mkosi-build.log", build["run"])


if __name__ == "__main__":
    unittest.main()
