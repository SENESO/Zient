"""The trash: what a person who deleted a file an hour ago actually needs.

The audit found restoring a deleted file was the worst number in the product,
because the only route was a snapshot rollback. The trash is the right answer
for anything recent, and it is three steps here exactly as it is on Windows and
macOS: open the trash, right-click, restore.

These tests run against a real directory laid out the way the freedesktop spec
says, because the thing that breaks is always the .trashinfo file.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "mkosi.extra/usr/lib/zient/backup"
CLI = BACKUP_DIR / "zient-backup"

sys.path.insert(0, str(BACKUP_DIR))
import zientbackup as backup  # noqa: E402


class Trash(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.trash = self.home / "Trash"
        (self.trash / "files").mkdir(parents=True)
        (self.trash / "info").mkdir()
        self.env = dict(os.environ, ZIENT_TRASH=str(self.trash), HOME=str(self.home))

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, name, original, when="2026-12-13T10:00:00", content="hello"):
        stored = self.trash / "files" / name
        stored.write_text(content)
        (self.trash / "info" / ("%s.trashinfo" % name)).write_text(
            "[Trash Info]\nPath=%s\nDeletionDate=%s\n" % (original, when))
        return stored

    def test_lists_what_was_deleted_and_where_it_came_from(self):
        self.add("report.txt", "%s/report.txt" % self.home)
        entries = backup.trash_entries(self.trash)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["original"], "%s/report.txt" % self.home)
        self.assertTrue(entries[0]["present"])

    def test_newest_first(self):
        self.add("old.txt", "/tmp/old.txt", "2026-12-01T09:00:00")
        self.add("new.txt", "/tmp/new.txt", "2026-12-13T09:00:00")
        self.assertEqual([entry["name"] for entry in backup.trash_entries(self.trash)],
                         ["new.txt", "old.txt"])

    def test_restoring_puts_it_back_where_it_was(self):
        self.add("report.txt", "%s/work/report.txt" % self.home)
        target = backup.restore_from_trash("report.txt", self.trash)
        self.assertEqual(target, self.home / "work/report.txt")
        self.assertEqual(target.read_text(), "hello")
        self.assertFalse((self.trash / "info" / "report.txt.trashinfo").exists())
        self.assertFalse((self.trash / "files" / "report.txt").exists())

    def test_restoring_creates_the_folder_it_came_from(self):
        self.add("deep.txt", "%s/a/b/c/deep.txt" % self.home)
        target = backup.restore_from_trash("deep.txt", self.trash)
        self.assertTrue(target.is_file())

    def test_it_refuses_to_overwrite_something_that_came_back(self):
        self.add("report.txt", "%s/report.txt" % self.home)
        (self.home / "report.txt").write_text("newer")
        with self.assertRaises(FileExistsError):
            backup.restore_from_trash("report.txt", self.trash)
        self.assertEqual((self.home / "report.txt").read_text(), "newer")

    def test_a_name_that_is_not_there_says_so(self):
        with self.assertRaises(FileNotFoundError):
            backup.restore_from_trash("nothing.txt", self.trash)

    def test_an_entry_with_no_path_is_refused(self):
        stored = self.trash / "files" / "mystery"
        stored.write_text("x")
        (self.trash / "info" / "mystery.trashinfo").write_text("[Trash Info]\nDeletionDate=x\n")
        with self.assertRaises(ValueError):
            backup.restore_from_trash("mystery", self.trash)

    def test_an_empty_trash_lists_nothing_rather_than_failing(self):
        empty = self.home / "empty-trash"
        self.assertEqual(backup.trash_entries(empty), [])

    def test_dry_run_moves_nothing(self):
        self.add("report.txt", "%s/report.txt" % self.home)
        target = backup.restore_from_trash("report.txt", self.trash, dry_run=True)
        self.assertEqual(target, self.home / "report.txt")
        self.assertFalse(target.exists())
        self.assertTrue((self.trash / "files" / "report.txt").exists())

    def test_the_command_line_says_where_it_went(self):
        self.add("report.txt", "%s/report.txt" % self.home)
        result = subprocess.run([sys.executable, str(CLI), "untrash", "report.txt"],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(self.home / "report.txt"), result.stdout)

    def test_the_command_line_lists_the_trash(self):
        self.add("report.txt", "%s/report.txt" % self.home)
        result = subprocess.run([sys.executable, str(CLI), "trash"],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("report.txt", result.stdout)


if __name__ == "__main__":
    unittest.main()
