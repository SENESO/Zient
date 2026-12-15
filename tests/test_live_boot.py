"""The live medium: what the ISO is made of, and what it boots.

Every failure this file guards against was a real one, in this order:
  * the ISO was never built at all, so "the installer" was a set of YAML files
  * mkosi built its own initrd after the live postinstall had built the one
    with the live-boot script in it, so the medium booted a kernel with no
    root to mount
  * casper panicked at three seconds because `modprobe -b overlay` fails when
    overlayfs is not in the initrd (launchpad 2055021)

None of these are visible from the Calamares configuration, which is why they
are checked here: the medium is its own piece of the product.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "mkosi.profiles/live"
INSTALLER_LIVE = ROOT / "installer/live"
ISO = ROOT / "iso"


def read(path):
    return Path(path).read_text(encoding="utf-8")


class TheLiveProfile(unittest.TestCase):
    def setUp(self):
        self.text = read(LIVE / "mkosi.conf")

    def test_it_builds_a_directory_and_not_a_disk_image(self):
        self.assertIn("Format=directory", self.text)
        self.assertIn("Bootable=no", self.text)

    def test_it_carries_the_installer_the_live_files_and_the_update_units(self):
        self.assertIn("ExtraTrees=../../installer/calamares:/", self.text)
        self.assertIn("ExtraTrees=../../installer/live:/", self.text)
        self.assertIn("ExtraTrees=../../repo/units:/", self.text)

    def test_it_installs_calamares(self):
        self.assertIn("calamares", self.text)

    def test_the_postinstall_runs_inside_the_image(self):
        # mkosi decides by file name: mkosi.postinst runs on the build host with
        # the image at $BUILDROOT, mkosi.postinst.chroot runs with the image as
        # the root. The live script writes /etc/casper.conf and rebuilds the
        # initrd, so it has to be the second kind.
        self.assertTrue((LIVE / "mkosi.postinst.chroot").is_file())
        self.assertFalse((LIVE / "mkosi.postinst").exists())


class TheLiveBoot(unittest.TestCase):
    def test_the_initramfs_hook_and_script_exist_and_are_executable(self):
        for path in (INSTALLER_LIVE / "usr/share/initramfs-tools/hooks/zient-live",
                     INSTALLER_LIVE / "usr/share/initramfs-tools/scripts/zient"):
            self.assertTrue(path.is_file(), path)
            self.assertTrue(path.stat().st_mode & 0o111, "%s is not executable" % path)

    def test_the_script_defines_mountroot(self):
        # initramfs-tools runs mountroot() instead of its own when the kernel
        # command line names this script with boot=.
        self.assertIn("mountroot()", read(INSTALLER_LIVE / "usr/share/initramfs-tools/scripts/zient"))

    def test_the_script_says_what_it_is_doing_through_the_kernel_log(self):
        # mountroot's stdout is redirected by initramfs-tools, so echo is a
        # message nobody sees and a failed boot is a black screen.
        self.assertIn("/dev/kmsg", read(INSTALLER_LIVE / "usr/share/initramfs-tools/scripts/zient"))

    def test_the_filesystems_the_medium_mounts_are_in_the_initrd(self):
        # This is the casper fix as well as ours: casper runs
        # `modprobe -b overlay || panic`, and a module that is not in the initrd
        # makes that panic before anything is mounted.
        modules = read(INSTALLER_LIVE / "etc/initramfs-tools/modules")
        for name in ("overlay", "squashfs", "loop"):
            self.assertIn(name, modules.split("\n"), "%s is not in the initrd" % name)


class TheInstallerAutostart(unittest.TestCase):
    """What opens the installer on the medium, and what must not open instead."""

    def setUp(self):
        self.script = INSTALLER_LIVE / "usr/lib/zient/installer/zient-installer-autostart"
        self.text = read(self.script)

    def test_it_only_opens_on_the_live_medium(self):
        self.assertIn("/cdrom/casper/filesystem.squashfs", self.text)

    def test_it_says_what_it_decided(self):
        # A silent script that does not start the installer looks exactly like a
        # session that never ran it.
        self.assertIn("logger -t zient-installer", self.text)

    def test_the_medium_puts_the_wizard_aside_and_the_cleanup_puts_it_back(self):
        # The wizard has no autostart delay, so on the medium it opens first and
        # the installer never appears behind it. The installed machine wants it.
        self.assertIn("io.zient.FirstRun.desktop.medium",
                      read(LIVE / "mkosi.postinst.chroot"))
        self.assertIn("io.zient.FirstRun.desktop.medium",
                      read(INSTALLER_LIVE / "usr/lib/zient/installer/zient-installer-cleanup"))

    def test_it_closes_the_first_run_wizard(self):
        # Both are autostart entries and the wizard has no delay, so it opens
        # first and the installer never appears behind it.
        self.assertIn("zient-firstrun", self.text)
        self.assertIn("pkill", self.text)

    def test_it_is_executable(self):
        self.assertTrue(self.script.stat().st_mode & 0o111)


class TheDoctor(unittest.TestCase):
    """The medium has to be able to say why its installer did not open."""

    def setUp(self):
        self.script = INSTALLER_LIVE / "usr/lib/zient/installer/zient-installer-doctor"
        self.text = read(self.script)
        self.unit = read(INSTALLER_LIVE / "etc/systemd/system/zient-installer-doctor.service")
        self.timer = read(INSTALLER_LIVE / "etc/systemd/system/zient-installer-doctor.timer")

    def test_it_is_executable(self):
        self.assertTrue(self.script.stat().st_mode & 0o111)

    def test_it_writes_to_the_serial_console(self):
        # The screen is black in the failure this exists for, so the screen is
        # the one place the report cannot go.
        self.assertIn("/dev/ttyS0", self.text)

    def test_it_asks_whether_the_session_is_the_active_one(self):
        # A session that exists but is not active has no DRM device and no
        # picture, and everything looks started.
        self.assertIn("/sys/class/tty/tty0/active", self.text)
        self.assertIn("loginctl show-session", self.text)

    def test_it_only_speaks_on_the_live_medium(self):
        self.assertIn("/cdrom/casper/filesystem.squashfs", self.text)

    def test_it_is_started_by_a_timer_and_not_by_a_target(self):
        # A unit wanted by graphical.target does not run when the session is
        # what failed.
        self.assertIn("OnBootSec=", self.timer)
        self.assertNotIn("WantedBy=graphical.target", self.unit)

    def test_the_postinstall_enables_the_timer(self):
        self.assertIn("systemctl enable zient-installer-doctor.timer",
                      read(LIVE / "mkosi.postinst.chroot"))

    def test_the_home_is_fixed_before_the_display_manager_starts(self):
        # gnome-shell creates its session data as soon as the session starts;
        # with a home owned by another uid the session manager never comes up
        # and nothing autostarts, so fixing it later fixes nothing.
        unit = read(INSTALLER_LIVE / "etc/systemd/system/zient-live-home.service")
        self.assertIn("Before=gdm.service", unit)
        script = INSTALLER_LIVE / "usr/lib/zient/installer/zient-live-home"
        self.assertTrue(script.stat().st_mode & 0o111)
        self.assertIn("chown", read(script))

    def test_the_home_fix_is_removed_from_the_installed_system(self):
        cleanup = read(INSTALLER_LIVE / "usr/lib/zient/installer/zient-installer-cleanup")
        self.assertIn("zient-live-home.service", cleanup)

    def test_the_installer_removes_it_from_the_installed_system(self):
        cleanup = read(INSTALLER_LIVE / "usr/lib/zient/installer/zient-installer-cleanup")
        self.assertIn("zient-installer-doctor.timer", cleanup)
        self.assertIn("zient-installer-doctor.service", cleanup)


class TheBootMenu(unittest.TestCase):
    def setUp(self):
        self.text = read(ISO / "grub.cfg")

    def test_every_entry_boots_the_live_kernel_and_initrd(self):
        entries = [line for line in self.text.splitlines() if line.strip().startswith("linux ")]
        self.assertGreaterEqual(len(entries), 1)
        for line in entries:
            self.assertIn("/casper/vmlinuz", line)
            self.assertIn("boot=", line, "an entry with no boot= has no mountroot")
        self.assertEqual(self.text.count("initrd /casper/initrd.img"), len(entries))

    def test_the_boot_word_names_a_script_that_exists(self):
        # initramfs-tools' init runs `. /scripts/${BOOT}`, and sourcing a file
        # that is not there makes the init shell exit 2, which the kernel
        # reports as "Attempted to kill init! exitcode=0x00000200" with no
        # other message. The name in the command line and the name of the file
        # are the same word or the medium does not boot.
        scripts = {path.name for path in (INSTALLER_LIVE / "usr/share/initramfs-tools/scripts").iterdir()}
        words = set()
        for line in self.text.splitlines():
            for word in line.split():
                if word.startswith("boot="):
                    words.add(word.split("=", 1)[1])
        self.assertTrue(words)
        for word in words:
            self.assertIn(word, scripts, "boot=%s has no /scripts/%s in the initrd" % (word, word))

    def test_the_console_is_the_screen_and_the_serial_port(self):
        # The screen is what a person sees; the serial port is what a run that
        # failed can be read from. One without the other is either a silent
        # machine or an unreadable one.
        for line in self.text.splitlines():
            if line.strip().startswith("linux "):
                self.assertIn("console=tty0", line)
                self.assertIn("console=ttyS0", line)


class TheIsoBuilder(unittest.TestCase):
    def setUp(self):
        self.text = read(ISO / "build-iso.sh")

    def test_it_boots_the_initrd_the_postinstall_built(self):
        # mkosi builds its own initrd after the postinstall scripts run, so the
        # medium boots a copy under a name nothing else writes.
        self.assertIn("initrd.img-live", self.text)

    def test_it_refuses_an_iso_without_a_live_boot_script(self):
        self.assertIn("scripts/(casper|zient)", self.text)

    def test_it_keeps_the_mount_point_directories(self):
        # The initramfs moves its /dev, /proc and /sys into the new root before
        # handing over. With no directory to move them onto, the handover fails
        # and the medium dies with "Attempted to kill init" after mounting
        # everything perfectly - which is exactly what runs 20 and 21 did.
        for directory in ("dev", "proc", "sys", "run", "tmp"):
            self.assertIn("-e '%s/*'" % directory, self.text)

    def test_it_checks_both_boot_images_are_on_the_iso(self):
        self.assertIn("El Torito", self.text)
        self.assertIn("EFI boot image", self.text)

    def test_it_puts_the_squashfs_where_the_installer_reads_it(self):
        # installer/calamares/etc/calamares/modules/unpackfs.conf names
        # /cdrom/casper/filesystem.squashfs; this is where it comes from.
        self.assertIn("casper/filesystem.squashfs", self.text)
        unpackfs = read(ROOT / "installer/calamares/etc/calamares/modules/unpackfs.conf")
        self.assertIn("/cdrom/casper/filesystem.squashfs", unpackfs)


class TheResultsBranch(unittest.TestCase):
    """Where a run's artifacts go, and who else writes there."""

    def setUp(self):
        self.text = read(ISO / "ci/publish.sh")

    def test_it_publishes_to_its_own_branch(self):
        # Two workflows pushing to one branch on their own schedules means one
        # of them regularly loses the race and a green run publishes nothing.
        self.assertIn("ci-results-installer", self.text)
        self.assertNotIn("origin ci-results", self.text)

    def test_the_output_filter_keeps_the_exit_status(self):
        # As a pipeline the filter returned tail's status, which is always 0, so
        # a failed clone looked like a success and the first publish died
        # halfway through.
        self.assertIn("return \"$rc\"", self.text)

    def test_it_rebuilds_the_branch_rather_than_adding_to_it(self):
        # The branch used to keep every run's frames in its history and grew to
        # 101 MB of a 207 MB repository. Each publish now builds one orphan
        # commit and force-pushes it, so there is nothing to pull and no race to
        # rebase around.
        self.assertIn("--orphan", self.text)
        self.assertIn("push --force", self.text)
        self.assertNotIn("pull --rebase", self.text)

    def test_it_retries_a_failed_push(self):
        self.assertIn("attempt", self.text)

    def test_the_proof_does_not_publish_a_photo_on_a_timer(self):
        proof = read(ISO / "ci/install-proof.sh")
        self.assertNotIn('publish.sh" "photo-', proof)


