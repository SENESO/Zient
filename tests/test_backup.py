"""Tests for the backup screen: the words, the consequences, the one action.

The requirement is that someone who has never heard of a snapshot understands
what they are choosing. So most of these tests are about the sentences, and the
rest are about the sequence that actually points the next start somewhere else.
"""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "mkosi.extra/usr/lib/zient/backup"
CLI = BACKUP_DIR / "zient-backup"

os.environ.setdefault("ZIENT_LOCALEDIR", str(ROOT / "mkosi.extra/usr/share/locale"))


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


B = load("zientbackup", BACKUP_DIR / "zientbackup.py")
NOW = datetime(2026, 12, 13, 12, 0, tzinfo=timezone.utc)


class Words(unittest.TestCase):
    def test_the_clock_reads_like_a_person_says_it(self):
        self.assertIn("9:15", B.clock_words(datetime(2026, 12, 13, 9, 15, tzinfo=timezone.utc), NOW))
        self.assertIn("in the morning", B.clock_words(datetime(2026, 12, 13, 9, 15, tzinfo=timezone.utc), NOW))
        self.assertIn("in the evening", B.clock_words(datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc), NOW))

    def test_today_yesterday_and_older(self):
        today = B.describe("20261213T091500Z-before-upgrade", NOW)
        self.assertIn("today", today["line"])
        yesterday = B.describe("20261212T210000Z-manual", NOW)
        self.assertIn("yesterday", yesterday["line"])
        older = B.describe("20261205T100000Z-auto", NOW)
        self.assertIn("05 December", older["line"])

    def test_the_reason_is_in_plain_words(self):
        self.assertEqual(B.reason_words("before-upgrade"), "before an update")
        self.assertEqual(B.reason_words("manual"), "saved by you")
        self.assertIn("automatically", B.reason_words("auto"))

    def test_a_name_that_is_not_a_checkpoint_is_refused(self):
        with self.assertRaises(ValueError):
            B.parse_id("my-backup")


