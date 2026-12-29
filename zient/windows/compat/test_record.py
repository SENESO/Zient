#!/usr/bin/env python3
"""Prove the recording tool writes what the checker accepts, and nothing else.

    python3 test_record.py

record.py is the path a person will take to the database's first entry, so what
matters is that it cannot leave behind something the checker would refuse.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECORD = HERE / "record.py"
CHECK = HERE / "check.py"
SHA = "a" * 64
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * (12 * 1024)


class Recording(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.db = root / "db"
        (self.db / "entries").mkdir(parents=True)
        (self.db / "evidence").mkdir(parents=True)
        self.exe = root / "program.exe"
        self.exe.write_bytes(b"MZ a program for a test\n")
        self.log = root / "run.log"
        self.log.write_bytes(b"zient-wine-run: a run\n" * 30)
        self.shot = root / "shot.png"
        self.shot.write_bytes(PNG)

    def record(self, *extra: str) -> subprocess.CompletedProcess:
        base = [sys.executable, str(RECORD), "--exe", str(self.exe), "--name", "A Program",
                "--result", "pass", "--checks", "install,launch", "--command", "zient-wine-run program.exe",
                "--tester", "zient-ci", "--log", str(self.log), "--screenshot", str(self.shot),
                "--zient-commit", "abc1234", "--wine-version", "11.0", "--wine-deb-sha256", SHA,
                "--session", "wayland", "--gpu", "none (llvmpipe)", "--driver", "mesa llvmpipe",
                "--root", str(self.db)]
        return subprocess.run(base + list(extra), capture_output=True, text=True)

    def check(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(CHECK), "--root", str(self.db)],
                              capture_output=True, text=True)

    def test_a_complete_run_is_written_and_the_checker_accepts_it(self):
        done = self.record()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.check().returncode, 0)
        entries = list((self.db / "entries").glob("*.json"))
        self.assertEqual(len(entries), 1)
        entry = json.loads(entries[0].read_text())
        self.assertEqual(entry["rating"], "works")
        self.assertEqual(entry["runs"][0]["result"], "pass")
        # the evidence was copied in, and the paths in the entry are the copied ones
        for key in ("log", "screenshot"):
            self.assertTrue((self.db / entry["runs"][0]["evidence"][key]).is_file(), key)

    def test_a_pass_without_a_screenshot_writes_nothing(self):
        base = [sys.executable, str(RECORD), "--exe", str(self.exe), "--name", "A Program",
                "--result", "pass", "--checks", "install,launch", "--command", "x",
                "--tester", "t", "--log", str(self.log), "--root", str(self.db)]
        done = subprocess.run(base, capture_output=True, text=True)
        self.assertEqual(done.returncode, 2)
        self.assertIn("needs a screenshot", done.stderr)
        self.assertEqual(list((self.db / "entries").glob("*.json")), [])

    def test_a_run_on_another_runtime_does_not_rewrite_the_entry(self):
        self.assertEqual(self.record().returncode, 0)
        done = self.record("--runtime", "proton")
        self.assertEqual(done.returncode, 2)
        self.assertIn("different engine needs its own entry", done.stderr)

    def test_the_entry_written_cannot_be_refused_by_the_checker(self):
        # A run whose evidence is too small to be a log is refused by the checker
        # inside record.py, and the database is left exactly as it was.
        self.log.write_bytes(b"tiny")
        done = self.record()
        self.assertEqual(done.returncode, 1)
        self.assertIn("refused", done.stderr)
        self.assertEqual(list((self.db / "entries").glob("*.json")), [])


if __name__ == "__main__":
    unittest.main()
