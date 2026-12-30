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


def tiny_proton_archive(path: Path, version: str) -> bytes:
    """A Proton tarball small enough to keep in a test: one file called proton."""
    import io
    import tarfile
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        data = b"#!/bin/sh\necho proton\n"
        info = tarfile.TarInfo(f"{version}/proton")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    path.write_bytes(buffer.getvalue())
    return buffer.getvalue()


class Runtime(unittest.TestCase):
    def test_wine_is_the_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "app.exe")
            self.assertEqual(launcher.choose_runtime(path, None, None), "wine")

    def test_an_entry_that_says_proton_gets_proton(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "game.exe")
            entry = {"runtime": {"engine": "proton", "version": "GE-Proton11-20"}}
            self.assertEqual(launcher.choose_runtime(path, entry, None), "proton")

    def test_the_flag_wins_over_the_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pe_file(Path(tmp) / "game.exe")
            entry = {"runtime": {"engine": "proton"}}
            self.assertEqual(launcher.choose_runtime(path, entry, "wine"), "wine")

    def test_an_unnamed_application_shares_and_a_named_one_does_not(self):
        # A program nobody named belongs in the shared Windows, which is what a
        # person expects after installing something. A program that was given a
        # name gets its own, so its settings and its breakage stay its own.
        self.assertEqual(launcher.prefix_for("wine", ""), launcher.DEFAULT_PREFIX)
        own = launcher.prefix_for("wine", "Notepad Plus")
        self.assertEqual(own.parent.name, "wine")
        self.assertEqual(own.name, "Notepad-Plus")
        self.assertNotEqual(own, launcher.DEFAULT_PREFIX)

    def test_a_game_gets_its_own_prefix(self):
        game = launcher.prefix_for("proton", "Half-Life 2")
        self.assertEqual(game.parent.name, "proton")
        self.assertEqual(game.name, "Half-Life-2")

    def test_a_program_is_remembered_in_the_prefix_it_was_installed_into(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = root / "programs.json"
            exe = pe_file(root / "tool.exe")
            prefix = root / "prefixes" / "wine" / "tool"
            self.assertIsNone(launcher.recorded_prefix(exe, registry))
            launcher.record_program(exe, prefix, registry)
            self.assertEqual(launcher.recorded_prefix(exe, registry), prefix)
            self.assertEqual(json.loads(registry.read_text())[str(exe.resolve())], str(prefix))

    def test_a_named_application_is_planned_into_its_own_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = pe_file(root / "tool.exe")
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data")}
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", "--as", "My Tool", str(path)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            decision = json.loads(done.stdout)
            self.assertEqual(decision["runtime"], "wine")
            self.assertIn("prefixes/wine/My-Tool", decision["prefix"])

    def test_a_recorded_program_is_planned_back_into_its_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = pe_file(root / "tool.exe")
            data = root / "data"
            env = {**os.environ, "XDG_DATA_HOME": str(data)}
            registry = data / "zient" / "wine" / "programs.json"
            launcher.record_program(path, root / "prefixes" / "wine" / "tool", registry)
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", str(path)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("prefixes/wine/tool", json.loads(done.stdout)["prefix"])


class Compatibility(unittest.TestCase):
    """The database decides the runtime, and only for the file it was made for."""

    def _database(self, root: Path, exe: Path, engine: str, sha: str | None = None) -> Path:
        import hashlib
        digest = sha or hashlib.sha256(exe.read_bytes()).hexdigest()
        directory = root / "compat"
        (directory / "entries").mkdir(parents=True)
        entry = {
            "id": f"exe:{digest}",
            "name": "A program",
            "runtime": {"engine": engine, "version": "11.0"},
            "rating": "works",
            "runs": [],
            "source": {"type": "vendor", "url": "", "sha256": digest},
        }
        (directory / "entries" / f"exe-{digest[:12]}.json").write_text(json.dumps(entry))
        return directory

    def test_an_entry_is_found_by_the_program_s_own_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "game.exe")
            directory = self._database(root, exe, "proton")
            entry = launcher.compat_entry(exe, directory)
            self.assertIsNotNone(entry)
            self.assertEqual(launcher.choose_runtime(exe, entry, None), "proton")

    def test_an_entry_for_a_different_file_is_not_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "game.exe")
            directory = self._database(root, exe, "proton", sha="c" * 64)
            self.assertIsNone(launcher.compat_entry(exe, directory))
            self.assertEqual(launcher.choose_runtime(exe, None, None), "wine")

    def test_no_database_means_wine(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "app.exe")
            self.assertIsNone(launcher.compat_entry(exe, root / "nowhere"))
            self.assertEqual(launcher.choose_runtime(exe, None, None), "wine")

    def test_a_game_tested_on_another_proton_says_so(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "game.exe")
            directory = self._database(root, exe, "proton")
            path = directory / "entries" / ("exe-" + launcher.file_sha256(exe)[:12] + ".json")
            entry = json.loads(path.read_text())
            entry["runtime"]["version"] = "GE-Proton10-1"
            path.write_text(json.dumps(entry))
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data"), "ZIENT_COMPAT_DIR": str(directory)}
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", str(exe)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            decision = json.loads(done.stdout)
            self.assertEqual(decision["drift"]["tested_on"], "GE-Proton10-1")
            self.assertEqual(decision["drift"]["running"], launcher.pins()["proton_version"])

    def test_a_game_tested_on_the_pinned_proton_has_no_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "game.exe")
            directory = self._database(root, exe, "proton")
            path = directory / "entries" / ("exe-" + launcher.file_sha256(exe)[:12] + ".json")
            entry = json.loads(path.read_text())
            entry["runtime"]["version"] = launcher.pins()["proton_version"]
            path.write_text(json.dumps(entry))
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data"), "ZIENT_COMPAT_DIR": str(directory)}
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", str(exe)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertNotIn("drift", json.loads(done.stdout))

    def test_a_planned_run_says_which_entry_decided(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = pe_file(root / "game.exe")
            directory = self._database(root, exe, "proton")
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data"), "ZIENT_COMPAT_DIR": str(directory)}
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", str(exe)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            decision = json.loads(done.stdout)
            self.assertEqual(decision["runtime"], "proton")
            self.assertEqual(decision["compat"]["rating"], "works")


class Proton(unittest.TestCase):
    def test_pins_without_a_size_refuse_rather_than_download_blind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launcher.PROTON_HOME = root / "proton"
            said = []
            called = []
            result = launcher.ensure_proton(
                {"proton_version": "GE-Test-6",
                 "proton_url": "https://example.invalid/p.tar.gz",
                 "proton_sha512": "0" * 128},
                fetch=lambda *a, **k: called.append(1) or True,
                say=lambda message, **k: said.append(message))
            self.assertIsNone(result)
            self.assertEqual(called, [], "it downloaded without knowing whether the disk could hold it")
            self.assertTrue(any("proton_bytes" in message for message in said), said)

    def test_the_shipped_pins_carry_the_size_the_preflight_needs(self):
        # The launcher reads this file on a real system, and the preflight refuses
        # without it, so a pin change that drops it would break every game.
        shipped = json.loads((LAUNCHER.parent.parent / "proton" / "version.json").read_text())
        self.assertIn("proton_bytes", shipped)
        self.assertGreater(int(shipped["proton_bytes"]), 0)

    def test_a_disk_that_cannot_hold_it_says_so_before_downloading(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            launcher.PROTON_HOME = root / "proton"
            pin = {"proton_version": "GE-Test-5",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": "0" * 128,
                   "proton_bytes": 10 ** 15}
            called = []
            result = launcher.ensure_proton(
                pin, fetch=lambda *a, **k: called.append(1) or True, say=lambda *a, **k: None)
            self.assertIsNone(result)
            self.assertEqual(called, [], "it downloaded although there was no room")

    def test_room_is_judged_against_the_size_asked_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(launcher.has_room(Path(tmp), 0))
            self.assertFalse(launcher.has_room(Path(tmp), 10 ** 18))

    def test_the_first_download_shows_a_window_when_there_is_a_desktop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = tiny_proton_archive(root / "src.tar.gz", "GE-Test-3")
            import hashlib
            pin = {"proton_version": "GE-Test-3",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": hashlib.sha512(data).hexdigest(),
                   "proton_bytes": len(data)}
            launcher.PROTON_HOME = root / "proton"
            bin_dir = root / "bin"
            bin_dir.mkdir()
            seen = root / "percentages.txt"
            fake = bin_dir / "zenity"
            fake.write_text(f"#!/bin/sh\ncat > {seen}\n")
            fake.chmod(0o755)
            env = {"DISPLAY": ":0", "PATH": f"{bin_dir}:{os.environ['PATH']}"}
            old = {k: os.environ.get(k) for k in env}
            os.environ.update(env)
            try:
                def fetch(url, dest, say, progress=None):
                    dest.write_bytes(data)
                    if progress:
                        progress(40)
                        progress(100)
                    return True
                result = launcher.ensure_proton(pin, fetch=fetch, say=lambda *a, **k: None)
            finally:
                for k, v in old.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            self.assertIsNotNone(result)
            self.assertEqual(seen.read_text().split(), ["40", "100"])

    def test_without_a_desktop_nothing_tries_to_draw(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = tiny_proton_archive(root / "src.tar.gz", "GE-Test-4")
            import hashlib
            pin = {"proton_version": "GE-Test-4",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": hashlib.sha512(data).hexdigest(),
                   "proton_bytes": len(data)}
            launcher.PROTON_HOME = root / "proton"
            old = {k: os.environ.pop(k, None) for k in ("DISPLAY", "WAYLAND_DISPLAY")}
            try:
                self.assertIsNone(launcher.desktop_progress("t", "x"))
            finally:
                for k, v in old.items():
                    if v is not None:
                        os.environ[k] = v

    def test_a_matching_download_is_unpacked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "src.tar.gz"
            data = tiny_proton_archive(archive, "GE-Test-1")
            import hashlib
            pin = {"proton_version": "GE-Test-1",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": hashlib.sha512(data).hexdigest(),
                   "proton_bytes": len(data)}
            launcher.PROTON_HOME = root / "proton"
            result = launcher.ensure_proton(pin, fetch=lambda url, dest, say, progress=None: (dest.write_bytes(data) or True), say=lambda *a, **k: None)
            self.assertIsNotNone(result)
            self.assertTrue((result / "proton").is_file())

    def test_an_archive_whose_root_is_not_the_pinned_name_is_still_unpacked(self):
        # GE-Proton11-20-x86_64.tar.gz unpacks to GE-Proton11-20-x86_64/, not to
        # the pinned GE-Proton11-20. The first real game launch - run 1 of
        # umu-game-proof - fetched and verified the 599 MB download and then
        # refused it here, so the test that only ever built an archive named
        # after the pin could not have caught it.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = tiny_proton_archive(root / "src.tar.gz", "GE-Test-8-x86_64")
            import hashlib
            pin = {"proton_version": "GE-Test-8",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": hashlib.sha512(data).hexdigest(),
                   "proton_bytes": len(data)}
            launcher.PROTON_HOME = root / "proton"
            result = launcher.ensure_proton(pin, fetch=lambda url, dest, say, progress=None: (dest.write_bytes(data) or True), say=lambda *a, **k: None)
            self.assertIsNotNone(result)
            self.assertEqual(result, launcher.PROTON_HOME / "GE-Test-8")
            self.assertTrue((result / "proton").is_file())
            # One directory, named after the pin, and no staging left behind.
            self.assertEqual(sorted(entry.name for entry in launcher.PROTON_HOME.iterdir()), ["GE-Test-8"])

    def test_a_download_that_does_not_match_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = tiny_proton_archive(root / "src.tar.gz", "GE-Test-2")
            pin = {"proton_version": "GE-Test-2",
                   "proton_url": "https://example.invalid/p.tar.gz",
                   "proton_sha512": "0" * 128,
                   "proton_bytes": len(data)}
            launcher.PROTON_HOME = root / "proton"
            result = launcher.ensure_proton(pin, fetch=lambda url, dest, say, progress=None: (dest.write_bytes(data) or True), say=lambda *a, **k: None)
            self.assertIsNone(result)
            self.assertFalse((root / "proton" / "GE-Test-2").exists())

    def test_dry_run_plans_a_game_through_umu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = pe_file(root / "game.exe")
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data")}
            done = subprocess.run([sys.executable, str(LAUNCHER), "--dry-run", "--proton", str(path)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 0, done.stderr)
            decision = json.loads(done.stdout)
            self.assertEqual(decision["runtime"], "proton")
            self.assertEqual(decision["command"][0], "umu-run")
            self.assertTrue(decision["proton"].endswith(launcher.pins()["proton_version"]))
            self.assertIn("prefixes/proton", decision["prefix"])

    def test_a_game_without_the_runtime_says_which_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = pe_file(root / "game.exe")
            env = {**os.environ, "XDG_DATA_HOME": str(root / "data"), "PATH": str(root / "empty")}
            (root / "empty").mkdir()
            done = subprocess.run([sys.executable, str(LAUNCHER), "--proton", str(path)],
                                  capture_output=True, text=True, env=env)
            self.assertEqual(done.returncode, 6, done.stderr)
            self.assertIn("ZIENT-WINE-6", done.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
