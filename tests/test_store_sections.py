"""The store's shape: eight sections, and a search that works in both languages.

The catalogue used to carry 26 free-text categories, which is a description of
what an app does rather than a place to browse. The sections are fixed, every
app belongs to exactly one, and search matches the words a person types, in
Arabic or English, folded so that a missing diacritic is not a failed search.
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE_DIR = ROOT / "mkosi.extra/usr/lib/zient/store"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
CLI = STORE_DIR / "zient-store"

sys.path.insert(0, str(STORE_DIR))
import zientstore as store  # noqa: E402

SECTIONS = ["graphics", "media", "office", "internet", "development", "games",
            "utilities", "education"]


class Sections(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_every_app_has_one_of_the_eight_sections(self):
        for app in self.catalog["apps"]:
            self.assertIn(app.get("section"), SECTIONS, app["id"])

    def test_the_counts_add_up(self):
        counts = sum(section["count"] for section in store.sections(self.catalog))
        self.assertEqual(counts, len(self.catalog["apps"]))

    def test_every_section_has_a_name_in_both_languages(self):
        for section in store.sections(self.catalog):
            self.assertTrue(section["title"])
            self.assertTrue(section["title_ar"])

    def test_a_section_lists_only_its_own_apps(self):
        for app in store.in_section(self.catalog, "graphics"):
            self.assertEqual(app["section"], "graphics")

    def test_the_command_line_prints_the_sections(self):
        result = subprocess.run([sys.executable, str(CLI), "--catalog", str(CATALOG),
                                 "sections"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        for section in SECTIONS:
            self.assertIn(section, result.stdout)


class Search(unittest.TestCase):
    def setUp(self):
        self.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    def ids(self, term):
        return {app["id"] for app in store.search(self.catalog, term)}

    def test_english_words_find_it(self):
        self.assertIn("photocraft", self.ids("image editor"))

    def test_arabic_words_find_it(self):
        self.assertIn("photocraft", self.ids("محرر صور"))

    def test_a_missing_diacritic_is_not_a_failed_search(self):
        self.assertEqual(self.ids("محرر"), self.ids("محرّر"))

    def test_every_word_has_to_match(self):
        self.assertIn("photocraft", self.ids("photo layers"))
        self.assertNotIn("photocraft", self.ids("photo spreadsheet"))

    def test_the_name_alone_is_enough(self):
        self.assertIn("vlc", self.ids("vlc"))

    def test_an_empty_query_matches_nothing(self):
        self.assertEqual(self.ids(""), set())

    def test_a_query_with_no_answer_is_empty_not_an_error(self):
        self.assertEqual(self.ids("zzzznothing"), set())

    def test_keywords_carry_the_words_from_the_old_categories(self):
        for app in self.catalog["apps"]:
            self.assertTrue(app.get("keywords"), app["id"])


if __name__ == "__main__":
    unittest.main()
