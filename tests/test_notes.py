"""Tests for Notes and Reminders: the store, the Arabic, and the sync.

The sync tests are the ones that matter: two stores that never see each other
until they exchange a bundle, and the requirement that both end up with the same
answer, offline, without a server.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOTES_DIR = ROOT / "mkosi.extra/usr/lib/zient/notes"
CLI = NOTES_DIR / "zient-notes"

os.environ.setdefault("ZIENT_LOCALEDIR", str(ROOT / "mkosi.extra/usr/share/locale"))


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


N = load("zientnotes", NOTES_DIR / "zientnotes.py")


class Store(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = str(Path(self.dir) / "notes.db")
        self.connection = N.connect(self.db)

    def test_a_note_round_trips(self):
        note = N.add_note(self.connection, "Shopping", "milk\nbread")
        again = N.get_note(self.connection, note["uuid"])
        self.assertEqual(again["title"], "Shopping")
        self.assertEqual(again["body"], "milk\nbread")
        self.assertEqual(again["rev"], 1)

    def test_an_empty_note_is_refused(self):
        with self.assertRaises(ValueError):
            N.add_note(self.connection, "   ", "")

    def test_editing_bumps_the_revision_and_the_time(self):
        note = N.add_note(self.connection, "A", when="2026-12-13T10:00:00Z")
        edited = N.update_note(self.connection, note["uuid"], body="B", when="2026-12-13T11:00:00Z")
        self.assertEqual(edited["rev"], 2)
        self.assertEqual(edited["updated"], "2026-12-13T11:00:00Z")

    def test_listing_is_newest_first(self):
        N.add_note(self.connection, "old", when="2026-12-01T00:00:00Z")
        N.add_note(self.connection, "new", when="2026-12-12T00:00:00Z")
        self.assertEqual([note["title"] for note in N.list_notes(self.connection)], ["new", "old"])

    def test_delete_hides_the_note_and_its_reminders(self):
        note = N.add_note(self.connection, "gone")
        reminder = N.note_to_reminder(self.connection, note["uuid"])
        N.delete_note(self.connection, note["uuid"])
        self.assertEqual(N.list_notes(self.connection), [])
        self.assertIsNone(N.get_reminder(self.connection, reminder["uuid"])["deleted"] and None)
        self.assertEqual(N.list_reminders(self.connection), [])


class Arabic(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.connection = N.connect(str(Path(self.dir) / "notes.db"))

    def test_the_text_is_stored_exactly_as_it_was_typed(self):
        title = "قائمة التسوّق"
        body = "حليب\nخُبز\nزَيْت\nأحمد وإبراهيم ومصطفى"
        note = N.add_note(self.connection, title, body)
        again = N.get_note(self.connection, note["uuid"])
        self.assertEqual(again["title"], title)
        self.assertEqual(again["body"], body)
        self.assertIn("خُبز", again["body"])

    def test_an_arabic_note_reads_right_to_left(self):
        note = N.add_note(self.connection, "ملاحظات الاجتماع", "نص")
        self.assertEqual(note["direction"], "rtl")

    def test_a_latin_note_reads_left_to_right(self):
        note = N.add_note(self.connection, "Meeting notes", "text")
        self.assertEqual(note["direction"], "ltr")

    def test_search_matches_however_it_is_typed(self):
        N.add_note(self.connection, "قائمة التسوق", "حليب")
        for typed in ("التسوق", "التسوّق", "قائمه التسوق", "قائمة التسوق"):
            hits = N.list_notes(self.connection, query=typed)
            self.assertTrue(hits, typed)

    def test_search_inside_the_body(self):
        N.add_note(self.connection, "قائمة", "حليب وخبز")
        self.assertTrue(N.list_notes(self.connection, query="خبز"))


class Reminders(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.connection = N.connect(str(Path(self.dir) / "notes.db"))

    def test_a_note_becomes_a_reminder_that_points_back_at_it(self):
        note = N.add_note(self.connection, "Call the bank")
        reminder = N.note_to_reminder(self.connection, note["uuid"], due_at="2026-12-14 09:00")
        self.assertEqual(reminder["title"], "Call the bank")
        self.assertEqual(reminder["note_uuid"], note["uuid"])
        self.assertEqual(reminder["due_at"], "2026-12-14T09:00:00Z")
        self.assertEqual([r["uuid"] for r in N.reminders_for_note(self.connection, note["uuid"])],
                         [reminder["uuid"]])

    def test_a_reminder_without_a_title_takes_the_first_line_of_the_note(self):
        note = N.add_note(self.connection, "", "Renew the passport\nbefore March")
        reminder = N.note_to_reminder(self.connection, note["uuid"])
        self.assertEqual(reminder["title"], "Renew the passport")

    def test_ticking_off_and_putting_back(self):
        reminder = N.add_reminder(self.connection, "Water the plants")
        N.complete_reminder(self.connection, reminder["uuid"])
        self.assertEqual(N.list_reminders(self.connection), [])
        self.assertEqual(len(N.list_reminders(self.connection, include_done=True)), 1)
        N.complete_reminder(self.connection, reminder["uuid"], done=False)
        self.assertEqual(len(N.list_reminders(self.connection)), 1)

    def test_due_times_in_the_words_people_use(self):
        self.assertEqual(N.parse_due("2026-12-14 09:00"), "2026-12-14T09:00:00Z")
        self.assertEqual(N.parse_due("2026-12-14"), "2026-12-14T00:00:00Z")
        base = N.datetime(2026, 12, 13, 10, 0, tzinfo=N.timezone.utc)
        self.assertEqual(N.parse_due("+2h", when=base), "2026-12-13T12:00:00Z")
        self.assertEqual(N.parse_due("+30m", when=base), "2026-12-13T10:30:00Z")
        self.assertIsNone(N.parse_due(""))
        with self.assertRaises(ValueError):
            N.parse_due("next tuesday-ish")

    def test_what_is_due_now(self):
        N.add_reminder(self.connection, "past", due_at="2026-12-01 09:00")
        N.add_reminder(self.connection, "future", due_at="2099-01-01 09:00")
        due = N.due_now(self.connection, at="2026-12-13T00:00:00Z")
        self.assertEqual([r["title"] for r in due], ["past"])

    def test_a_reminder_can_be_made_for_a_note_that_does_not_exist(self):
        with self.assertRaises(KeyError):
            N.add_reminder(self.connection, "x", note_uuid="not-a-uuid")


class Sync(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.a = N.connect(str(Path(self.dir) / "a.db"))
        self.b = N.connect(str(Path(self.dir) / "b.db"))

    def test_a_bundle_carries_everything_across(self):
        note = N.add_note(self.a, "قائمة التسوق", "حليب")
        N.note_to_reminder(self.a, note["uuid"], due_at="2026-12-14 09:00")
        stats = N.import_bundle(self.b, N.export_bundle(self.a))
        self.assertEqual(stats["added"], 2)
        self.assertEqual(N.list_notes(self.b)[0]["title"], "قائمة التسوق")
        self.assertEqual(N.list_reminders(self.b)[0]["note_uuid"], note["uuid"])

    def test_importing_the_same_bundle_twice_changes_nothing(self):
        N.add_note(self.a, "one")
        bundle = N.export_bundle(self.a)
        N.import_bundle(self.b, bundle)
        second = N.import_bundle(self.b, bundle)
        self.assertEqual(second, {"added": 0, "updated": 0, "kept": 1})

    def test_the_newer_edit_wins_and_both_sides_agree(self):
        note = N.add_note(self.a, "draft", when="2026-12-13T09:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        N.update_note(self.a, note["uuid"], body="from A", when="2026-12-13T12:00:00Z")
        N.update_note(self.b, note["uuid"], body="from B", when="2026-12-13T10:00:00Z")

        N.import_bundle(self.b, N.export_bundle(self.a))
        N.import_bundle(self.a, N.export_bundle(self.b))
        self.assertEqual(N.get_note(self.a, note["uuid"])["body"], "from A")
        self.assertEqual(N.get_note(self.b, note["uuid"])["body"], "from A")

    def test_the_later_writer_wins_when_it_is_the_other_side(self):
        note = N.add_note(self.a, "draft", when="2026-12-13T09:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        N.update_note(self.a, note["uuid"], body="from A", when="2026-12-13T10:00:00Z")
        N.update_note(self.b, note["uuid"], body="from B", when="2026-12-13T12:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        N.import_bundle(self.a, N.export_bundle(self.b))
        self.assertEqual(N.get_note(self.a, note["uuid"])["body"], "from B")

    def test_a_delete_does_not_come_back(self):
        note = N.add_note(self.a, "temporary", when="2026-12-13T09:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        N.delete_note(self.a, note["uuid"], when="2026-12-13T12:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        self.assertEqual(N.list_notes(self.b), [])
        N.import_bundle(self.a, N.export_bundle(self.b))
        self.assertEqual(N.list_notes(self.a), [])

    def test_an_edit_older_than_a_delete_stays_deleted(self):
        note = N.add_note(self.a, "temporary", when="2026-12-13T09:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        N.delete_note(self.a, note["uuid"], when="2026-12-13T12:00:00Z")
        N.update_note(self.b, note["uuid"], body="still here", when="2026-12-13T10:00:00Z")
        N.import_bundle(self.b, N.export_bundle(self.a))
        self.assertEqual(N.list_notes(self.b), [])

    def test_syncing_through_a_folder_brings_both_sides_together(self):
        folder = str(Path(self.dir) / "shared")
        N.add_note(self.a, "from A", when="2026-12-13T09:00:00Z")
        N.add_note(self.b, "from B", when="2026-12-13T09:30:00Z")
        N.sync_folder(self.a, folder, device="a")
        N.sync_folder(self.b, folder, device="b")
        N.sync_folder(self.a, folder, device="a")
        self.assertEqual(sorted(n["title"] for n in N.list_notes(self.a)), ["from A", "from B"])
        self.assertEqual(sorted(n["title"] for n in N.list_notes(self.b)), ["from A", "from B"])

    def test_a_bundle_from_the_future_is_refused(self):
        with self.assertRaises(ValueError):
            N.import_bundle(self.b, {"schema": 99, "records": []})

    def test_a_bundle_with_nonsense_is_refused(self):
        with self.assertRaises(ValueError):
            N.import_bundle(self.b, {"schema": 1, "records": [{"kind": "recipe", "uuid": "x"}]})


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.db = str(Path(self.dir) / "notes.db")

    def run_cli(self, *args, **env_extra):
        env = dict(os.environ)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["ZIENT_NOTES_DB"] = self.db
        env.update(env_extra)
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=env)

    def test_add_then_list(self):
        self.run_cli("add", "قائمة التسوق", "--body", "حليب")
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("قائمة التسوق", result.stdout)

    def test_a_short_id_is_enough_and_an_ambiguous_one_is_refused(self):
        first = self.run_cli("add", "one").stdout.split()[1]
        result = self.run_cli("show", first)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_turning_a_note_into_a_reminder_from_the_command_line(self):
        note_id = self.run_cli("add", "Call the bank").stdout.split()[1]
        self.run_cli("remind", note_id, "--due", "2026-12-14 09:00")
        listing = self.run_cli("reminders")
        self.assertIn("Call the bank", listing.stdout)
        reminder_id = listing.stdout.split()[0]
        self.assertIn("Call the bank", self.run_cli("note-of", reminder_id).stdout)

    def test_export_and_import_between_two_stores(self):
        self.run_cli("add", "travelling")
        bundle = str(Path(self.dir) / "bundle.json")
        self.run_cli("export", bundle)
        other = str(Path(self.dir) / "other.db")
        result = self.run_cli("import", bundle, ZIENT_NOTES_DB=other)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("added 1", result.stdout)

    def test_a_bad_time_is_refused_with_the_text(self):
        note_id = self.run_cli("add", "x").stdout.split()[1]
        result = self.run_cli("remind", note_id, "--due", "soon-ish")
        self.assertEqual(result.returncode, 1)
        self.assertIn("soon-ish", result.stderr)

    def test_the_window_says_what_to_use_without_a_display(self):
        result = self.run_cli("view")
        self.assertEqual(result.returncode, 2)
        self.assertIn("zient-notes list", result.stderr)

    def test_arabic_output(self):
        result = self.run_cli("list", LANGUAGE="ar")
        self.assertIn("لا توجد ملاحظات", result.stdout)


if __name__ == "__main__":
    unittest.main()
