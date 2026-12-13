"""The store's completeness rules, tested against catalogues built to break them.

tools/store-audit.py is the gate the store's first promise passes through. The
gate itself is not in tests/run.sh, because a thin section is a finding to fix
and not a reason to stop every other test; what is here is proof that each rule
fires when it should and stays quiet when it should.
"""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "tools/store-audit.py"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"


def load_module():
    spec = importlib.util.spec_from_file_location("store_audit", AUDIT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SECTIONS = [{"id": name, "title": name.title(), "title_ar": name} for name in
            ("graphics", "media", "office", "internet", "development", "games",
             "utilities", "education")]


def app(app_id="app", section="graphics", **extra):
    entry = {"id": app_id, "name": app_id.title(), "section": section,
             "summary": "a thing", "install": {"flatpak": "org.example.App"},
             "size_bytes": 1024}
    entry.update(extra)
    return entry


def catalog(apps, floor=1):
    return {"sections": SECTIONS, "apps": apps, "floor": floor}


class Base(unittest.TestCase):
    def setUp(self):
        self.module = load_module()

    def rules(self, apps, **kwargs):
        # One app per section, so the section floor does not drown the rule
        # being tested; the floor has its own tests below.
        kwargs.setdefault("floor", 0)
        return {finding["rule"] for finding in self.module.audit(catalog(apps), **kwargs)}


class Routes(Base):
    def test_an_app_with_a_route_passes(self):
        self.assertEqual(self.rules([app()]), set())

    def test_an_app_with_no_route_and_no_reason_fails(self):
        self.assertIn("has-a-route", self.rules([app(install={})]))

    def test_an_app_with_no_route_but_a_reason_passes(self):
        reason = "Not in Zient's archive, and upstream supports Debian 14 only."
        self.assertEqual(self.rules([app(install={}, blocked=reason)]), set())

    def test_a_block_with_no_usable_reason_fails(self):
        self.assertIn("blocked-says-why", self.rules([app(install={}, blocked="no")]))

    def test_whitespace_is_not_a_block(self):
        # "   " is not a reason, so the app reads as one with no route at all.
        self.assertIn("has-a-route", self.rules([app(install={}, blocked="   ")]))


class Sections(Base):
    def test_a_section_under_the_floor_fails(self):
        findings = self.module.audit(catalog([app(section="education")]), floor=8)
        thin = [f for f in findings if f["rule"] == "section-is-worth-opening"]
        self.assertEqual(len(thin), 8, "every empty section is reported")
        self.assertTrue(any(f["subject"] == "education" for f in thin))

    def test_an_app_in_a_section_that_does_not_exist_fails(self):
        self.assertIn("known-section", self.rules([app(section="crypto")]))


class Honesty(Base):
    def test_a_rating_with_nobody_behind_it_fails(self):
        self.assertIn("no-invented-rating", self.rules([app(rating=4.5)]))

    def test_a_rating_with_a_count_passes(self):
        self.assertEqual(self.rules([app(rating=4.5, rating_count=120)]), set())

    def test_a_missing_size_needs_a_reason_but_only_warns(self):
        findings = self.module.audit(catalog([app(size_bytes=None)]), floor=1)
        sizes = [f for f in findings if f["rule"] == "size-or-reason"]
        self.assertEqual(len(sizes), 1)
        self.assertEqual(sizes[0]["severity"], "warn")
        self.assertEqual(self.rules([app(size_bytes=None,
                                         size_unknown_reason="upstream publishes no download")]), set())

    def test_two_apps_with_one_id_fail(self):
        self.assertIn("unique-id", self.rules([app("same"), app("same")]))


class TheRealCatalogue(unittest.TestCase):
    def setUp(self):
        self.module = load_module()
        self.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_its_structure_holds(self):
        findings = self.module.audit(self.catalog)
        structural = [f for f in findings if f["rule"] != "section-is-worth-opening"]
        self.assertEqual(structural, [], "the catalogue has a structural problem")

    def test_the_thin_sections_are_known_and_reported(self):
        # Not a failure of the suite: a list that has to shrink, kept where a
        # person sees it. When a section is filled, this test is updated with it.
        findings = self.module.audit(self.catalog)
        thin = {f["subject"] for f in findings if f["rule"] == "section-is-worth-opening"}
        self.assertEqual(thin, {"internet", "games", "education"})

    def test_every_section_in_the_catalogue_is_one_of_the_eight(self):
        self.assertEqual(len(self.catalog["sections"]), 8)

    def test_no_app_carries_an_invented_rating(self):
        for entry in self.catalog["apps"]:
            if entry.get("rating") is not None:
                self.assertTrue(entry.get("rating_count"), entry["id"])


if __name__ == "__main__":
    unittest.main()
