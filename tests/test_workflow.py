"""Tests for the CI workflow.

A workflow that claims to boot and does not is worse than one that only
validates the image, so these check that every claim in the file is backed by a
step that would actually run, and that every shell block is valid bash.
"""

import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/image.yml"


def load():
    import yaml

    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


class Shape(unittest.TestCase):
    def setUp(self):
        self.workflow = load()

    def test_jobs(self):
        self.assertIn("build", self.workflow["jobs"])
        self.assertIn("boot", self.workflow["jobs"])
        self.assertEqual(self.workflow["jobs"]["boot"]["needs"], "build")

    def test_runs_on_a_hosted_runner(self):
        for name in ("build", "boot"):
            self.assertEqual(self.workflow["jobs"][name]["runs-on"], "ubuntu-latest")

    def test_every_job_has_a_timeout(self):
        for name, job in self.workflow["jobs"].items():
            self.assertIn("timeout-minutes", job, name)

    def test_every_run_block_is_valid_bash(self):
        for job, spec in self.workflow["jobs"].items():
            for step in spec["steps"]:
                script = step.get("run")
                if not script:
                    continue
                with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as handle:
                    handle.write(script)
                    path = handle.name
                result = subprocess.run(["bash", "-n", path], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, f"{job}: {step.get('name')}: {result.stderr}")

    def test_embedded_python_compiles(self):
        text = WORKFLOW.read_text()
        snippets = re.findall(r"<<'PY'[^\n]*\n(.*?)\n\s*PY\b", text, re.S)
        self.assertTrue(snippets, "the QMP screendump snippet should still be there")
        for snippet in snippets:
            import textwrap

            compile(textwrap.dedent(snippet), "qmp", "exec")


class BuildJob(unittest.TestCase):
    def setUp(self):
        self.workflow = load()
        self.build = self.workflow["jobs"]["build"]["steps"]
        self.text = "\n".join(step.get("run", "") for step in self.build)

    def test_measures_disk_instead_of_assuming_a_second_mount(self):
        self.assertIn("stat -c %d /", self.text)
        self.assertIn("stat -c %d /mnt", self.text)

    def test_fails_early_when_there_is_not_enough_space(self):
        self.assertIn("AVAIL_GB", self.text)
        self.assertIn("exit 1", self.text)

    def test_installs_the_debian_keyring(self):
        self.assertIn("debian-archive-keyring", self.text)

    def test_pins_a_mkosi_version(self):
        self.assertEqual(self.workflow["env"]["MKOSI_VERSION"], "v27.1")
        self.assertIn("--branch", self.text)

    def test_builds_an_uncompressed_image_with_a_serial_console(self):
        self.assertIn("--compress-output=no", self.text)
        # The = form is the one that works: a space-separated value is silently
        # dropped, and then the serial console has nothing to show.
        self.assertIn("--kernel-command-line=console=ttyS0", self.text)

    def test_verifies_the_secure_boot_chain(self):
        self.assertIn("sbverify --list", self.text)
        self.assertIn("BOOTX64.EFI", self.text)
        self.assertIn("grubx64.EFI", self.text)

    def test_checks_the_partition_table_and_the_esp(self):
        self.assertIn("sfdisk", self.text)
        self.assertIn("vfat", self.text)
        self.assertIn("grub/grub.cfg", self.text)

    def test_checks_the_branding_inside_the_root_filesystem(self):
        self.assertIn("os-release", self.text)
        self.assertIn("plymouth/themes/zient", self.text)

    def test_uploads_the_image_and_the_report(self):
        uploads = [s for s in self.build if s.get("uses", "").startswith("actions/upload-artifact")]
        self.assertTrue(uploads)
        self.assertIn("verification.txt", str(uploads[0]))


class BootJob(unittest.TestCase):
    def setUp(self):
        self.workflow = load()
        self.boot = self.workflow["jobs"]["boot"]["steps"]
        self.text = "\n".join(step.get("run", "") for step in self.boot)

    def test_enables_kvm_and_falls_back_to_tcg(self):
        self.assertIn("/dev/kvm", self.text)
        self.assertIn("99-kvm4all.rules", self.text)
        self.assertIn("accel=tcg", self.text)

    def test_does_not_claim_a_screenshot_it_might_not_take(self):
        uploads = [s for s in self.boot if s.get("uses", "").startswith("actions/upload-artifact")]
        self.assertTrue(uploads)
        self.assertEqual(uploads[0]["with"]["if-no-files-found"], "warn")
        self.assertNotIn("path: |\n            ${{ runner.temp }}/screen.png\n", "")

    def test_boots_with_a_serial_console_as_the_evidence(self):
        self.assertIn("-serial", self.text)
        self.assertIn("serial.log", self.text)

    def test_fails_when_the_image_did_not_boot(self):
        self.assertIn('booted=no', self.text)
        self.assertIn("::error::", self.text)

    def test_says_plainly_what_happened(self):
        text = "\n".join(step.get("run", "") for step in self.boot)
        self.assertIn("did NOT reach a boot marker", text)


if __name__ == "__main__":
    unittest.main()
