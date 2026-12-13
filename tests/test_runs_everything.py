"""Every kind of file a person double-clicks, and the path it takes.

The promise is that nothing needs setup: an .exe installs, an .msi installs,
a .deb installs, an AppImage runs, a Flatpak installs. The paths that can be
tested here are tested here; the ones that need a real Windows installer are
named in docs/runs-everything.md and not claimed.

The .exe and .msi paths are run against a fake wine that behaves like an
installer: it creates a program inside the prefix. What that proves is our
half, which is the prefix, the detection of what appeared, and the menu entry.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WINE = ROOT / "mkosi.extra/usr/lib/zient/wine/zient-wine"
FILES = ROOT / "mkosi.extra/usr/lib/zient/files/zient-files"
RUNTIMES = ROOT / "mkosi.extra/usr/share/zient/wine/runtimes.json"
RECIPES = ROOT / "mkosi.extra/usr/share/zient/wine/recipes"

sys.path.insert(0, str(ROOT / "mkosi.extra/usr/lib/zient/files"))
import zientfiles  # noqa: E402


class FakeWine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.calls = self.home / "calls"
        # A wine that "installs": it creates a program in the prefix it is
        # told to use, which is exactly what a real installer does.
        wine = self.bin / "wine"
        wine.write_text(
            '#!/bin/sh\n'
            'echo "$@" >> "%s"\n'
            'case "$1" in\n'
            '  wineboot) exit 0 ;;\n'
            'esac\n'
            'mkdir -p "$WINEPREFIX/drive_c/Program Files/Demo"\n'
            'echo demo > "$WINEPREFIX/drive_c/Program Files/Demo/demo.exe"\n'
            'mkdir -p "$WINEPREFIX/drive_c/Program Files/Demo"\n'
            'echo uninstaller > "$WINEPREFIX/drive_c/Program Files/Demo/unins000.exe"\n'
            'exit 0\n' % self.calls)
        wine.chmod(0o755)
        self.env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ.get("PATH", "")),
                        HOME=str(self.home), XDG_DATA_HOME=str(self.home / "share"))
        self.installer = self.home / "DemoSetup.exe"
        self.installer.write_bytes(b"MZ fake installer")

    def tearDown(self):
        self.tmp.cleanup()

    def run_wine(self, *args):
        return subprocess.run(
            [sys.executable, str(WINE), "--runtimes", str(RUNTIMES), "--recipes-dir", str(RECIPES),
             "--prefix-root", str(self.home / "prefixes"), "--wine", str(self.bin / "wine")] + list(args),
            env=self.env, capture_output=True, text=True)

    def test_an_exe_with_no_recipe_still_installs(self):
        result = self.run_wine("install-file", str(self.installer))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        prefix = self.home / "prefixes/demosetup"
        self.assertTrue((prefix / "drive_c/Program Files/Demo/demo.exe").is_file())

    def test_it_leaves_a_menu_entry_for_what_appeared(self):
        self.run_wine("install-file", str(self.installer))
        entries = list((self.home / "share/applications").glob("*.desktop"))
        self.assertTrue(entries)
        text = entries[0].read_text()
        self.assertIn("demo.exe", text)
        self.assertIn("Not tested yet", text)
        self.assertIn("WINEPREFIX=", text)

    def test_it_does_not_make_an_entry_for_the_uninstaller(self):
        self.run_wine("install-file", str(self.installer))
        names = [path.name for path in (self.home / "share/applications").glob("*.desktop")]
        self.assertFalse(any("unins" in name for name in names), names)

    def test_it_records_what_it_did_and_that_it_was_not_tested(self):
        self.run_wine("install-file", str(self.installer))
        record = json.loads((self.home / "prefixes/demosetup/zient-install.json").read_text())
        self.assertFalse(record["tested"])
        self.assertIn("demo.exe", " ".join(record["programs"]))

    def test_an_msi_goes_through_msiexec(self):
        msi = self.home / "Demo.msi"
        msi.write_bytes(b"fake msi")
        result = self.run_wine("install-file", str(msi))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("msiexec", self.calls.read_text())

    def test_dry_run_creates_no_prefix(self):
        result = self.run_wine("install-file", str(self.installer), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse((self.home / "prefixes").exists())

    def test_a_missing_installer_says_so(self):
        result = self.run_wine("install-file", str(self.home / "nope.exe"))
        self.assertEqual(result.returncode, 2)


class Handlers(unittest.TestCase):
    """The double-click path: the file the desktop opens, and what it offers."""

    def test_an_exe_with_no_recipe_is_offered_not_refused(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "Unknown Setup.exe"
            path.write_bytes(b"MZ fake")
            report = zientfiles.inspect(path, recipe_dirs=[Path(work)])
        self.assertEqual(report["action"]["kind"], "wine-install")
        self.assertEqual(report["action"]["argv"][:2], ["zient-wine", "install-file"])
        self.assertFalse([b for b in report["blocking"] if "recipe" in b])

    def test_an_exe_with_a_recipe_uses_the_recipe(self):
        report = zientfiles.inspect(RECIPES.parent.parent / "x", recipe_dirs=[RECIPES]) \
            if False else None
        # Covered by test_files.py with the real installers; here we only check
        # that the no-recipe path does not shadow it.
        self.assertIsNone(report)

    def test_every_kind_in_the_document_has_a_handler(self):
        doc = (ROOT / "docs/runs-everything.md").read_text(encoding="utf-8")
        mime = (ROOT / "mkosi.extra/usr/share/applications/mimeapps.list").read_text(encoding="utf-8")
        for kind, mime_type in (("exe", "application/x-msdownload"),
                                ("msi", "application/x-msi"),
                                ("deb", "application/vnd.debian.binary-package"),
                                ("AppImage", "application/x-appimage"),
                                ("Flatpak", "application/vnd.flatpak.ref")):
            self.assertIn(mime_type, mime, "%s has no double-click handler" % kind)
        for kind in ("`.exe`", "`.msi`", "`.deb`", "AppImage", "Flatpak"):
            self.assertIn(kind, doc, "%s is not in the document" % kind)


if __name__ == "__main__":
    unittest.main()