class TheChassisBuilder(unittest.TestCase):
    """The medium CI builds: Ubuntu's live ISO with our filesystem inside it."""

    def setUp(self):
        self.text = read(ISO / "build-iso-chassis.sh")

    def test_it_replaces_only_the_filesystem(self):
        # Everything else on the medium - kernel, initrd, boot images - is
        # Ubuntu's, and that is the point of building it this way.
        self.assertIn("-boot_image any replay", self.text)
        self.assertIn("/casper/filesystem.squashfs", self.text)

    def test_it_refuses_a_chassis_that_is_not_a_casper_medium(self):
        self.assertIn("not a casper medium", self.text)

    def test_it_checks_the_chassis_against_the_published_checksum(self):
        self.assertIn("SHA256SUMS", self.text)

    def test_it_keeps_the_mount_point_directories(self):
        # The initramfs moves its /dev, /proc and /sys into the new root before
        # handing over. With no directory to move them onto, the handover fails
        # and the medium dies with "Attempted to kill init" after mounting
        # everything perfectly - which is exactly what runs 20 and 21 did.
        for directory in ("dev", "proc", "sys", "run", "tmp"):
            self.assertIn("-e '%s/*'" % directory, self.text)

    def test_it_checks_both_boot_images_are_on_the_iso(self):
        self.assertIn("El Torito", self.text)
        self.assertIn("EFI boot image", self.text)

    def test_the_chassis_has_one_filesystem_to_replace(self):
        # 26.04's own desktop image has no /casper/filesystem.squashfs: it ships
        # install-sources.yaml and a stack of layered squashfs files, so there
        # is no single file to put ours in. Kubuntu 26.04.1 is the same release
        # and the same kernel with the classic layout.
        self.assertIn("kubuntu", self.text)
        self.assertIn("install-sources.yaml", self.text)

    def test_the_workflow_builds_the_medium_this_way(self):
        workflow = read(ROOT / ".github/workflows/installer.yml")
        self.assertIn("iso/build-iso-chassis.sh", workflow)


if __name__ == "__main__":
    unittest.main()
