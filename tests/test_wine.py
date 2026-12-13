"""Tests for the recipe engine.

The install path is exercised end to end against a fake wine and a fake
winetricks, so the plumbing (prefix creation, overrides, installer arguments,
checksum refusal, the launcher entry) is tested without a real Wine prefix.
"""

import importlib.machinery
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / "mkosi.extra/usr/lib/zient/wine/zient-wine"
RUNTIMES = ROOT / "mkosi.extra/usr/share/zient/wine/runtimes.json"
RECIPES = ROOT / "mkosi.extra/usr/share/zient/wine/recipes"
SCHEMA = ROOT / "mkosi.extra/usr/share/zient/wine/schema/recipe-1.json"
FIXTURES = ROOT / "tests/fixtures/recipes"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


engine = load_module("zient_wine", WINE)


def run(*args, env=None):
    return subprocess.run(
        [sys.executable, str(WINE), "--runtimes", str(RUNTIMES), *args],
        capture_output=True,
        text=True,
        env=env,
    )


class Recipes(unittest.TestCase):
    def test_shipped_recipes_validate_against_the_schema(self):
        import jsonschema

        schema = json.loads(SCHEMA.read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(schema)
        recipes = list(RECIPES.glob("*.json"))
        self.assertGreaterEqual(len(recipes), 3)
        for path in recipes:
            recipe = json.loads(path.read_text())
            errors = sorted(validator.iter_errors(recipe), key=lambda e: list(e.path))
            self.assertEqual(errors, [], f"{path.name}: {[e.message for e in errors]}")
            self.assertEqual(path.stem, recipe["id"], "file name must match the recipe id")

    def test_every_runtime_named_by_a_recipe_exists(self):
        runtimes = json.loads(RUNTIMES.read_text())["runtimes"]
        for path in RECIPES.glob("*.json"):
            recipe = json.loads(path.read_text())
            self.assertIn(recipe["runtime"], runtimes, path.name)

    def test_the_three_kinds_are_covered(self):
        recipes = [json.loads(p.read_text()) for p in RECIPES.glob("*.json")]
        self.assertEqual({"game", "office", "creative"}, {r["kind"] for r in recipes})
        self.assertEqual({"proton", "wine-staging", "neutron"}, {r["runtime"] for r in recipes})


class Commands(unittest.TestCase):
    def test_list(self):
        result = run("list", "--recipes-dir", str(RECIPES))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("game-elden-ring", result.stdout)
        self.assertIn("office-2016", result.stdout)

    def test_list_json(self):
        result = run("list", "--recipes-dir", str(RECIPES), "--json")
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 3)
        self.assertTrue(all("status" in row for row in rows))

    def test_plan_for_a_steam_game(self):
        result = run("plan", "--recipes-dir", str(RECIPES), "game-elden-ring")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("steam -applaunch 1245620", result.stdout)

    def test_plan_refuses_a_runtime_with_no_command(self):
        result = run("plan", "--recipes-dir", str(RECIPES), "adobe-photoshop-2021")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no command", result.stderr)

    def test_draft_recipe_is_refused(self):
        result = run("install", "--recipes-dir", str(RECIPES), "office-2016", "--yes")
        self.assertEqual(result.returncode, 2)
        self.assertIn("refusing", result.stderr)
        self.assertIn("draft", result.stderr)

    def test_validate(self):
        result = run("validate", "--recipes-dir", str(RECIPES))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("INVALID", result.stdout)

    def test_unknown_recipe(self):
        result = run("show", "--recipes-dir", str(RECIPES), "nope")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no recipe called", result.stderr)


