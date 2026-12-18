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
        self.assertLess(workflow.index("ci/autostart/*.desktop"), workflow.index("tools/build-image.sh 2>&1"))

    def test_the_host_asks_for_a_capture(self):
        self.assertIn("-fw_cfg name=opt/zient/capture,string=1",
                      (ROOT / "tools/run-vm.sh").read_text(encoding="utf-8"))


class TheCaptureSequence(unittest.TestCase):
    """Run 109's frames, read back as rules about the sequence itself."""

    RUN = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
    WIZARD_APP = ROOT / "mkosi.extra/usr/share/applications/io.zient.FirstRun.desktop"
    WIZARD_AUTOSTART = ROOT / "mkosi.extra/etc/xdg/autostart/io.zient.FirstRun.desktop"

    def test_only_one_store_window_is_opened(self):
        # The autostart entry already opens one; a second launch put two windows
        # on the screen, and run 109's frame shows the back one ghosting out
        # from behind the front one. The sequence closes that window and starts
        # exactly one of its own, which is the one it photographs: run 123 had
        # two store processes in its trace, one of them from the autostart.
        self.assertIn("pkill -f 'zient-store gui'", self.RUN)
        self.assertEqual(1, self.RUN.count("systemd-run --user --collect --unit=zient-capture-store"))

    def test_the_blur_stage_reuses_that_window(self):
        self.assertNotIn("ZIENT_MAXIMIZE=1 zient-store gui", self.RUN)
        self.assertIn("/io/zient/Store/window/1 maximize", self.RUN)

    def test_capture_reference_is_host_only(self):
        self.assertTrue((ROOT / "ci/reference/finder-window.png").is_file())
        self.assertFalse((ROOT / "mkosi.extra/usr/share/zient/reference").exists())
        host = (ROOT / "tools/capture-screenshots.sh").read_text(encoding="utf-8")
        self.assertIn('"$ROOT/ci/reference/finder-window.png" "$SHARE/reference/finder-window.png"', host)
        self.assertIn('--reference "$SHARE/reference/finder-window.png"', self.RUN)
        self.assertNotIn("--reference /usr/share/zient/reference", self.RUN)

    def test_capture_observes_the_normal_login_wizard(self):
        autostart = self.WIZARD_AUTOSTART.read_text(encoding="utf-8")
        import shlex
        command = next(line.removeprefix("Exec=") for line in autostart.splitlines()
                       if line.startswith("Exec="))
        self.assertEqual(shlex.split(command), [
            "systemd-run", "--user", "--collect", "--unit=zient-first-run",
            "--property=Restart=on-failure", "--property=RestartSec=1",
            "--property=StartLimitBurst=3", "--property=StartLimitIntervalSec=60",
            "--property=ExecStartPre=/usr/bin/sleep 16",
            "/usr/lib/zient/firstrun/zient-firstrun",
        ])
        before_photo = self.RUN.split('stage "raise-wizard"', 1)[1].split(
            'shot 1-firstrun.png', 1)[0]
        self.assertIn("wait_for_bus io.zient.FirstRun", before_photo)
        self.assertNotIn("systemd-run", before_photo)
        self.assertNotIn("org.freedesktop.Application.Activate", before_photo)
        self.assertNotIn("pkill -f zient-firstrun", before_photo)

    def test_raise_stage_reports_pids_without_launching_an_instance(self):
        stage = self.RUN.split('stage "raise-wizard"', 1)[1].split('shot 1-firstrun.png', 1)[0]
        self.assertIn("started_by_stage=none", stage)
        self.assertIn("wizard_alive_at_raise pid=", stage)
        self.assertIn("org.freedesktop.DBus.GetConnectionUnixProcessID", stage)
        self.assertNotIn("org.freedesktop.Application.Activate", stage)

    def test_the_login_frame_is_polled_before_it_is_kept(self):
        guest = self.RUN.split("shot 1-firstrun.png", 1)[1].split(
            "stage \"present-login\"", 1)[0]
        self.assertIn("wait_host_ack 1-firstrun.png", guest)
        host = (ROOT / "tools/capture-screenshots.sh").read_text(encoding="utf-8")
        poll = host.split("firstrun_until_painted() {", 1)[1].split("\nshot() {", 1)[0]
        self.assertIn("--contents-region 320,99,960,659", poll)
        self.assertIn("--edges-min 2", poll)
        self.assertIn('while [ "$attempt" -lt 15 ]', poll)
        # It runs before the stage is acknowledged, so the guest's retakes wait
        # for it instead of photographing underneath it.
        self.assertLess(host.index('case "$name" in\n                    1-firstrun*) firstrun_until_painted'),
                        host.index(': > "$SHARE/shot-$name.done"'))

    def test_the_login_window_is_asked_to_present_then_really_clicked(self):
        gate = self.RUN.index("shot 1-firstrun.png")
        present = self.RUN.index('stage "present-login"')
        click = self.RUN.index('stage "click-login"')
        quit_at = self.RUN.index('stage "quit-wizard"')
        self.assertLess(gate, present)
        self.assertLess(present, click)
        self.assertLess(click, quit_at)
        before_quit = self.RUN[gate:quit_at]
        # The app's own present path, and then a click the guest cannot send
        # itself: the host reads the window's centre from the guest's file.
        self.assertIn("org.freedesktop.Application.Activate", before_quit)
        self.assertIn("login-window-centre.txt", before_quit)
        self.assertIn("zient-status: window io\\.zient\\.FirstRun", before_quit)
        # Neither test may become the login frame the gate reads.
        for stage in ("present-login", "click-login", "clicked-login"):
            self.assertNotIn('shot 1-firstrun.png', self.RUN[present:quit_at].split('stage "%s"' % stage, 1)[1][:400])

    def test_the_fresh_primary_is_after_the_login_frames_and_a_separate_photo(self):
        normal_shot = self.RUN.index("shot 1-firstrun.png")
        desktop_shot = self.RUN.index("shot 2-desktop.png")
        diagnostic = self.RUN.index("fresh_wizard()")
        self.assertLess(normal_shot, desktop_shot)
        self.assertLess(desktop_shot, diagnostic)
        body = self.RUN[diagnostic:].split("\nfresh_wizard >>", 1)[0]
        self.assertIn("firstrun_bus_is_free", body)
        self.assertIn('"$fresh_pid" = "$fresh_main"', body)
        self.assertIn('"$fresh_pid" != "$login_wizard_pid"', body)
        self.assertIn('stage "firstrun-fresh-primary"', body)
        self.assertNotIn("shot 1-firstrun.png", body)

    def test_the_wizard_is_quit_through_an_action(self):
        # org.freedesktop.Application has no Quit method; run 109's trace says so.
        self.assertNotIn("org.freedesktop.Application.Quit", self.RUN)
        self.assertIn('org.gtk.Actions.Activate quit', self.RUN)

    def test_a_capture_turns_notification_banners_off(self):
        opener = OPENER.read_text(encoding="utf-8")
        self.assertIn("org.gnome.desktop.notifications show-banners false", opener)

    def test_the_wizard_does_not_ask_to_be_announced(self):
        # A "Welcome to Zient is ready" banner across the store's title bar is
        # the shell announcing the wizard, and in the photograph it reads as the
        # store interrupting itself.
        for path in (self.WIZARD_APP, self.WIZARD_AUTOSTART):
            text = path.read_text(encoding="utf-8")
            self.assertIn("StartupNotify=false", text, path.name)


