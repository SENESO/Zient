"""The install queue: one at a time, on disk, and honest about progress."""

import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "mkosi.extra/usr/lib/zient/store/zientqueue.py"


def load_module():
    spec = importlib.util.spec_from_file_location("zientqueue", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Base(unittest.TestCase):
    def setUp(self):
        self.module = load_module()
        self.directory = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.directory.name, "queue.json")
        self.queue = self.module.Queue(self.path)

    def tearDown(self):
        self.directory.cleanup()


class ProgressReading(Base):
    def test_it_reads_the_number_the_tool_printed(self):
        self.assertEqual(self.module.parse_percent("Get:12 http://x/y.deb 45%"), 0.45)
        self.assertEqual(self.module.parse_percent("Progress: 100%"), 1.0)

    def test_a_line_with_no_number_is_not_progress(self):
        self.assertIsNone(self.module.parse_percent("Unpacking files (1/9)"))
        self.assertIsNone(self.module.parse_percent(""))
        self.assertIsNone(self.module.parse_percent(None))

    def test_a_number_outside_a_percentage_is_not_progress(self):
        self.assertIsNone(self.module.parse_percent("Installing 12 packages"))
        self.assertIsNone(self.module.parse_percent("200%"))
        # Two numbers on one line: the first one is the one the tool meant.
        self.assertEqual(self.module.parse_percent("100% 200%"), 1.0)

    def test_it_keeps_what_the_tool_said_it_was_doing(self):
        self.assertEqual(self.module.parse_step("Setting up wine (11.0)"), "Setting up wine (11.0)")
        self.assertIsNone(self.module.parse_step(""))


class TheQueueOnDisk(Base):
    def test_a_new_queue_is_empty_and_its_file_is_not_needed(self):
        self.assertEqual(self.queue.entries, [])
        self.assertIsNone(self.queue.next())

    def test_an_entry_survives_a_restart(self):
        added = self.queue.add("photocraft", "PhotoCraft", "flatpak")
        reopened = self.module.Queue(self.path)
        self.assertEqual([entry["id"] for entry in reopened.entries], [added["id"]])
        self.assertEqual(reopened.entries[0]["state"], "waiting")

    def test_the_file_is_replaced_not_written_in_place(self):
        self.queue.add("a", "A", "apt")
        document = json.loads(Path(self.path).read_text(encoding="utf-8"))
        self.assertEqual(document["schema"], 1)
        self.assertEqual(len(document["entries"]), 1)
        self.assertFalse(Path(self.path + ".new").exists())

    def test_a_corrupt_file_does_not_take_the_store_down(self):
        Path(self.path).write_text("{not json", encoding="utf-8")
        self.assertEqual(self.module.Queue(self.path).entries, [])

    def test_an_unknown_state_is_dropped_rather_than_shown(self):
        Path(self.path).write_text(json.dumps({"entries": [
            {"id": "1", "state": "waiting"}, {"id": "2", "state": "exploded"}]}), encoding="utf-8")
        self.assertEqual([entry["id"] for entry in self.module.Queue(self.path).entries], ["1"])


class Running(Base):
    def test_only_one_thing_runs_at_a_time(self):
        first = self.queue.add("a", "A", "apt")
        second = self.queue.add("b", "B", "apt")
        self.assertEqual(self.queue.next()["id"], first["id"])
        self.queue.start(first["id"])
        self.assertEqual(self.queue.next()["id"], second["id"])
        self.assertEqual([entry["id"] for entry in self.queue.running()], [first["id"]])

    def test_progress_never_goes_backwards(self):
        entry = self.queue.add("a", "A", "apt")
        self.queue.start(entry["id"])
        self.queue.progress(entry["id"], 0.6)
        self.queue.progress(entry["id"], 0.1)
        self.assertEqual(self.queue.get(entry["id"])["progress"], 0.6)

    def test_progress_is_clamped_to_the_bar(self):
        entry = self.queue.add("a", "A", "apt")
        self.queue.progress(entry["id"], 4)
        self.assertEqual(self.queue.get(entry["id"])["progress"], 1.0)

    def test_finishing_sets_the_bar_and_the_state(self):
        entry = self.queue.add("a", "A", "apt")
        self.queue.start(entry["id"])
        self.queue.done(entry["id"])
        finished = self.queue.get(entry["id"])
        self.assertEqual(finished["state"], "done")
        self.assertEqual(finished["progress"], 1.0)


class Stopping(Base):
    def test_cancelling_something_that_has_not_started_is_immediate(self):
        entry = self.queue.add("a", "A", "apt")
        self.assertEqual(self.queue.cancel(entry["id"])["state"], "cancelled")
        self.assertIsNone(self.queue.next())

    def test_cancelling_something_running_waits_for_the_step_to_finish(self):
        # dpkg mid-write cannot be killed without breaking the machine.
        entry = self.queue.add("a", "A", "apt")
        self.queue.start(entry["id"])
        self.queue.cancel(entry["id"])
        stopped = self.queue.get(entry["id"])
        self.assertEqual(stopped["state"], "running")
        self.assertTrue(self.queue.cancelled(entry["id"]))


class Failing(Base):
    def test_a_failure_keeps_its_reason_and_stays_in_the_queue(self):
        entry = self.queue.add("a", "A", "apt")
        self.queue.start(entry["id"])
        self.queue.fail(entry["id"], "no space left on device")
        failed = self.queue.get(entry["id"])
        self.assertEqual(failed["state"], "failed")
        self.assertIn("no space", failed["error"])
        self.assertEqual(len(self.queue.entries), 1)

    def test_retrying_adds_a_new_entry_and_keeps_the_old_one(self):
        entry = self.queue.add("a", "A", "apt")
        self.queue.start(entry["id"])
        self.queue.fail(entry["id"], "network")
        retried = self.queue.retry(entry["id"])
        self.assertNotEqual(retried["id"], entry["id"])
        self.assertEqual(retried["state"], "waiting")
        self.assertEqual(len(self.queue.entries), 2)
        self.assertEqual(self.queue.get(entry["id"])["state"], "failed")


class TheSummary(Base):
    def test_it_counts_every_state(self):
        a = self.queue.add("a", "A", "apt")
        b = self.queue.add("b", "B", "apt")
        self.queue.start(a["id"])
        self.queue.fail(a["id"], "no")
        self.queue.cancel(b["id"])
        counts = self.queue.summary()
        self.assertEqual(counts["failed"], 1)
        self.assertEqual(counts["cancelled"], 1)
        self.assertEqual(counts["waiting"], 0)

    def test_clearing_finished_leaves_the_rest(self):
        a = self.queue.add("a", "A", "apt")
        b = self.queue.add("b", "B", "apt")
        self.queue.start(a["id"])
        self.queue.done(a["id"])
        self.assertEqual(self.queue.clear_finished(), 1)
        self.assertEqual([entry["id"] for entry in self.queue.entries], [b["id"]])
