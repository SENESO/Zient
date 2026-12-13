"""Tests for the launcher: Arabic folding, ranking, arithmetic, conversion.

The Arabic part is the reason this exists, so it gets the most attention: the
same word typed four ways has to find the same app, and the result has to say
it reads right to left.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_DIR = ROOT / "mkosi.extra/usr/lib/zient/launcher"
CLI = LAUNCHER_DIR / "zient-launcher"

os.environ.setdefault("ZIENT_LOCALEDIR", str(ROOT / "mkosi.extra/usr/share/locale"))


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


L = load("zientlauncher", LAUNCHER_DIR / "zientlauncher.py")

DESKTOP_FILES = {
    "org.gnome.Calculator.desktop": """[Desktop Entry]
Type=Application
Name=Calculator
Name[ar]=الآلة الحاسبة
Exec=gnome-calculator %U
Icon=org.gnome.Calculator
Keywords=calc;arithmetic;حساب;
""",
    "org.gnome.Nautilus.desktop": """[Desktop Entry]
Type=Application
Name=Files
Name[ar]=الملفات
Exec=nautilus --new-window %U
Keywords=files;manager;ملفات;
""",
    "org.gnome.TextEditor.desktop": """[Desktop Entry]
Type=Application
Name=Text Editor
Name[ar]=محرر النصوص
Exec=gnome-text-editor %U
""",
    "hidden.desktop": """[Desktop Entry]
