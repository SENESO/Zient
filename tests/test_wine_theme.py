"""The colours a Windows program gets, and how they reach its prefix.

Wine themes what it can through HKCU\\Control Panel\\Colors and one light/dark
flag. Those values come from the same tokens as our stylesheet, so a palette
change reaches Windows programs instead of drifting away from them, and they
are written when the prefix is created rather than left to Wine's defaults.
"""

import argparse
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
WINE = ROOT / "mkosi.extra/usr/lib/zient/wine/zient-wine"
BUILD = ROOT / "tools/wine-theme-build.py"
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
THEME = ROOT / "mkosi.extra/usr/share/zient/wine/theme.json"
RUNTIMES = ROOT / "mkosi.extra/usr/share/zient/wine/runtimes.json"

# The Windows 10 set, from a documented table of [Control Panel\Colors] entries.
# The brief calls it 30; ButtonAlternateFace is the extra one, and shipping it
# costs nothing if a program ignores it.
WINDOWS_COLOURS = [
    "ActiveBorder", "ActiveTitle", "AppWorkspace", "Background", "ButtonAlternateFace",
    "ButtonDkShadow", "ButtonFace", "ButtonHilight", "ButtonLight", "ButtonShadow",
    "ButtonText", "GradientActiveTitle", "GradientInactiveTitle", "GrayText", "Hilight",
    "HilightText", "HotTrackingColor", "InactiveBorder", "InactiveTitle",
    "InactiveTitleText", "InfoText", "InfoWindow", "Menu", "MenuBar", "MenuHilight",
    "MenuText", "Scrollbar", "TitleText", "Window", "WindowFrame", "WindowText",
]


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


engine = load_module("zient_wine_theme", WINE)


class TheTokens(unittest.TestCase):
    def setUp(self):
        self.tokens = json.loads(TOKENS.read_text(encoding="utf-8"))

    def test_every_windows_colour_is_mapped(self):
        colours = self.tokens["wine"]["colors"]
        self.assertEqual(sorted(colours), sorted(WINDOWS_COLOURS))

    def test_every_mapping_points_at_a_palette_name_both_modes_define(self):
        for mode in self.tokens["modes"]:
            palette = self.tokens["modes"][mode]
            for windows_name, token in self.tokens["wine"]["colors"].items():
                self.assertIn(token, palette, "%s -> %s missing in %s" % (windows_name, token, mode))

    def test_no_hex_is_written_here(self):
        # The whole point: names, not values. A hex in this block would be a
        # second palette that nobody regenerates.
        for token in self.tokens["wine"]["colors"].values():
            self.assertNotRegex(token, r"^#")


class TheGeneratedFile(unittest.TestCase):
    def test_it_is_up_to_date(self):
        result = subprocess.run([sys.executable, str(BUILD), "--check"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_every_value_is_three_decimal_numbers(self):
        document = json.loads(THEME.read_text(encoding="utf-8"))
        for mode in ("light", "dark"):
            colours = document["modes"][mode]["colors"]
            self.assertEqual(sorted(colours), sorted(WINDOWS_COLOURS))
            for name, value in colours.items():
                parts = value.split(" ")
                self.assertEqual(len(parts), 3, "%s %s: %r" % (mode, name, value))
                for part in parts:
                    self.assertTrue(part.isdigit() and 0 <= int(part) <= 255, "%s %s: %r" % (mode, name, value))

    def test_a_translucent_token_is_flattened_over_the_surface(self):
        # ActiveBorder is border-strong, which is rgba(0,0,0,0.14) in light. Over
        # #FBF9F6 that is 216 214 212, not 0 0 0.
        document = json.loads(THEME.read_text(encoding="utf-8"))
        self.assertEqual(document["modes"]["light"]["colors"]["ActiveBorder"], "216 214 212")

    def test_the_light_dark_flag_follows_the_mode(self):
        document = json.loads(THEME.read_text(encoding="utf-8"))
        self.assertEqual(document["modes"]["light"]["apps_use_light"], 1)
        self.assertEqual(document["modes"]["dark"]["apps_use_light"], 0)


class TheRegistry(unittest.TestCase):
    def theme(self, mode="light"):
        document = json.loads(THEME.read_text(encoding="utf-8"))
        chosen = document["modes"][mode]
        return {"mode": mode, "colors": chosen["colors"], "apps_use_light": chosen["apps_use_light"]}

    def test_it_writes_both_sections(self):
        text = engine.registry_text(self.theme())
        self.assertTrue(text.startswith("REGEDIT4"))
        self.assertIn("[HKEY_CURRENT_USER\\Control Panel\\Colors]", text)
        self.assertIn("[HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize]", text)

    def test_every_colour_is_a_quoted_string(self):
        text = engine.registry_text(self.theme())
        for name in WINDOWS_COLOURS:
            self.assertIn('"%s"="' % name, text)

    def test_the_flag_is_a_dword(self):
        self.assertIn('"AppsUseLightTheme"=dword:00000001', engine.registry_text(self.theme("light")))
        self.assertIn('"AppsUseLightTheme"=dword:00000000', engine.registry_text(self.theme("dark")))

    def test_a_missing_theme_file_is_not_a_crash(self):
        saved = engine.THEME_FILE
        engine.THEME_FILE = "/nonexistent/theme.json"
        try:
            self.assertIsNone(engine.load_theme("light"))
        finally:
            engine.THEME_FILE = saved


class ThePlan(unittest.TestCase):
    def setUp(self):
        # In the image the file is at /usr/share/zient/wine/theme.json; the tests
        # point the engine at the copy in the tree.
        self.saved = engine.THEME_FILE
        engine.THEME_FILE = str(THEME)

    def tearDown(self):
        engine.THEME_FILE = self.saved

    def args(self, **overrides):
        base = dict(wine="/usr/bin/wine", prefix_root=tempfile.gettempdir(), mode="dark")
        base.update(overrides)
        return argparse.Namespace(**base)

    def test_a_wine_install_writes_the_colours_after_the_prefix_exists(self):
        recipe = {"id": "demo", "runtime": "wine", "prefix": "demo", "install": {"exe": "setup.exe"}}
        runtime = {"kind": "wine"}
        steps = engine.build_plan(recipe, runtime, self.args())
        whats = [step["what"] for step in steps]
        self.assertIn("initialise the prefix", whats)
        registry = [i for i, step in enumerate(steps) if step.get("registry")]
        self.assertEqual(len(registry), 1, "the colours are written exactly once")
        self.assertGreater(registry[0], whats.index("initialise the prefix"), "colours before wineboot")
        self.assertEqual(steps[registry[0]]["registry"]["mode"], "dark")

    def test_retheme_dry_run_lists_every_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("alpha", "beta"):
                (Path(tmp) / name).mkdir()
            env = dict(os.environ, ZIENT_WINE_THEME_FILE=str(THEME))
            result = subprocess.run(
                [sys.executable, str(WINE), "--runtimes", str(RUNTIMES),
                 "retheme", "--prefix-root", tmp, "--dry-run"],
                capture_output=True, text=True, env=env,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("alpha", result.stdout)
            self.assertIn("beta", result.stdout)


if __name__ == "__main__":
    unittest.main()
