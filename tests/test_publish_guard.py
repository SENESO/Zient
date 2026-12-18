"""The publish has three outcomes, and they are not the same thing.

  nothing to show   no frames, or a frame whose bytes or hash cannot be read:
                    the job fails, the branch keeps the last good artefacts, and
                    the message names what was wrong.
  nothing new       the tree is the tree the branch already holds: reported once
                    and a success, because a quiet run is not a broken one.
  refused           auth, a protected branch, a non-fast-forward: the job fails
                    and the remote's own words are printed.

Every case runs the real script against a stub git, so what is asserted is
behaviour rather than a string in a file.
"""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLISH = ROOT / "tools/ci-publish.sh"

PNG = b"\x89PNG\r\n\x1a\n"

STUB = """#!/bin/sh
case "$1" in
    clone)
        for last; do :; done
        mkdir -p "$last"
        [ -n "${STUB_SEED:-}" ] && cp -r "$STUB_SEED"/. "$last"/ 2>/dev/null
        exit 0
        ;;
    -C)
        shift 2
        case "$1" in
            commit)
                [ -n "${STUB_COMMIT_FAILS:-}" ] && exit 1
                exit 0
                ;;
            push)
                if [ -n "${STUB_PUSH_FAILS:-}" ]; then
                    echo "remote: Permission to o/r.git denied to zient-ci." >&2
                    exit 1
                fi
                echo "push" >> "$PUSH_LOG"
                exit 0
                ;;
        esac
        exit 0
        ;;
esac
exit 0
"""

LOG = """zient: capture steps:
zient:   0-boot.png: present, 8564 bytes, bd714355a6332ca5
zient:   5-store.png: present, 295035 bytes, 0d084d2e2aa3beab
"""


