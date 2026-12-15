"""The icon bases: a licence on every line, and the unusable ones named."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs/icons-candidates.md"


class TheCandidates(unittest.TestCase):
    def test_it_names_candidates_with_licences(self):
        text = DOC.read_text(encoding="utf-8")
        for name in ("MacTahoe-icon-theme", "WhiteSur-icon-theme",
                     "IconSet-Tahoe-Style-Linux-Mac", "Cupertino-iCons"):
            self.assertIn(name, text)
        for licence in ("GPL-3.0", "MIT", "none declared"):
            self.assertIn(licence, text)

    def test_it_says_the_unlicensed_sets_cannot_ship(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("all rights reserved", text)

    def test_it_names_the_ranking_and_the_trade(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("The ranking", text)
        flat = " ".join(text.split())
        self.assertIn("one or two generations off", flat)


if __name__ == "__main__":
    unittest.main()
