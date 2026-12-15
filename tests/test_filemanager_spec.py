"""The file manager's checklist is a contract: shape checked, count not.

It grows as rows are found, so the test checks that every row has a number, a
status from the shared vocabulary, and a frame that will prove it - and that the
file says plainly what io.zient.Files is today, because a checklist that implies
a file manager already exists is the kind of thing that gets promised to a
customer.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/filemanager-spec.md"

STATUSES = {
    "done",
    "built, unphotographed",
    "partial",
    "missing",
    "costly",
    "unverified",
    "not possible",
}


def rows():
    text = SPEC.read_text(encoding="utf-8")
    return [line for line in text.splitlines() if re.match(r"^\| \d+ \|", line)]


class TheChecklist(unittest.TestCase):
    def test_rows_are_numbered_in_order(self):
        numbers = [int(row.split("|")[1].strip()) for row in rows()]
        self.assertGreaterEqual(len(numbers), 20)
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_every_row_has_a_status_and_a_frame(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertIn(cells[5], STATUSES, "row %s: %r" % (cells[1], cells[5]))
            self.assertTrue(cells[6], "row %s names no frame" % cells[1])
            self.assertTrue(cells[3], "row %s cites no source" % cells[1])
            self.assertTrue(cells[4], "row %s says nothing about ours today" % cells[1])

    def test_it_says_what_exists_today(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("not a file manager", text)
        self.assertIn("stub", text)

    def test_the_costly_rows_say_what_they_cost(self):
        text = SPEC.read_text(encoding="utf-8")
        for heading in ("**11. Tags.**", "**14. Search.**", "**26. Network locations.**"):
            self.assertIn(heading, text)
        self.assertIn("**27. Cloud locations.**", text)

    def test_nautilus_stays_until_every_row_is_green(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("Nautilus stays the default", text)