class InstallPath(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.bin = self.dir / "bin"
        self.bin.mkdir()
        self.log = self.dir / "calls.log"
        self._write_stub(
            "wine",
            '#!/bin/sh\nif [ "$1" = "--version" ]; then echo "wine-11.0"; exit 0; fi\n'
            'echo "wine $@" >> "$ZIENT_TEST_LOG"\nexit 0\n',
        )
        self._write_stub("winetricks", '#!/bin/sh\necho "winetricks $@" >> "$ZIENT_TEST_LOG"\nexit 0\n')
        self.installer = self.dir / "installer.exe"
        # Byte-for-byte what the fixture recipe has a checksum for.
        self.installer.write_text("zient-test-installer\n")
        self.env = {
            **os.environ,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "ZIENT_TEST_LOG": str(self.log),
            "XDG_DATA_HOME": str(self.dir / "xdg"),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def _write_stub(self, name, body):
        path = self.bin / name
        path.write_text(body)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def run_install(self, *extra):
        return run(
            "install",
            "--recipes-dir",
            str(FIXTURES),
            "--wine",
            str(self.bin / "wine"),
            "--prefix-root",
            str(self.dir / "prefixes"),
            "--source-dir",
            str(self.dir),
            "test-app",
            *extra,
            env=self.env,
        )

    def test_checksum_mismatch_is_refused(self):
        self.installer.write_text("something else entirely\n")
        result = self.run_install("--yes", "--allow-unverified")
        self.assertEqual(result.returncode, 2)
        self.assertIn("checksum mismatch", result.stderr)

    def test_install_runs_the_expected_commands(self):
        result = self.run_install("--yes")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.log.read_text().splitlines()
        self.assertTrue(any("wineboot -u" in call for call in calls), calls)
        self.assertTrue(any("reg add HKCU\\Software\\Wine /v Version /d win10" in call for call in calls), calls)
        self.assertTrue(any("DllOverrides /v testdll /d native,builtin" in call for call in calls), calls)
        self.assertTrue(any("winetricks -q corefonts" in call for call in calls), calls)
        self.assertTrue(any("installer.exe /S" in call for call in calls), calls)
        self.assertTrue(any("HKCU\\Software\\Test" in call for call in calls), calls)
        launcher = self.dir / "xdg/applications/zient-test-app.desktop"
        self.assertTrue(launcher.exists())
        self.assertIn("Exec=zient-wine run test-app", launcher.read_text())

    def test_prefix_is_created_under_the_prefix_root(self):
        self.run_install("--yes")
        self.assertTrue((self.dir / "prefixes/test-app").is_dir())

    def test_plan_does_not_touch_anything(self):
        result = run(
            "plan",
            "--recipes-dir",
            str(FIXTURES),
            "--wine",
            str(self.bin / "wine"),
            "--prefix-root",
            str(self.dir / "prefixes"),
            "--source-dir",
            str(self.dir),
            "test-app",
            env=self.env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.dir / "prefixes").exists())
        self.assertFalse(self.log.exists())


class PurePlan(unittest.TestCase):
    """build_plan is a pure function; test it without a subprocess."""

    def setUp(self):
        self.args = type(
            "Args",
            (),
            {
                "wine": "/usr/bin/wine",
                "prefix_root": "/tmp/prefixes",
                "source_dir": "/tmp",
            },
        )()
        self.runtimes = json.loads(RUNTIMES.read_text())["runtimes"]

    def test_wine_plan_order(self):
        recipe = {
            "id": "x",
            "runtime": "wine-staging",
            "arch": "win64",
            "winver": "win7",
            "dll_overrides": {"a": "native"},
            "install": {"type": "exe", "filename": "i.exe"},
        }
        steps = engine.build_plan(recipe, self.runtimes["wine-staging"], self.args, "/tmp/i.exe")
        whats = [step["what"] for step in steps]
        self.assertTrue(whats[0].startswith("create prefix"))
        self.assertIn("initialise the prefix", whats)
        self.assertEqual(whats[-1], "run the installer i.exe")

    def test_unknown_runtime(self):
        with self.assertRaises(engine.PlanError):
            engine.build_plan({"id": "x", "runtime": "nope"}, {}, self.args)


if __name__ == "__main__":
    unittest.main()
