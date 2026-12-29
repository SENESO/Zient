#!/usr/bin/env python3
"""Prove the compatibility checker refuses what it says it refuses.

    python3 test_check.py

The database is empty today, and an empty database passes the checker - which is
correct only if the checker would reject a rating that was never run. These
tests are that condition: each one builds a database in a temporary directory
and asserts that check.py exits the way the rules say it must. Without them,
"no rating without a run" is a sentence in a README rather than a property.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE / "check.py"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SHA = "a" * 64
ENTRY_ID = "exe:" + "b" * 64


def a_run(**overrides) -> dict:
    run = {
        "id": "run-1",
        "date": "2026-12-29",
        "result": "pass",
        "checks": ["install", "launch"],
        "command": "zient-wine-run setup.exe",
        "tester": "zient-ci",
        "environment": {
            "zient_commit": "abc1234",
            "wine_version": "11.0",
            "wine_deb_sha256": SHA,
            "session": "wayland",
            "gpu": "none (llvmpipe)",
            "driver": "mesa 26.0",
        },
        "evidence": {"log": "evidence/run-1.log", "screenshot": "evidence/run-1.png"},
    }
    run.update(overrides)
    return run


def an_entry(**overrides) -> dict:
    entry = {
        "schema_version": 1,
        "id": ENTRY_ID,
        "name": "A program",
        "publisher": "Somebody",
        "kind": "program",
        "source": {"type": "vendor", "url": "https://example.invalid/x.exe", "sha256": SHA},
        "runtime": {"engine": "wine", "version": "11.0"},
        "rating": "works",
        "caveats": [],
        "runs": [a_run()],
    }
    entry.update(overrides)
    return entry


class Database:
    """A throwaway compatibility database, built the way the real one is."""

    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "entries").mkdir()
        (self.root / "evidence").mkdir()

    def log(self, name="run-1.log", size=400) -> None:
        (self.root / "evidence" / name).write_bytes(b"zient-wine-run: a run\n" * (size // 25 + 1))

    def screenshot(self, name="run-1.png", size=12 * 1024) -> None:
        (self.root / "evidence" / name).write_bytes(PNG_MAGIC + b"\0" * size)

    def entry(self, entry: dict, name: str | None = None) -> None:
        name = name or "exe-" + entry["id"].split(":")[1][:12] + ".json"
        (self.root / "entries" / name).write_text(json.dumps(entry, indent=2))

    def check(self) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(CHECK), "--root", str(self.root)],
                              capture_output=True, text=True)

    def close(self) -> None:
        self.tmp.cleanup()


class Refuses(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database()
        self.addCleanup(self.db.close)

    def test_a_rating_with_no_run_behind_it(self):
        self.db.entry(an_entry(rating="works", runs=[]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("rating says 'works' but the runs support 'unknown'", done.stderr)

    def test_a_pass_with_no_screenshot(self):
        self.db.log()
        run = a_run()
        run["evidence"] = {"log": "evidence/run-1.log"}
        self.db.entry(an_entry(runs=[run]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("no evidence path", done.stderr)

    def test_a_screenshot_that_is_not_a_png(self):
        self.db.log()
        (self.db.root / "evidence" / "run-1.png").write_bytes(b"not a png" * 2000)
        self.db.entry(an_entry())
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("is not a PNG", done.stderr)

    def test_evidence_that_is_not_there(self):
        self.db.entry(an_entry())
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("does not exist", done.stderr)

    def test_a_rating_measured_on_another_wine_version(self):
        self.db.log()
        self.db.screenshot()
        run = a_run()
        run["environment"]["wine_version"] = "10.0"
        self.db.entry(an_entry(runs=[run]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("must be 'unknown'", done.stderr)

    def test_a_run_with_no_machine_named(self):
        self.db.log()
        self.db.screenshot()
        run = a_run()
        del run["environment"]["gpu"]
        self.db.entry(an_entry(runs=[run]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        # Either the schema catches it or check.py does; both refuse, and which
        # one speaks first depends on whether jsonschema is installed.
        self.assertIn("gpu", done.stderr)

    def test_a_check_outside_the_vocabulary(self):
        self.db.log()
        self.db.screenshot()
        self.db.entry(an_entry(runs=[a_run(checks=["install", "launch", "feels-nice"])]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("are not in schema/checks.json", done.stderr)

    def test_a_pass_without_the_launch_check(self):
        self.db.log()
        self.db.screenshot()
        self.db.entry(an_entry(runs=[a_run(checks=["install"])]))
        done = self.db.check()
        self.assertEqual(done.returncode, 1)
        self.assertIn("must include the 'launch' check", done.stderr)


class Accepts(unittest.TestCase):
    def setUp(self) -> None:
        self.db = Database()
        self.addCleanup(self.db.close)

    def test_an_empty_database(self):
        done = self.db.check()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("an empty database is a valid database", done.stdout)

    def test_a_run_with_everything_it_needs(self):
        self.db.log()
        self.db.screenshot()
        self.db.entry(an_entry())
        done = self.db.check()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("checked 1 entries, no problems", done.stdout)

    def test_caveats_change_the_rating_the_runs_support(self):
        self.db.log()
        self.db.screenshot()
        self.db.entry(an_entry(rating="works-with-caveats",
                               caveats=[{"id": "sound", "text": "sound is choppy", "severity": "minor"}]))
        done = self.db.check()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
