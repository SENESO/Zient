"""Tests for the file-handler layer.

Real formats, built in the test: a .deb is an ar archive, an .apk is a zip, an
AppImage is an ELF with a marker at offset 8, a .flatpakref is an INI file.
Nothing here needs a desktop, which is the point: the window is a thin skin
over these functions.
"""

import gzip
import importlib.machinery
import importlib.util
import io
import json
import os
import struct
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "mkosi.extra/usr/lib/zient/files/zientfiles.py"
RECIPES = ROOT / "mkosi.extra/usr/share/zient/wine/recipes"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


zf = load_module("zientfiles", MODULE)


def ar_member(name, data):
    header = (
        f"{name:<16}"
        f"{0:<12}"
        f"{0:<6}"
        f"{0:<6}"
        f"{'100644':<8}"
        f"{len(data):<10}"
        "`\n"
    ).encode()
    payload = data + (b"\n" if len(data) % 2 else b"")
    return header + payload


def build_deb(path, control):
    tar_bytes = io.BytesIO()
    with tarfile.open(fileobj=tar_bytes, mode="w:gz") as archive:
        info = tarfile.TarInfo("./control")
        payload = control.encode()
        info.size = len(payload)
        archive.addfile(info, io.BytesIO(payload))
    body = ar_member("debian-binary", b"2.0\n")
    body += ar_member("control.tar.gz", tar_bytes.getvalue())
    body += ar_member("data.tar.gz", b"")
    path.write_bytes(b"!<arch>\n" + body)


def build_apk(path, abis):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00")
        for abi in abis:
            archive.writestr(f"lib/{abi}/libnative.so", b"\x7fELF")


def build_appimage(path, machine=0x3E, marker=b"AI\x02"):
    head = bytearray(b"\x7fELF\x02\x01\x01\x00")
    head += marker + b"\x00" * (8 - len(marker))
    head += struct.pack("<H", 2)  # e_type
    head += struct.pack("<H", machine)
    path.write_bytes(bytes(head) + b"\x00" * 64)


class Deb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_the_control_file(self):
        deb = self.dir / "thing.deb"
        build_deb(
            deb,
            "Package: hello\nVersion: 1.0-1\nArchitecture: all\nMaintainer: Someone <a@b.c>\n"
            "Installed-Size: 42\nDepends: libc6, bash\nDescription: a test package\n second line\n",
        )
        result = zf.inspect(deb, recipe_dirs=(RECIPES,))
        self.assertEqual(result["kind"], "deb")
        self.assertEqual(result["name"], "hello")
        self.assertEqual(result["version"], "1.0-1")
        self.assertEqual(result["blocking"], [])

    def test_wrong_architecture_is_blocked(self):
        deb = self.dir / "arm.deb"
        build_deb(deb, "Package: thing\nVersion: 1\nArchitecture: arm64\nDescription: x\n")
        result = zf.inspect(deb)
        if zf.host_arch() != "arm64":
            self.assertTrue(result["blocking"])
            self.assertIn("arm64", result["blocking"][0])

    def test_missing_dependencies_are_reported_not_blocked(self):
        deb = self.dir / "deps.deb"
        build_deb(deb, "Package: thing\nVersion: 1\nArchitecture: all\nDepends: definitely-not-installed-xyz\nDescription: x\n")
        result = zf.inspect(deb)
        self.assertEqual(result["blocking"], [])
        self.assertEqual(result["missing_dependencies"], ["definitely-not-installed-xyz"])
        self.assertTrue(result["warnings"])

    def test_alternatives_count_as_satisfied(self):
        self.assertEqual(zf.missing_dependencies("a | b", installed={"b"}), [])
        self.assertEqual(zf.missing_dependencies("a | b", installed=set()), ["a | b"])

    def test_a_renamed_deb_is_still_a_deb(self):
        deb = self.dir / "notadeb.bin"
        build_deb(deb, "Package: thing\nVersion: 1\nArchitecture: all\nDescription: x\n")
        self.assertEqual(zf.classify(deb), "deb")


