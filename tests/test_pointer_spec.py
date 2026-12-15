"""The pointer's spec file is a contract, and a living one.

It grows every time a behaviour is found, so the test checks the shape of each
row - a number, a status from the shared vocabulary, an owner, and a frame that
will prove it - and not how many rows there are. A file whose count is asserted
either stops growing or starts lying.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/pointer-spec.md"
MENUBAR = ROOT / "docs/menubar-spec.md"

STATUSES = {
    "done",
    "done by setting",
    "done by setting, unphotographed",
    "done by GNOME's own setting, unphotographed",
    "done by the platform, unphotographed",
    "done by the application, unphotographed",
    "done by the extension, unphotographed",
    "built, unphotographed",
    "partial",
    "missing",
    "unverified",
    "not possible",
    "not possible in GNOME Files",
}


def rows():
    text = SPEC.read_text(encoding="utf-8")
    return [line for line in text.splitlines() if re.match(r"^\| \d+ \|", line)]


class TheSpec(unittest.TestCase):
    def test_it_has_rows_and_they_are_numbered_in_order(self):
        numbers = [int(row.split("|")[1].strip()) for row in rows()]
        self.assertGreaterEqual(len(numbers), 21)
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_every_row_has_a_status_from_the_vocabulary(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertIn(cells[5], STATUSES, "row %s: %r" % (cells[1], cells[5]))

    def test_every_row_names_an_owner_and_a_frame(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertTrue(cells[6], "row %s names no frame" % cells[1])
            self.assertTrue(cells[3], "row %s cites no source" % cells[1])
            self.assertTrue(cells[4], "row %s says nothing about ours today" % cells[1])

    def test_the_not_possible_rows_explain_themselves(self):
        text = SPEC.read_text(encoding="utf-8")
        for heading in ("**7. The genie.**", "**19. Spring-loaded folders.**",
                        "**21. Click-through.**"):
            self.assertIn(heading, text)
        self.assertIn("Mutter", text)

    def test_it_says_it_is_a_living_file(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("living file", text)
        self.assertNotIn("twenty-one rows", text)

    def test_it_uses_the_same_vocabulary_as_the_menubar_contract(self):
        self.assertIn("built, unphotographed", MENUBAR.read_text(encoding="utf-8"))
        self.assertIn("built, unphotographed", SPEC.read_text(encoding="utf-8"))