class WhatTheSequenceCalls(unittest.TestCase):
    """Run 110's trace: both of the sequence's D-Bus calls were refused."""

    RUN = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
    STORE = (ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py").read_text(encoding="utf-8")
    WIZARD = (ROOT / "mkosi.extra/usr/lib/zient/firstrun/zient-firstrun").read_text(encoding="utf-8")

    def test_the_store_owns_its_name_so_the_calls_reach_it(self):
        # "The name io.zient.Store was not provided by any .service files" is
        # what a non-unique application looks like from another process.
        self.assertNotIn("NON_UNIQUE", self.STORE)
        self.assertIn('Gtk.Application(application_id="io.zient.Store")', self.STORE)

    def test_the_wizard_offers_a_quit_action(self):
        # GTK's own quit action is only there when the application has a menu;
        # run 110's trace says "Unknown action 'quit'".
        self.assertIn('Gio.SimpleAction.new("quit", None)', self.WIZARD)
        self.assertIn("self.add_action(quit_action)", self.WIZARD)


class TheToolkitCensus(unittest.TestCase):
    """The image counts its own programs by toolkit, every run.

    The theme reaches GTK4 through /etc/gtk-4.0/gtk.css and GTK3 only through
    the vendored WhiteSur stylesheet, so "how many programs are GTK3" is a fact
    about how much of the desktop our tokens actually reach. It is counted from
    the binaries on the image rather than estimated, and a binary that cannot be
    read is named rather than dropped.
    """

    RUN = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")

    def test_the_census_is_written_next_to_the_frames(self):
        self.assertIn("toolkit-counts=", self.RUN)
        self.assertIn("theme-gtk4=ours theme-gtk3=whitesur", self.RUN)

    def test_it_reads_the_binary_rather_than_the_name(self):
        self.assertIn("ldd \"$bin\"", self.RUN)
        for toolkit in ("libgtk-4", "libgtk-3", "libQt6"):
            self.assertIn(toolkit, self.RUN)

    def test_a_missing_reader_fails_loudly(self):
        self.assertIn("toolkit-counts=ldd-missing", self.RUN)

    def test_an_unreadable_binary_is_counted_not_dropped(self):
        # Every toolkit the census knows about gets its own named list, so a
        # program whose binary could not be read appears under unknown by name.
        self.assertIn("for toolkit in gtk4 gtk3 qt other unknown", self.RUN)
