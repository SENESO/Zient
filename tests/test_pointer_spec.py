"""The pointer's spec file is a contract, so it is checked like one.

Twenty-one rows, one per behaviour, each with a status from the shared
vocabulary and a frame that will prove it. The two contracts - menubar and
pointer - use the same words, so a reader can compare them.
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
    def test_it_has_twenty_one_rows(self):
        self.assertEqual(len(rows()), 21)
        numbers = [int(row.split("|")[1].strip()) for row in rows()]
        self.assertEqual(numbers, list(range(1, 22)))

    def test_every_row_has_a_status_from_the_vocabulary(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertIn(cells[3], STATUSES, "row %s: %r" % (cells[1], cells[3]))

    def test_every_row_says_how_it_is_photographed(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertTrue(cells[5], "row %s names no frame" % cells[1])

    def test_the_three_not_possible_rows_explain_themselves(self):
        text = SPEC.read_text(encoding="utf-8")
        for heading in ("**7. The genie.**", "**19. Spring-loaded folders.**",
                        "**21. Click-through.**"):
            self.assertIn(heading, text)
        self.assertIn("Mutter", text)

    def test_it_uses_the_same_vocabulary_as_the_menubar_contract(self):
        self.assertIn("built, unphotographed", MENUBAR.read_text(encoding="utf-8"))
        self.assertIn("built, unphotographed", SPEC.read_text(encoding="utf-8"))