Type=Application
Name=Hidden Thing
Exec=hidden
NoDisplay=true
""",
}


class Apps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        for name, body in DESKTOP_FILES.items():
            (Path(cls.dir) / name).write_text(body, encoding="utf-8")
        cls.apps = L.load_apps([cls.dir], locale="ar")

    def test_only_launchable_entries_are_loaded(self):
        ids = {app["id"] for app in self.apps}
        self.assertIn("org.gnome.Calculator", ids)
        self.assertNotIn("hidden", ids)

    def test_the_localised_name_is_what_gets_shown(self):
        calc = next(app for app in self.apps if app["id"] == "org.gnome.Calculator")
        self.assertEqual(calc["label"], "الآلة الحاسبة")
        self.assertEqual(calc["name"], "Calculator")

    def test_the_arabic_name_is_found_however_it_is_typed(self):
        for typed in ("الآلة الحاسبة", "الالة الحاسبة", "الآله الحاسبه",
                      "الآلةُ الحاسبة", "الة حاسبة", "الحاسبة"):
            hits = L.search_apps(typed, self.apps)
            self.assertTrue(hits, f"no result for {typed!r}")
            self.assertEqual(hits[0]["id"], "org.gnome.Calculator", typed)

    def test_the_english_name_still_works(self):
        self.assertEqual(L.search_apps("calc", self.apps)[0]["id"], "org.gnome.Calculator")

    def test_a_keyword_finds_the_app(self):
        hits = L.search_apps("ملفات", self.apps)
        self.assertEqual(hits[0]["id"], "org.gnome.Nautilus")

    def test_a_query_that_matches_nothing_returns_nothing(self):
        self.assertEqual(L.search_apps("zzzzz", self.apps), [])

    def test_exact_match_beats_a_prefix(self):
        hits = L.search_apps("محرر النصوص", self.apps)
        self.assertEqual(hits[0]["id"], "org.gnome.TextEditor")


class Arabic(unittest.TestCase):
    def test_hamza_forms_fold_together(self):
        self.assertEqual(L.fold("أحمد"), L.fold("احمد"))
        self.assertEqual(L.fold("إبراهيم"), L.fold("ابراهيم"))
        self.assertEqual(L.fold("آمنة"), L.fold("امنة"))

    def test_ya_and_alef_maqsura_fold_together(self):
        self.assertEqual(L.fold("مصطفى"), L.fold("مصطفي"))

    def test_ta_marbuta_folds_to_ha(self):
        self.assertEqual(L.fold("كلية"), L.fold("كليه"))

    def test_vowel_marks_and_tatweel_are_ignored(self):
        self.assertEqual(L.fold("كِتَاب"), L.fold("كتاب"))
        self.assertEqual(L.fold("كـــتاب"), L.fold("كتاب"))

    def test_arabic_digits_are_digits(self):
        self.assertEqual(L.fold("١٢٣"), "123")
        self.assertEqual(L.evaluate("١٢+٣"), 15.0)

    def test_direction_follows_the_first_strong_character(self):
        self.assertEqual(L.base_direction("الآلة الحاسبة"), "rtl")
        self.assertEqual(L.base_direction("Calculator"), "ltr")
        self.assertEqual(L.base_direction("123"), "ltr")
        self.assertEqual(L.base_direction("Notes ملاحظات"), "ltr")


class Arithmetic(unittest.TestCase):
    def test_the_ordinary_cases(self):
        self.assertEqual(L.evaluate("2+2*3"), 8.0)
        self.assertEqual(L.evaluate("(3+4)/2"), 3.5)
        self.assertEqual(L.evaluate("2^10"), 1024.0)
        self.assertEqual(L.evaluate("100-25"), 75.0)
        self.assertEqual(L.evaluate("1,000+500"), 1500.0)

    def test_functions(self):
        self.assertEqual(L.evaluate("sqrt(16)"), 4.0)
        self.assertEqual(L.evaluate("abs(-3)"), 3.0)

    def test_things_that_are_not_arithmetic(self):
        for text in ("hello", "2+", "7/0", "google.com", "firefox"):
            self.assertIsNone(L.evaluate(text), text)

    def test_nothing_is_evaluated_that_is_not_a_number_and_an_operator(self):
        self.assertIsNone(L.evaluate("__import__('os').system('id')"))
        self.assertIsNone(L.evaluate("open('/etc/passwd')"))


class Units(unittest.TestCase):
    def test_length(self):
        result = L.convert_units("12 km to miles")
        self.assertAlmostEqual(result["value"], 7.456454, places=4)

    def test_temperature(self):
        self.assertAlmostEqual(L.convert_units("72 f to c")["value"], 22.2222, places=3)
        self.assertAlmostEqual(L.convert_units("0 c to f")["value"], 32.0, places=3)

    def test_data(self):
        self.assertAlmostEqual(L.convert_units("1.5 gb to mb")["value"], 1500.0)

    def test_arabic_connector(self):
        self.assertAlmostEqual(L.convert_units("5 km إلى mi")["value"], 3.106855, places=4)

    def test_units_of_different_families_are_refused(self):
        self.assertIsNone(L.convert_units("5 km to kg"))

    def test_nonsense_is_refused(self):
        self.assertIsNone(L.convert_units("5 bananas to miles"))


class Currency(unittest.TestCase):
    RATES = {"date": "2026-12-13", "rates": {"EUR": 1.0, "USD": 1.08, "EGP": 53.2, "GBP": 0.84}}

    def test_a_conversion_with_rates(self):
        result = L.convert_currency("100 usd to egp", self.RATES)
        self.assertAlmostEqual(result["value"], 100 / 1.08 * 53.2, places=2)
        self.assertIn("2026-12-13", result["line"])

    def test_signs_are_understood(self):
        self.assertIsNotNone(L.convert_currency("$100 to EGP", self.RATES))

    def test_no_rates_says_what_to_run(self):
        result = L.convert_currency("100 usd to egp", None)
        self.assertIn("rates update", result["line"])
        self.assertTrue(result["stale"])

    def test_old_rates_are_flagged(self):
        old = {"date": "2020-01-01", "rates": self.RATES["rates"]}
        self.assertTrue(L.convert_currency("1 usd to eur", old)["stale"])


class OneQuery(unittest.TestCase):
    def test_a_query_can_answer_several_things_at_once(self):
        results = L.query("2+2", apps=[], roots=[], rates=None)
        self.assertEqual(results[0]["kind"], "math")

    def test_a_conversion_comes_back_as_a_conversion(self):
        results = L.query("10 km to m", apps=[], roots=[], rates=None)
        self.assertEqual(results[0]["kind"], "unit")

    def test_an_empty_query_shows_nothing(self):
        self.assertEqual(L.query("   ", apps=[], roots=[]), [])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for name, body in DESKTOP_FILES.items():
            (Path(self.dir) / name).write_text(body, encoding="utf-8")

    def run_cli(self, *args, **env_extra):
        env = dict(os.environ)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["ZIENT_APP_DIRS"] = self.dir
        env["ZIENT_RATES"] = str(Path(self.dir) / "rates.json")
        env.update(env_extra)
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=env)

    def test_an_arabic_query_prints_the_arabic_name(self):
        result = self.run_cli("query", "الالة الحاسبة")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("الآلة الحاسبة", result.stdout)

    def test_arithmetic_is_printed(self):
        self.assertIn("8", self.run_cli("query", "2+2*3").stdout)

    def test_nothing_found_exits_one(self):
        result = self.run_cli("query", "zzzzzz")
        self.assertEqual(result.returncode, 1)

    def test_rates_show_without_a_file_explains_itself(self):
        result = self.run_cli("rates", "show")
        self.assertEqual(result.returncode, 1)
        self.assertIn("rates update", result.stdout)

    def test_rates_update_prints_the_fetch_it_would_do(self):
        result = self.run_cli("rates", "update", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("api.frankfurter.app", result.stdout)

    def test_the_window_says_what_to_use_without_a_display(self):
        result = self.run_cli("view", "test")
        self.assertEqual(result.returncode, 2)
        self.assertIn("zient-launcher query", result.stderr)


if __name__ == "__main__":
    unittest.main()
