#!/usr/bin/env python3
"""Tests for zient-wine-run that need nothing but this file and Python.

The launcher is the part a person meets first, so the decisions it makes are
tested here without Wine: which runtime, which command, and what it refuses.
Running a real program is the smoke test's job, on a machine that has one.
"""

import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAUNCHER = HERE / "zient-wine-run"

spec = importlib.util.spec_from_loader("zient_wine_run", importlib.machinery.SourceFileLoader("zient_wine_run", str(LAUNCHER)))
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def pe_file(path: Path, machine=0x8664, subsystem=2, library=False) -> Path:
    """A file with a real PE header and nothing else, which is all the launcher reads."""
    dos = bytearray(0x40)
    dos[0:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 0x40)
    coff = bytearray(24)
    coff[0:4] = b"PE\0\0"
    struct.pack_into("<H", coff, 4, machine)
    struct.pack_into("<H", coff, 6, 3)
    struct.pack_into("<H", coff, 18, 0x2000 if library else 0x0022)
    optional = bytearray(70)
    struct.pack_into("<H", optional, 0, 0x20B if machine in (0x8664, 0xAA64) else 0x10B)
    struct.pack_into("<H", optional, 68, subsystem)
    path.write_bytes(bytes(dos) + bytes(coff) + bytes(optional))
    return path


class Identify(unittest.TestCase):
    def test_64_bit_gui_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = launcher.pe_info(pe_file(Path(tmp) / "app.exe"))
        self.assertEqual(info["machine"], "x86_64")
        self.assertEqual(info["bits"], 64)
        self.assertEqual(info["subsystem"], "windows")
        self.assertFalse(info["library"])

    def test_32_bit_console_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = launcher.pe_info(pe_file(Path(tmp) / "tool.exe", machine=0x014C, subsystem=3))
        self.assertEqual(info["bits"], 32)
        self.assertEqual(info["subsystem"], "console")

    def test_a_library_is_not_a_program(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = launcher.pe_info(pe_file(Path(tmp) / "thing.dll", library=True))
        self.assertTrue(info["library"])

    def test_something_that_is_not_a_windows_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.txt"
            path.write_text("hello\n")
            self.assertIsNone(launcher.pe_info(path))


class Decide(unittest.TestCase):
    def test_a_windowed_program_goes_through_wine_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "game.exe")
            decision = launcher.plan(path, force_install=False)
        self.assertEqual(decision["kind"], "program")
        self.assertEqual(decision["runtime"], "wine")
        self.assertEqual(decision["command"][:3], ["zient-wine", "start", "/unix"])

    def test_a_console_program_runs_directly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "tool.exe", subsystem=3)
            decision = launcher.plan(path, force_install=False)
        self.assertEqual(decision["command"][0], "zient-wine")
        self.assertNotIn("start", decision["command"])

    def test_a_setup_named_program_is_an_installer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "SetupApp.exe")
            decision = launcher.plan(path, force_install=False)
        self.assertEqual(decision["kind"], "installer")

    def test_an_msi_is_installed_by_windows_installer(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "package.msi"
            path.write_bytes(b"\xd0\xcf\x11\xe0")
            decision = launcher.plan(path, force_install=False)
        self.assertEqual(decision["command"][:3], ["zient-wine", "msiexec", "/i"])

    def test_a_batch_file_goes_through_cmd(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.bat"
            path.write_text("echo hi\n")
            decision = launcher.plan(path, force_install=False)
        self.assertEqual(decision["command"][:3], ["zient-wine", "cmd", "/c"])

    def test_a_library_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "core.dll", library=True)
            with self.assertRaises(ValueError):
                launcher.plan(path, force_install=False)

    def test_a_file_with_no_pe_header_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "thing.exe"
            path.write_bytes(b"not a program")
            with self.assertRaises(ValueError):
                launcher.plan(path, force_install=False)


class DryRun(unittest.TestCase):
    def run_launcher(self, *args, env=None):
        return subprocess.run([sys.executable, str(LAUNCHER), *args],
                              capture_output=True, text=True, env=env)

    def test_dry_run_says_what_it_would_do_and_runs_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "app.exe")
            done = self.run_launcher("--dry-run", str(path))
        self.assertEqual(done.returncode, 0, done.stderr)
        decision = json.loads(done.stdout)
        self.assertEqual(decision["runtime"], "wine")
        self.assertTrue(decision["prefix"].endswith("prefixes/default"))
        self.assertNotIn("info", decision)

    def test_a_missing_file_is_code_2(self):
        done = self.run_launcher("--dry-run", "/nonexistent/thing.exe")
        self.assertEqual(done.returncode, 2)
        self.assertIn("ZIENT-WINE-2", done.stderr)

    def test_the_prefix_can_be_pointed_elsewhere(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "app.exe")
            env = {**os.environ, "ZIENT_WINE_PREFIX": str(Path(tmp) / "p")}
            done = self.run_launcher("--dry-run", str(path), env=env)
        self.assertEqual(json.loads(done.stdout)["prefix"], str(Path(tmp) / "p"))


class Prefix(unittest.TestCase):
    def test_an_existing_prefix_is_not_rebuilt(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp)
            (prefix / "system.reg").write_text("")
            calls = []
            ok = launcher.ensure_prefix(prefix, runner=lambda *a, **k: calls.append(a) or None)
            self.assertTrue(ok)
            self.assertEqual(calls, [])

    def test_a_missing_prefix_is_created_with_the_directory_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "new"
            seen = {}

            class Done:
                returncode = 0

            def runner(argv, env=None):
                seen["argv"] = argv
                seen["dir_exists"] = prefix.is_dir()
                seen["env"] = env
                return Done()

            self.assertTrue(launcher.ensure_prefix(prefix, runner=runner))
            self.assertTrue(seen["dir_exists"], "the directory must exist before wineboot is asked")
            self.assertEqual(seen["argv"], ["zient-wine", "wineboot", "--init", "--quiet"])
            self.assertEqual(seen["env"]["WINEPREFIX"], str(prefix))


if __name__ == "__main__":
    unittest.main(verbosity=2)