class Consequences(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.root = Path(self.dir) / "Documents"
        self.root.mkdir()
        self.old = self.root / "before.txt"
        self.new = self.root / "after.txt"
        self.old.write_text("kept as it was")
        self.new.write_text("changed after the checkpoint")
        checkpoint = datetime(2026, 12, 13, 9, 15, tzinfo=timezone.utc).timestamp()
        os.utime(self.old, (checkpoint - 3600, checkpoint - 3600))
        os.utime(self.new, (checkpoint + 3600, checkpoint + 3600))
        self.id = "20261213T091500Z-before-upgrade"

    def test_only_files_changed_after_the_checkpoint_are_counted(self):
        changes = B.changed_since(self.id, roots=[self.dir], now=NOW)
        self.assertEqual(changes["count"], 1)
        self.assertIn("after.txt", changes["examples"][0])

    def test_the_sentences_say_what_is_kept_and_what_is_lost(self):
        lines = B.what_you_lose(self.id, now=NOW, roots=[self.dir], safety_name="the-copy")
        text = "\n".join(lines)
        self.assertIn("Your files are not deleted", text)
        self.assertIn("the-copy", text)
        self.assertIn("1 files", text)
        self.assertIn("Programs you installed after", text)
        self.assertIn("restarts", text)
        self.assertIn("Nothing is changed until you confirm", text)

    def test_the_count_is_honest_about_being_an_estimate(self):
        text = "\n".join(B.what_you_lose(self.id, now=NOW, roots=[self.dir]))
        self.assertIn("file times", text)

    def test_a_quiet_day_says_so(self):
        empty = Path(self.dir) / "Empty"
        empty.mkdir()
        text = "\n".join(B.what_you_lose(self.id, now=NOW, roots=[str(empty)]))
        self.assertIn("Nothing in your folders changed", text)

    def test_the_case_that_matters_going_back_to_this_morning(self):
        """Broke something an hour ago, wants this morning: what do they read?"""
        broken = Path(self.dir) / "Desktop"
        broken.mkdir()
        (broken / "settings.conf").write_text("something I broke")
        os.utime(broken / "settings.conf", (NOW.timestamp() - 1800, NOW.timestamp() - 1800))
        info = B.describe(self.id, NOW)
        self.assertIn("today", info["line"])
        lines = B.what_you_lose(self.id, now=NOW, roots=[self.dir])
        text = "\n".join(lines)
        self.assertIn("today at 9:15", text)
        self.assertIn("settings.conf", text)


class TheAction(unittest.TestCase):
    def test_the_plan_saves_first_then_points_then_restarts(self):
        plan = B.restore_plan("20261213T091500Z-before-upgrade", now=NOW)
        self.assertEqual(len(plan["steps"]), 3)
        self.assertEqual(plan["steps"][0]["argv"][0], "zient-snapshot")
        self.assertEqual(plan["steps"][1]["grubenv"],
                         {"zient_default": "20261213T091500Z-before-upgrade"})
        self.assertEqual(plan["steps"][2]["argv"], ["systemctl", "reboot"])
        self.assertTrue(plan["reboot"])

    def test_the_safety_copy_is_named_after_the_moment(self):
        self.assertEqual(B.safety_name(NOW), "20261213T120000Z-before-restore-safety")

    def test_the_plan_reads_as_steps(self):
        lines = B.plan_lines(B.restore_plan("20261213T091500Z-before-upgrade", now=NOW))
        self.assertIn("Step 1", lines[0])
        self.assertIn("safety copy", lines[0])

    def test_undo_points_back_at_what_you_left(self):
        plan = B.undo_plan(now=NOW)
        self.assertEqual(plan["steps"][0]["grubenv"], {"zient_default": B.safety_name(NOW)})

    def test_the_last_restore_is_remembered(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "last")
            self.assertIsNone(B.last_restore(path))
            B.remember_restore("checkpoint-1", "safety-1", path)
            self.assertEqual(B.last_restore(path), {"snapshot": "checkpoint-1", "safety": "safety-1"})


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.snapshots = Path(self.dir) / "snapshots"
        self.snapshots.mkdir()
        # The list speaks in days relative to now, so the fixture is built from
        # the clock: a name frozen on the day this test was written says
        # "yesterday" the next morning and the suite goes red for no reason.
        # An hour ago, not a fixed hour: a fixed 09:15 is in the future for
        # anyone running the suite just after midnight, and the list then says
        # "1 days ago" for a snapshot that has not happened yet.
        self.newest = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime(
            "%Y%m%dT%H%M%SZ-before-upgrade")
        self.older = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d") + "T210000Z-manual"
        for name in (self.newest, self.older):
            (self.snapshots / name).mkdir()
        self.grub = Path(self.dir) / "grub"
        self.grub.mkdir()
        self.grubenv = self.grub / "grubenv"
        self.grubenv.touch()
        self.bin = Path(self.dir) / "bin"
        self.bin.mkdir()
        (self.bin / "pkexec").write_text('#!/bin/sh\nprog=$1\nshift\nexec "$prog" "$@"\n')
        (self.bin / "pkexec").chmod(0o755)
        (self.bin / "zient-snapshot").write_text(
            '#!/bin/sh\necho "$@" >> "%s/snapshot.log"\n' % self.dir)
        (self.bin / "zient-snapshot").chmod(0o755)
        self.state = Path(self.dir) / "state"

    def env(self, **extra):
        env = dict(os.environ)
        env["PATH"] = "%s:%s" % (self.bin, env["PATH"])
        env["ZIENT_SNAPSHOT_DIR"] = str(self.snapshots)
        env["ZIENT_GRUBENV"] = str(self.grubenv)
        env["ZIENT_BACKUP_STATE"] = str(self.state)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env.update(extra)
        return env

    def run_cli(self, *args, **extra):
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=self.env(**extra))

    def test_list_speaks_plainly(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        # Plain language, whichever day the hour before now lands on.
        self.assertRegex(result.stdout, r"(today|yesterday) at \d{1,2}:\d{2}")
        self.assertIn("before an update", result.stdout)

    def test_list_with_nothing_says_how_to_make_one(self):
        empty = Path(self.dir) / "empty"
        empty.mkdir()
        result = self.run_cli("list", ZIENT_SNAPSHOT_DIR=str(empty))
        self.assertIn("no checkpoints yet", result.stdout)
        self.assertIn("zient-backup save", result.stdout)

    def test_show_prints_the_consequences(self):
        result = self.run_cli("show", self.newest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Your files are not deleted", result.stdout)

    def test_restore_without_yes_changes_nothing(self):
        result = self.run_cli("restore", self.newest)
        self.assertEqual(result.returncode, 3)
        self.assertIn("nothing has changed", result.stdout)
        self.assertEqual(self.grubenv.read_bytes(), b"")
        self.assertFalse(self.state.exists())

    def test_restore_with_yes_points_the_next_start_at_the_checkpoint(self):
        result = self.run_cli("restore", self.newest, "--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        body = self.grubenv.read_text()
        self.assertIn("zient_default=%s" % self.newest, body)
        self.assertEqual(len(self.grubenv.read_bytes()), 1024)
        self.assertIn("before-restore", (Path(self.dir) / "snapshot.log").read_text())
        self.assertIn(self.newest, self.state.read_text())

    def test_restore_never_restarts_on_its_own(self):
        result = self.run_cli("restore", self.newest, "--yes")
        self.assertIn("systemctl reboot", result.stdout)
        self.assertIn("restart the machine", result.stdout)

    def test_undo_goes_back_to_the_safety_copy(self):
        self.run_cli("restore", self.newest, "--yes")
        result = self.run_cli("undo", "--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("before-restore-safety", self.grubenv.read_text())

    def test_undo_without_a_restore_says_so(self):
        result = self.run_cli("undo", "--yes")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no restore to undo", result.stdout)

    def test_a_bad_checkpoint_name_is_refused(self):
        result = self.run_cli("restore", "yesterday-ish", "--yes")
        self.assertEqual(result.returncode, 1)
        self.assertIn("checkpoint name", result.stderr)

    def test_the_window_says_what_to_use_without_a_display(self):
        result = self.run_cli("view")
        self.assertEqual(result.returncode, 2)
        self.assertIn("zient-backup list", result.stderr)

    def test_arabic_output(self):
        result = self.run_cli("list", LANGUAGE="ar")
        self.assertNotIn("today at", result.stdout)


if __name__ == "__main__":
    unittest.main()
