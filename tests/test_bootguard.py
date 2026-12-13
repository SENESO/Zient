"""The boot counter, run for real against a fake root.

What this proves: the counter counts, two failed attempts trigger one rollback,
a good boot clears it, the note says what happened in a sentence a person can
act on, and the rollback is asked for exactly once rather than on every boot.

What it cannot prove: that a machine which hangs before this service runs is
counted at all, and that the snapshot it boots into actually comes up. Both
need hardware; docs/crash-recovery.md says so.
"""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "mkosi.extra/usr/lib/zient/boot/zient-bootguard"


class BootGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        rollback = self.root / "usr/lib/zient/update/zient-rollback"
        rollback.parent.mkdir(parents=True)
        self.calls = self.root / "rollback-calls"
        rollback.write_text('#!/bin/sh\necho "$@" >> "%s"\nexit 0\n' % self.calls)
        rollback.chmod(0o755)
        self.env = dict(os.environ, ZIENT_ROOT=str(self.root))

    def tearDown(self):
        self.tmp.cleanup()

    def run_guard(self, *args):
        return subprocess.run(["python3", str(GUARD)] + list(args), env=self.env,
                              capture_output=True, text=True)

    def state(self):
        return json.loads((self.root / "var/lib/zient/bootguard/state.json").read_text())

    def test_one_failed_boot_does_not_roll_back(self):
        result = self.run_guard("start")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(self.state()["failed"], 1)
        self.assertFalse(self.calls.exists())

    def test_two_failed_boots_roll_back_once(self):
        self.run_guard("start")
        second = self.run_guard("start")
        self.assertEqual(second.returncode, 0)
        self.assertEqual(self.calls.read_text().split(), ["use", "--latest"])
        self.assertEqual(self.state()["last_rollback"] is not None, True)

    def test_the_note_is_plain_and_carries_a_code(self):
        self.run_guard("start")
        self.run_guard("start")
        note = json.loads((self.root / "var/lib/zient/bootguard/rolled-back.json").read_text())
        self.assertEqual(note["code"], "ZIENT-BOOT-2")
        self.assertIn("twice", note["what"])
        self.assertIn("still on the disk", note["lost"])

    def test_a_good_boot_clears_the_count(self):
        self.run_guard("start")
        self.run_guard("ok")
        self.assertEqual(self.state()["failed"], 0)

    def test_a_third_failed_boot_after_a_rollback_rolls_back_again(self):
        self.run_guard("start")
        self.run_guard("start")
        self.run_guard("start")
        self.assertEqual(len(self.calls.read_text().strip().splitlines()), 2)

    def test_a_failed_rollback_is_reported_and_the_count_kept(self):
        (self.root / "usr/lib/zient/update/zient-rollback").write_text("#!/bin/sh\nexit 1\n")
        self.run_guard("start")
        result = self.run_guard("start")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not be started", result.stderr)
        self.assertEqual(self.state()["failed"], 2)

    def test_status_prints_the_note_after_a_rollback(self):
        self.run_guard("start")
        self.run_guard("start")
        result = self.run_guard("status")
        status = json.loads(result.stdout)
        self.assertEqual(status["note"]["code"], "ZIENT-BOOT-2")

    def test_dry_run_changes_nothing(self):
        result = self.run_guard("--dry-run", "start")
        self.assertEqual(result.returncode, 0)
        self.assertIn("boot attempt 1", result.stdout)
        self.assertFalse((self.root / "var/lib/zient/bootguard/state.json").exists())
        self.assertFalse(self.calls.exists())


if __name__ == "__main__":
    unittest.main()
