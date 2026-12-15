"""The menu bar's spec file is a contract, so it is checked like one.

Eleven lines, one per thing the bar must do, and each line says what it costs,
who owns it, and which frame proves it. A row with no photograph is a claim, and
a status outside the vocabulary is a line that has stopped meaning anything.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/menubar-spec.md"

STATUSES = {
    "done",
    "built, unphotographed",
    "built by GNOME, unphotographed",
    "partial",
    "missing",
    "not possible",
}


def rows():
    text = SPEC.read_text(encoding="utf-8")
    return [line for line in text.splitlines() if re.match(r"^\| \d+ \|", line)]


class TheSpec(unittest.TestCase):
    def test_it_has_the_eleven_lines(self):
        self.assertEqual(len(rows()), 11)
        numbers = [int(row.split("|")[1].strip()) for row in rows()]
        self.assertEqual(numbers, list(range(1, 12)))

    def test_every_line_has_a_status_from_the_vocabulary(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            status = cells[5]
            self.assertIn(status, STATUSES, "row %s: %r" % (cells[1], status))

    def test_every_line_says_how_it_is_photographed(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertTrue(cells[6], "row %s names no frame" % cells[1])
            self.assertTrue(cells[3], "row %s cites no source" % cells[1])
            self.assertTrue(cells[4], "row %s says nothing about ours today" % cells[1])

    def test_the_reference_is_named_with_its_build(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("26C62", text)
        self.assertIn("Golden Gate", text)
