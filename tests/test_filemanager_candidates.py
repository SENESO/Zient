"""The candidate ranking is arithmetic, so the test does the arithmetic.

The counts in the ranking are recomputed from the matrix. A hand-written number
that drifts from the table is exactly the kind of quiet error that decides a fork
on a false premise.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "filemanager-candidates.md"
CHECKLIST = ROOT / "docs" / "filemanager-spec.md"

CANDIDATES = ["Nemo", "Thunar", "Dolphin", "PCManFM-Qt", "Caja"]
MARKS = {"O", "T", "P", "R", "X"}
ROW = re.compile(
    r"^\| (\d+) \| ([^|]+) \| ([A-Z]) \| ([A-Z]) \| ([A-Z]) \| ([A-Z]) \| ([A-Z]) \|$"
)


def matrix():
    rows = {}
    for line in SPEC.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if m:
            rows[int(m.group(1))] = dict(zip(CANDIDATES, m.groups()[2:]))
    return rows


class TheRanking(unittest.TestCase):
    def test_every_checklist_row_is_scored(self):
        numbers = [int(n) for n in re.findall(r"^\| (\d+) \|", CHECKLIST.read_text(encoding="utf-8"), re.M)]
        self.assertEqual(sorted(matrix()), sorted(numbers))

    def test_marks_are_from_the_vocabulary(self):
        for number, row in matrix().items():
            for candidate, mark in row.items():
                self.assertIn(mark, MARKS, "row %d, %s: %r" % (number, candidate, mark))

    def test_stated_counts_match_the_matrix(self):
        text = SPEC.read_text(encoding="utf-8")
        for candidate in CANDIDATES:
            marks = [row[candidate] for row in matrix().values()]
            stated = re.search(
                r"^\| %s \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$" % re.escape(candidate), text, re.M
            )
            self.assertIsNotNone(stated, "no counts row for %s" % candidate)
            self.assertEqual(int(stated.group(1)), marks.count("O") + marks.count("T"),
                             "%s: stated free rows differ from the matrix" % candidate)
            self.assertEqual(int(stated.group(2)), marks.count("P"), "%s: patches" % candidate)
            self.assertEqual(int(stated.group(3)), marks.count("R"), "%s: real work" % candidate)
            self.assertEqual(int(stated.group(4)), marks.count("X"), "%s: impossible" % candidate)

    def test_cloud_is_impossible_for_everyone(self):
        self.assertEqual(set(matrix()[27].values()), {"X"})

    def test_it_corrects_the_single_toolbar_premise(self):
        self.assertIn("single toolbar is not something Nemo already has",
                      SPEC.read_text(encoding="utf-8"))

    def test_the_ranking_names_a_first_choice(self):
        text = SPEC.read_text(encoding="utf-8")
        self.assertIn("1. **Nemo.**", text)