class TheThreePublishOutcomes(unittest.TestCase):
    def run_publish(self, frames, capture_log, extra_env=None):
        tmp = Path(tempfile.mkdtemp())
        (tmp / "screenshots").mkdir()
        for name, data in frames.items():
            (tmp / "screenshots" / name).write_bytes(data)
        if capture_log is not None:
            (tmp / "screenshots" / "capture.log").write_text(capture_log, encoding="utf-8")
        bindir = tmp / "bin"
        bindir.mkdir()
        (bindir / "git").write_text(STUB, encoding="utf-8")
        (bindir / "git").chmod(0o755)
        env = dict(os.environ, TOKEN="t", REPOSITORY="o/r", RUN="1",
                   RUNNER_TEMP=str(tmp), PUSH_LOG=str(tmp / "pushes.txt"),
                   PUSH_RETRY_SLEEP="0",
                   PATH="%s:%s" % (bindir, os.environ.get("PATH", "")))
        env.update(extra_env or {})
        result = subprocess.run(["sh", str(PUBLISH), "--final"], cwd=tmp, env=env,
                                capture_output=True, text=True)
        pushes = (tmp / "pushes.txt").read_text() if (tmp / "pushes.txt").exists() else ""
        return result, pushes

    def test_nothing_to_show_fails_the_job_and_keeps_the_last_publish(self):
        # Two rules that both hold: the branch keeps the last good run, and a
        # run with nothing to show for itself is red rather than green. The
        # publish used to exit 0 here, which is how a build with no frames
        # looked healthy for two runs; it now exits 1 and still pushes nothing.
        result, pushes = self.run_publish(
            {}, "zient: capture steps:\nzient:   5-store.png: MISSING\n")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("no frames captured", result.stdout)
        self.assertIn("previous publish is left as it was", result.stdout)
        self.assertEqual(pushes, "", "an empty run replaced the branch")

    def test_a_frame_that_cannot_be_read_fails_the_job(self):
        result, pushes = self.run_publish(
            {"0-boot.png": PNG, "5-store.png": b""}, LOG)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("5-store.png(empty)", result.stdout)
        self.assertEqual(pushes, "", "a frame that cannot be read was published")

    def test_the_log_and_the_publish_disagreeing_fails_the_job(self):
        result, pushes = self.run_publish({"0-boot.png": PNG}, LOG)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("does not have them", result.stdout)
        self.assertIn("5-store.png", result.stdout)
        self.assertEqual(pushes, "", "it pushed a publish it had just refused")

    def test_nothing_new_is_a_no_op_and_succeeds(self):
        result, pushes = self.run_publish(
            {"0-boot.png": PNG, "5-store.png": PNG}, LOG,
            extra_env={"STUB_COMMIT_FAILS": "1"})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("nothing new to publish", result.stdout)
        self.assertEqual(pushes, "", "a no-op should not push")

    def test_a_refused_push_fails_the_job_with_the_remote_words(self):
        result, pushes = self.run_publish(
            {"0-boot.png": PNG, "5-store.png": PNG}, LOG,
            extra_env={"STUB_PUSH_FAILS": "1"})
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("denied", result.stdout + result.stderr)
        self.assertEqual(pushes, "", "a failed push reported a push")

    def test_a_complete_capture_publishes(self):
        result, pushes = self.run_publish({"0-boot.png": PNG, "5-store.png": PNG}, LOG)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("push", pushes)

    def test_a_log_only_publish_does_not_copy_the_previous_runs_pictures(self):
        # Run 356's runs/356/ held run 355's frames byte for byte, because the
        # build-log mode copied whatever pictures happened to be at the top
        # level and those were the run before's. A run that has no frames of its
        # own must not publish someone else's under its number.
        tmp = Path(tempfile.mkdtemp())
        (tmp / "mkosi-build.log").write_text("10:00:00 Get:1 something\n", encoding="utf-8")
        (tmp / "0-boot.png").write_bytes(PNG)          # the previous run's frame
        (tmp / "build-tail.txt").write_text("old tail\n", encoding="utf-8")
        bindir = tmp / "bin"
        bindir.mkdir()
        (bindir / "git").write_text(STUB, encoding="utf-8")
        (bindir / "git").chmod(0o755)
        workdir = tmp / "work"
        workdir.mkdir()
        seed = Path(tempfile.mkdtemp())
        (seed / "0-boot.png").write_bytes(PNG)         # what the branch already holds
        env = dict(os.environ, TOKEN="t", REPOSITORY="o/r", RUN="356",
                   RUNNER_TEMP=str(tmp), TMPDIR=str(workdir), STUB_SEED=str(seed),
                   PUSH_LOG=str(tmp / "pushes.txt"), PUSH_RETRY_SLEEP="0",
                   PATH="%s:%s" % (bindir, os.environ.get("PATH", "")))
        result = subprocess.run(["sh", str(PUBLISH), "--build-log"], cwd=tmp, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        repo = list(workdir.glob("*/repo"))[0]
        self.assertFalse((repo / "runs" / "356" / "0-boot.png").exists(),
                         "the previous run's picture was filed under this run")
        self.assertTrue((repo / "runs" / "356" / "build-tail.txt").exists(),
                        sorted(p.name for p in (repo / "runs" / "356").iterdir()))

    def publish_with_seed(self, run, seed=None, keep=None):
        """Publish --final with a known TMPDIR so the cloned tree can be read."""
        tmp = Path(tempfile.mkdtemp())
        (tmp / "screenshots").mkdir()
        for name in ("0-boot.png", "5-store.png"):
            (tmp / "screenshots" / name).write_bytes(PNG)
        (tmp / "screenshots" / "capture.log").write_text(LOG, encoding="utf-8")
        bindir = tmp / "bin"
        bindir.mkdir()
        (bindir / "git").write_text(STUB, encoding="utf-8")
        (bindir / "git").chmod(0o755)
        workdir = tmp / "work"
        workdir.mkdir()
        env = dict(os.environ, TOKEN="t", REPOSITORY="o/r", RUN=str(run),
                   RUNNER_TEMP=str(tmp), TMPDIR=str(workdir),
                   PUSH_LOG=str(tmp / "pushes.txt"), PUSH_RETRY_SLEEP="0",
                   PATH="%s:%s" % (bindir, os.environ.get("PATH", "")))
        if seed is not None:
            env["STUB_SEED"] = str(seed)
        if keep is not None:
            env["KEEP_RUNS"] = str(keep)
        result = subprocess.run(["sh", str(PUBLISH), "--final"], cwd=tmp, env=env,
                                capture_output=True, text=True)
        repos = list(workdir.glob("*/repo"))
        return result, (repos[0] if repos else None)

    def test_each_run_keeps_its_own_copy_so_the_next_one_cannot_delete_it(self):
        # Run 50216083512 built the image and died at capture; by the time anyone
        # looked, the next run had replaced every file it published. The newest
        # run stays at the top level, and every run also keeps a copy under
        # runs/<run>/.
        result, repo = self.publish_with_seed(7)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIsNotNone(repo)
        self.assertTrue((repo / "runs" / "7" / "0-boot.png").exists(),
                        sorted(p.name for p in repo.iterdir()))
        self.assertTrue((repo / "runs" / "7" / "5-store.png").exists())
        self.assertTrue((repo / "0-boot.png").exists(), "the newest run left the top level")

    def test_old_run_directories_are_dropped_numerically(self):
        # Bounded growth, and bounded by run number rather than by name: run 99
        # must not outlive run 100.
        seed = Path(tempfile.mkdtemp())
        for old in ("8", "99", "100"):
            (seed / "runs" / old).mkdir(parents=True)
            (seed / "runs" / old / "0-boot.png").write_bytes(PNG)
        result, repo = self.publish_with_seed(101, seed=seed, keep=2)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        kept = sorted((p.name for p in (repo / "runs").iterdir()), key=int)
        self.assertEqual(["100", "101"], kept, kept)