class Apk(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_arm_only_apk_is_refused_with_a_plain_reason(self):
        apk = self.dir / "app.apk"
        build_apk(apk, ["arm64-v8a", "armeabi-v7a"])
        result = zf.inspect(apk)
        if zf.host_arch() == "amd64":
            self.assertTrue(result["blocking"])
            text = " ".join(result["blocking"])
            self.assertIn("arm64-v8a", text)
            self.assertIn("Waydroid", text)

    def test_matching_abi_does_not_complain_about_abi(self):
        apk = self.dir / "app.apk"
        host_abi = {"amd64": "x86_64", "arm64": "arm64-v8a", "i386": "x86"}.get(zf.host_arch(), "x86_64")
        build_apk(apk, [host_abi])
        result = zf.inspect(apk)
        self.assertFalse(any("libraries" in problem for problem in result["blocking"]))

    def test_abis_are_read_from_the_zip(self):
        apk = self.dir / "app.apk"
        build_apk(apk, ["x86_64", "arm64-v8a"])
        result = zf.inspect(apk)
        abis = dict(result["details"])[zf._("abis")]
        self.assertIn("x86_64", abis)
        self.assertIn("arm64-v8a", abis)


class AppImage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_real_appimage_is_recognised(self):
        path = self.dir / "tool.AppImage"
        build_appimage(path)
        result = zf.inspect(path)
        self.assertEqual(result["kind"], "appimage")
        self.assertEqual(result["blocking"], [])

    def test_a_plain_binary_is_not_an_appimage(self):
        path = self.dir / "tool.bin"
        build_appimage(path, marker=b"\x00\x00\x00")
        result = zf.inspect(path)
        self.assertTrue(result["blocking"])

    def test_wrong_architecture_appimage_is_blocked(self):
        path = self.dir / "arm.AppImage"
        build_appimage(path, machine=0xB7)  # aarch64
        result = zf.inspect(path)
        if zf.host_arch() != "arm64":
            self.assertTrue(any("arm64" in problem for problem in result["blocking"]))


class FlatpakRef(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_the_ref(self):
        path = self.dir / "app.flatpakref"
        path.write_text(
            "[Flatpak Ref]\nTitle=Something\nName=org.example.Something\nUrl=https://dl.flathub.org/repo/\nBranch=stable\n"
        )
        result = zf.inspect(path)
        self.assertEqual(result["kind"], "flatpakref")
        self.assertEqual(result["name"], "org.example.Something")
        details = dict(result["details"])
        self.assertIn("flathub", details[zf._("source")])


class Exe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_exe_without_a_recipe_is_offered_through_the_windows_layer(self):
        path = self.dir / "mystery.exe"
        path.write_bytes(b"MZ" + b"\x00" * 64)
        result = zf.inspect(path, recipe_dirs=(RECIPES,))
        self.assertEqual(result["kind"], "exe")
        # Refusing would be a dead end: the promise is that a double click
        # works. So it installs into its own Windows folder, and says it is
        # untested instead of pretending.
        self.assertFalse(result["blocking"])
        self.assertTrue(result["warnings"])
        self.assertEqual(result["action"]["kind"], "wine-install")
        self.assertEqual(result["action"]["argv"][:2], ["zient-wine", "install-file"])

    def test_exe_with_a_recipe_routes_to_the_recipe_engine(self):
        path = self.dir / "installer.exe"
        path.write_bytes(b"MZ" + b"\x00" * 64)
        result = zf.inspect(path, recipe_dirs=(ROOT / "tests/fixtures/recipes",))
        self.assertEqual(result["blocking"], [])
        self.assertEqual(result["action"]["kind"], "recipe")
        self.assertEqual(result["action"]["argv"][:3], ["zient-wine", "install", "test-app"])

    def test_find_recipe_matches_on_the_installer_file_name(self):
        recipe = zf.find_recipe("installer.exe", (ROOT / "tests/fixtures/recipes",))
        self.assertIsNotNone(recipe)
        self.assertEqual(recipe["id"], "test-app")


class Unknown(unittest.TestCase):
    def test_random_file_is_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes.txt"
            path.write_text("just some text")
            result = zf.inspect(path)
            self.assertTrue(result["blocking"])

    def test_missing_file_is_reported(self):
        result = zf.inspect("/nonexistent/file.deb")
        self.assertEqual(result["kind"], "missing")
        self.assertTrue(result["blocking"])

    def test_summary_is_plain_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.apk"
            build_apk(path, ["arm64-v8a"])
            lines = zf.summary_lines(zf.inspect(path))
            self.assertIn("apk", lines)
            self.assertIn("cannot install", lines)


if __name__ == "__main__":
    unittest.main()
