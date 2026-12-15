"""The icon contract: the tile, the register, and who draws what."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/icons-spec.md"
STATUSES = {"done", "done, unphotographed", "built, unphotographed", "partial",
            "missing", "costly", "unverified", "not possible"}


def rows():
    return [line for line in SPEC.read_text(encoding="utf-8").splitlines()
            if line.startswith("| ") and line.split("|")[1].strip().isdigit()]


class TheIconSpec(unittest.TestCase):
    def test_it_has_rows_numbered_in_order(self):
        numbers = [int(row.split("|")[1].strip()) for row in rows()]
        self.assertGreaterEqual(len(numbers), 9)
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)))

    def test_every_row_has_a_source_a_state_and_a_frame(self):
        for row in rows():
            cells = [cell.strip() for cell in row.split("|")]
            self.assertIn(cells[5], STATUSES, "row %s: %r" % (cells[1], cells[5]))
            self.assertTrue(cells[3], "row %s cites no source" % cells[1])
            self.assertTrue(cells[4], "row %s says nothing about ours today" % cells[1])
            self.assertTrue(cells[6], "row %s names no frame" % cells[1])

    def test_it_says_who_draws_what(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("Ours to draw", text)
        self.assertIn("never to redraw", text)
        self.assertIn("Neither", text)


if __name__ == "__main__":
    unittest.main()
