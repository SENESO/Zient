"""The capture's autostart entries are a CI build's, not a release image's.

A window that opens by itself on someone's machine is exactly the kind of bug
that makes a system feel untrustworthy, and it would be our own doing. So the
two entries live outside the image tree, the CI workflow copies them in, and a
release build never sees them. Both halves are asserted here, because a test
that only checked one of them would pass while the other half broke.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMAGE_AUTOSTART = ROOT / "mkosi.extra/etc/xdg/autostart"
CI_AUTOSTART = ROOT / "ci/autostart"
WORKFLOW = ROOT / ".github/workflows/build-image.yml"
OPENER = ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-open"


class TheReleaseImage(unittest.TestCase):
    def test_no_capture_entry_ships_in_the_image(self):
        shipped = sorted(path.name for path in IMAGE_AUTOSTART.glob("*.desktop"))
        self.assertEqual(shipped, ["io.zient.FirstRun.desktop"],
                         "a release image must only autostart the first-run wizard")

    def test_the_opener_does_nothing_without_the_host_marker(self):
        opener = OPENER.read_text(encoding="utf-8")
        self.assertIn("/sys/firmware/qemu_fw_cfg/by_name/opt/zient/capture/raw", opener)
        # Either marker opens the capture; with neither, nothing happens.
        self.assertIn("ZIENT-CAPTURE", opener)
        self.assertIn(
            "/sys/firmware/qemu_fw_cfg/by_name/opt/zient/capture/raw", opener)
        self.assertIn("exit 0", opener)


class TheCaptureImage(unittest.TestCase):
    def test_the_two_entries_exist_for_the_ci_build(self):
        names = sorted(path.name for path in CI_AUTOSTART.glob("*.desktop"))
        self.assertEqual(names, ["io.zient.CaptureFiles.desktop",
                                 "io.zient.CaptureStore.desktop"])

    def test_they_carry_their_delays(self):
        store = (CI_AUTOSTART / "io.zient.CaptureStore.desktop").read_text(encoding="utf-8")
        files = (CI_AUTOSTART / "io.zient.CaptureFiles.desktop").read_text(encoding="utf-8")
        self.assertIn("X-GNOME-Autostart-Delay=20", store)
        self.assertIn("X-GNOME-Autostart-Delay=30", files)
        self.assertIn("zient-capture-open store", store)
        self.assertIn("zient-capture-open files", files)

    def test_the_workflow_installs_them_before_building(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("install -m 0644 ci/autostart/*.desktop mkosi.extra/etc/xdg/autostart/", workflow)
        # Before the build, not after it.
        self.assertLess(workflow.index("ci/autostart/*.desktop"), workflow.index("sudo tools/build-image.sh"))

    def test_the_host_asks_for_a_capture(self):
        self.assertIn("-fw_cfg name=opt/zient/capture,string=1",
                      (ROOT / "tools/run-vm.sh").read_text(encoding="utf-8"))
