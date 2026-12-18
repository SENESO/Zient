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
    # Through bash, not through the file's own mode: the repository carries
    # tools/check-mirror.sh as 100644 because it was written through the web
    # editor, which cannot set the executable bit, and the runner's checkout
    # obeys that. Running it directly failed every test in this file with
    # PermissionError while the same suite passed on a developer's machine.
    return subprocess.run(["bash", str(CHECK)] + list(args), capture_output=True,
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
        # Packages.xz, not the Release file: the Release file answered 200 in a
        # second while the same service was 500ing on the packages the build
        # needs, so the index is the thing that has to answer.
        self.assertEqual(
            "%s/dists/%s/main/binary-amd64/Packages.xz" % (mirror.rstrip("/"), codename),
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
        self.assertIn("degraded, not merely slow", result.stderr)
        self.assertIn("Nothing in the repository is wrong", result.stderr)
        self.assertIn("/dists/resolute/main/binary-amd64/Packages.xz", result.stderr)


class TheBudget(unittest.TestCase):
    """Serving is the question, and serving inside a budget of seconds.

    The archive that broke three runs answered the Release file in a second and
    then took half a minute per package, so "it answered" was never the test.
    These run a real HTTP server on loopback: no network, no flakiness, and the
    thing being measured is the time the request actually took.
    """

    def serve(self, body=b"x" * 4096, delay=0.0, code=200):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if delay:
                    import time as _time
                    _time.sleep(delay)
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return "http://127.0.0.1:%d/ubuntu/pin" % server.server_address[1]

    def check(self, mirror, env):
        with tempfile.TemporaryDirectory() as where:
            conf = Path(where) / "mkosi.conf"
            conf.write_text("Mirror=%s\nRelease=resolute\n" % mirror, encoding="utf-8")
            return run([str(conf)], env=env)

    def serve_paths(self, routes, default=(200, b"x" * 4096)):
        """An archive that answers each suite differently, by path."""
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                code, body = default
                for fragment, answer in routes.items():
                    if fragment in self.path:
                        code, body = answer
                        break
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)
        return "http://127.0.0.1:%d/ubuntu/pin" % server.server_address[1]

    def test_the_budget_is_twenty_seconds_by_default(self):
        # Ten was set against a 1.4-second index; the same file at the same size
        # now takes eight to eleven seconds in a slow hour, and a gate that stops
        # every build for that protects nothing. Twenty still catches the
        # thirty-second hang and the dead service.
        result = run(["--help"])
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("default 20", result.stdout)

    def test_a_pocket_that_is_not_serving_is_named_and_fails(self):
        # Run 331: resolute answered 200 in 1.4 seconds and resolute-updates was
        # 500ing, so the old check passed and the build died eighty seconds
        # later at its package list. The suite that is not serving has to be the
        # one named.
        mirror = self.serve_paths({"/dists/resolute-updates/": (503, b"nope")})
        result = self.check(mirror, {"CHECK_MIRROR_SECONDS": "5"})
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("/dists/resolute-updates/main/binary-amd64/Packages.xz", result.stderr)
        self.assertIn("answered 503", result.stderr)
        self.assertIn("degraded, not merely slow", result.stderr)

    def test_a_pocket_the_snapshot_does_not_carry_is_not_an_outage(self):
        # A 404 means the snapshot never had that pocket. Inventing a failure
        # here would stop builds for something the archive did not promise, and
        # the build's own package list decides what to do about it.
        mirror = self.serve_paths({"/dists/resolute-security/": (404, b"no")})
        result = self.check(mirror, {"CHECK_MIRROR_SECONDS": "5"})
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("is not published on this snapshot", result.stdout)

    def test_an_index_served_inside_the_budget_passes(self):
        result = self.check(self.serve(), {"CHECK_MIRROR_SECONDS": "5"})
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("inside the 5s budget", result.stdout)

    def test_an_index_that_answers_too_slowly_is_called_slow_not_broken(self):
        # Three seconds against a one-second budget: a real number, measured.
        # It still stops the build, but it must not say "degraded" - an archive
        # answering 200 with the whole index is slow, and a message that sends
        # the next reader looking for an outage is worse than no message.
        result = self.check(self.serve(delay=3.0), {"CHECK_MIRROR_SECONDS": "1",
                                                   "CHECK_MIRROR_TIMEOUT": "10"})
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("over the 1s budget: the archive is slow, not broken", result.stderr)
        self.assertNotIn("degraded", result.stderr)

    def test_a_five_hundred_is_degraded_even_though_it_answered(self):
        # The exact failure of run 50020468387: an answer, and not a package.
        result = self.check(self.serve(body=b"nope", code=503),
                            {"CHECK_MIRROR_SECONDS": "5"})
        self.assertEqual(1, result.returncode, result.stdout + result.stderr)
        self.assertIn("answered 503", result.stderr)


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

    def test_the_check_leaves_its_line_where_the_repository_can_read_it(self):
        # The step summary needs a token, so "the pre-check passed" was a claim
        # nobody could check from the repository. The line goes into ci-facts and
        # ci-publish copies it to ci-results as mirror-check.txt.
        step = self.steps[[s.get("name") for s in self.steps]
                          .index("Check the pinned mirror answers")]
        self.assertIn("ci-facts/mirror-check.txt", step["run"])
        publish = (ROOT / "tools" / "ci-publish.sh").read_text(encoding="utf-8")
        self.assertIn('cp ci-facts/mirror-check.txt "$repo/mirror-check.txt"', publish)

    def test_the_check_runs_through_bash_and_its_failure_counts(self):
        # Two ways this step was green while doing nothing in run 50038848356:
        # the file is stored 100644 (the web editor cannot set the executable
        # bit), so executing it directly fails on a fresh checkout; and without
        # pipefail the step reports tee's exit status, not the check's.
        step = self.steps[[s.get("name") for s in self.steps]
                          .index("Check the pinned mirror answers")]
        self.assertIn("bash tools/check-mirror.sh", step["run"])
        self.assertIn("set -o pipefail", step["run"])

    def test_the_stamped_log_exists_before_the_build_starts(self):
        # 50014051301 was cancelled 27 minutes in and the always() publish step
        # found no mkosi-build.log at all, so the branch kept the previous run's
        # tail. An empty file lets the publish step say the log was empty.
        build = self.steps[[step.get("name") for step in self.steps].index("Build the image")]
        self.assertIn(": > mkosi-build.log", build["run"])

    def test_the_build_is_stopped_for_stalling_not_for_taking_long(self):
        # The job's 350-minute ceiling is not a limit anyone should reach: a
        # build that gets there has held a runner for six hours. But a wall
        # clock is the wrong instrument, and run 50192477008 proved it - 378
        # packages at 14.5 a minute with no fetch failure is a slow archive,
        # not a stuck build, and the 45-minute budget killed it and called it
        # stuck. What separates the two is progress: the log grows while the
        # build works and stops growing when it wedges. So the build is
        # stopped on ten silent minutes, and timeout is only the backstop for
        # something that prints forever without finishing.
        build = self.steps[[step.get("name") for step in self.steps].index("Build the image")]
        self.assertIn("BUILD_STALL_SECONDS", self.workflow["env"])
        self.assertIn("BUILD_BACKSTOP_SECONDS", self.workflow["env"])
        self.assertNotIn("BUILD_BUDGET_SECONDS", self.workflow["env"])
        # The backstop is well above any real build, so it cannot fire on a
        # slow one; the stall window is the one that has to be short enough to
        # save the runner and long enough to outlast a slow package fetch.
        self.assertGreaterEqual(int(self.workflow["env"]["BUILD_BACKSTOP_SECONDS"]), 3600)
        self.assertGreaterEqual(int(self.workflow["env"]["BUILD_STALL_SECONDS"]), 300)
        self.assertIn("timeout --signal=TERM --kill-after=60s", build["run"])
        self.assertIn('"$BUILD_STALL_SECONDS"', build["run"])
        self.assertIn('"$build_code" = 124', build["run"])
        # Each way of ending says which way it ended: a stall names the last
        # line the build printed, and 124 says it hit the backstop instead of
        # calling that a stall too.
        self.assertIn("stuck rather than slow", build["run"])
        self.assertIn("backstop", build["run"])
        self.assertNotIn("exceeded its", build["run"])

    def test_the_build_says_when_the_archive_is_failing(self):
        # A crawl and a wedge look the same in a tail; the rate is the
        # difference, and it has to be printed while the build runs and again
        # when it ends.
        build = self.steps[[step.get("name") for step in self.steps].index("Build the image")]
        self.assertIn("--diagnose-mirror", build["run"])
        self.assertIn("--summarise mkosi-build.log", build["run"])


if __name__ == "__main__":
    unittest.main()
