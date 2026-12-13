"""The three facts the detail page is built on: size, screenshots, rating.

The rule that matters here is the one about what is absent. A size we do not
know says why it is not known; a screenshot we do not have is not drawn; a
rating we cannot cite does not exist. A page that invents any of the three is
worse than a page that says nothing, because the person installs on the
strength of it.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"


class Sizes(unittest.TestCase):
    def setUp(self):
        self.apps = json.loads(CATALOG.read_text(encoding="utf-8"))["apps"]

    def test_every_app_has_a_size_or_a_reason_it_does_not(self):
        for app in self.apps:
            has_size = "size_bytes" in app
            has_reason = "size_unknown_reason" in app
            self.assertTrue(has_size or has_reason, app["id"])
            self.assertFalse(has_size and has_reason, app["id"])

    def test_a_size_is_a_plausible_number(self):
        for app in self.apps:
            size = app.get("size_bytes")
            if size is None:
                continue
            if app.get("size_is_lower_bound"):
                # A metapackage: a few kilobytes that pull in hundreds of
                # megabytes. The page says "at least" rather than pretending.
                self.assertGreater(size, 1_000, app["id"])
                continue
            self.assertGreater(size, 50_000, app["id"])
            self.assertLess(size, 20_000_000_000, app["id"])

    def test_the_only_unknown_size_is_a_flatpak_or_a_blocked_app(self):
        for app in self.apps:
            if "size_unknown_reason" not in app:
                continue
            self.assertTrue("flatpak" in app["install"] or not app["install"], app["id"])

    def test_an_apt_app_gets_its_size_from_the_archive(self):
        for app in self.apps:
            if "apt" in app["install"]:
                self.assertIn("size_bytes", app, app["id"])


class Screenshots(unittest.TestCase):
    def setUp(self):
        self.apps = json.loads(CATALOG.read_text(encoding="utf-8"))["apps"]

    def test_every_screenshot_is_a_real_https_url(self):
        for app in self.apps:
            for shot in app.get("screenshots", []):
                self.assertTrue(shot.startswith("https://"), shot)
                self.assertTrue(shot.endswith((".png", ".jpg", ".jpeg", ".webp")), shot)

    def test_some_apps_have_them(self):
        with_shots = [app for app in self.apps if app.get("screenshots")]
        self.assertGreaterEqual(len(with_shots), 5)


class Versions(unittest.TestCase):
    def test_an_app_without_a_version_is_a_flatpak(self):
        apps = json.loads(CATALOG.read_text(encoding="utf-8"))["apps"]
        for app in apps:
            if "version" in app:
                continue
            self.assertIn("flatpak", app["install"], app["id"])
            self.assertNotIn("apt", app["install"], app["id"])


class Ratings(unittest.TestCase):
    def test_there_is_no_rating_without_a_source(self):
        apps = json.loads(CATALOG.read_text(encoding="utf-8"))["apps"]
        for app in apps:
            for field in ("rating", "rating_count", "stars"):
                self.assertNotIn(field, app,
                                 "%s carries %s with no source to cite" % (app["id"], field))


class Provenance(unittest.TestCase):
    def test_the_catalog_says_when_and_where_it_was_filled(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        self.assertIn("filled", catalog)
        self.assertTrue(catalog["filled"]["sizes_from"])


if __name__ == "__main__":
    unittest.main()
