"""The two scripts that turn this repo into a running system.

Neither has run. What can be tested here is that they exist, that their shell
syntax is valid, and that every precondition the docs promise is actually
checked in the script rather than only written down: a host missing KVM should
be told in one line, not after a two hour build.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "tools/build-image.sh"
RUN = ROOT / "tools/run-vm.sh"
SHOT = ROOT / "tools/vm-screenshot.sh"
DOC = ROOT / "docs/building.md"


class TheScripts(unittest.TestCase):
    def test_they_are_executable(self):
        for path in (BUILD, RUN, SHOT):
            self.assertTrue(path.is_file(), path)
            self.assertTrue(path.stat().st_mode & 0o111, "%s is not executable" % path)

    @unittest.skipUnless(shutil.which("sh"), "no shell")
    def test_their_syntax_is_valid(self):
        for path in (BUILD, RUN, SHOT):
            result = subprocess.run(["sh", "-n", str(path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, "%s: %s" % (path.name, result.stderr))

    def test_they_say_they_are_untested(self):
        for path in (BUILD, RUN, SHOT):
            self.assertIn("UNTESTED", path.read_text(encoding="utf-8"), path.name)


class ThePreconditions(unittest.TestCase):
    def test_the_build_refuses_without_root(self):
        body = BUILD.read_text(encoding="utf-8")
        self.assertIn('id -u', body)
        self.assertIn("mkosi is not installed", body)
        self.assertIn("MinimumVersion=26", body)
        self.assertIn("60 GB", body)
        self.assertIn("archive.ubuntu.com", body)

    def test_the_vm_refuses_without_kvm_memory_or_firmware(self):
        body = RUN.read_text(encoding="utf-8")
        for needle in ("/dev/kvm", "nestedVirtualization", "MemAvailable", "OVMF", "qemu-system-x86_64"):
            self.assertIn(needle, body, needle)

    def test_the_vm_boots_uefi_with_kvm(self):
        body = RUN.read_text(encoding="utf-8")
        self.assertIn("-enable-kvm", body)
        self.assertIn("if=pflash", body)

    def test_the_docs_carry_the_numbers_and_the_wsl2_note(self):
        body = DOC.read_text(encoding="utf-8")
        for needle in ("٦٠ جيجا", "٤ جيجا", "/dev/kvm", "nestedVirtualization", "vm-screenshot.sh"):
            self.assertIn(needle, body, needle)


if __name__ == "__main__":
    unittest.main()
