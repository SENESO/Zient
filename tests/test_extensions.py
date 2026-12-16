"""The shell extension we ship is other people's code, so it has to be pinned,
installed where the shell looks, enabled by a default that does not drop
Ubuntu's own extensions, and switchable off without a home directory.

What this cannot test is the shell loading it: that needs a booted image. What
it can test is every link in the chain before that, which is where the silent
failures live (a schema nobody compiled, a settings key with no effect, a list
that replaced Ubuntu's).
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT_ROOT = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions"
PIN = ROOT / "extensions/blur-my-shell.pin.json"
DCONF = ROOT / "mkosi.extra/etc/dconf/db/local.d/10-zient-blur"
TOGGLE = ROOT / "mkosi.extra/usr/lib/zient/blur-toggle"
POSTINST = ROOT / "mkosi.postinst.chroot"
DOC = ROOT / "docs/blur.md"
UUID = "blur-my-shell@aunetx"
EXT = EXT_ROOT / UUID

# Every extension gnome-shell-ubuntu-extensions ships in resolute, from its file
# list on 13 December 2026. enabled-extensions is one list, so our default has to
# repeat them or they stop being enabled.
UBUNTU_BUNDLE = [
    "ding@rastersoft.com",
    "ubuntu-appindicators@ubuntu.com",
    "tiling-assistant@ubuntu.com",
    "snapd-prompting@canonical.com",
    "snapd-search-provider@canonical.com",
]


def dconf_text():
    return DCONF.read_text(encoding="utf-8")


def dconf_section(name):
    """The keys of one dconf group, as raw strings, without needing GSettings."""
    out, inside = {}, False
    for line in dconf_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            inside = stripped == "[%s]" % name
            continue
        if inside and stripped and not stripped.startswith("#"):
            key, _, value = stripped.partition("=")
            out[key.strip()] = value.strip()
    return out


class ThePin(unittest.TestCase):
    def setUp(self):
        self.pin = json.loads(PIN.read_text(encoding="utf-8"))

    def test_it_names_a_real_release_with_a_hash(self):
        self.assertEqual(self.pin["uuid"], UUID)
        self.assertRegex(self.pin["version"], r"^v\d+$")
        self.assertRegex(self.pin["sha256"], r"^[0-9a-f]{64}$")
        self.assertGreater(self.pin["bytes"], 100_000)
        self.assertIn(self.pin["version"], self.pin["url"])
        self.assertTrue(self.pin["url"].endswith(".zip"))

    def test_it_records_the_licence_and_the_shell_versions(self):
        self.assertTrue(self.pin["license"].startswith("GPL-3.0"))
        self.assertIn("50", self.pin["shell_versions"])

    def test_our_patches_are_listed_rather_than_remembered(self):
        self.assertIsInstance(self.pin["local_patches"], list)
        self.assertEqual(self.pin["local_patches"], [], "a patch was applied without recording it")


class TheInstalledTree(unittest.TestCase):
    def test_it_sits_where_the_shell_looks(self):
        self.assertTrue(EXT.is_dir(), EXT)
        self.assertTrue((EXT / "metadata.json").is_file())

    def test_the_metadata_matches_the_directory_and_runs_on_50(self):
        meta = json.loads((EXT / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["uuid"], UUID)
        self.assertIn("50", meta["shell-version"])
        self.assertIn("user", meta["session-modes"])

    def test_every_file_is_in_the_manifest(self):
        manifest = {}
        for line in (ROOT / "extensions/blur-my-shell.manifest").read_text(encoding="utf-8").splitlines():
            if line.strip():
                sha, rel = line.split("  ", 1)
                manifest[rel] = sha
        on_disk = {p.relative_to(EXT).as_posix() for p in EXT.rglob("*") if p.is_file()}
        self.assertEqual(sorted(set(manifest) - on_disk), [], "in the manifest, missing on disk")
        self.assertEqual(sorted(on_disk - set(manifest)), [], "on disk, missing from the manifest")

    def test_the_bytes_are_the_pinned_bytes(self):
        for line in (ROOT / "extensions/blur-my-shell.manifest").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            sha, rel = line.split("  ", 1)
            got = hashlib.sha256((EXT / rel).read_bytes()).hexdigest()
            self.assertEqual(got, sha, rel)

    def test_the_arabic_translation_ships_with_it(self):
        self.assertTrue((EXT / "locale/ar/LC_MESSAGES" / (UUID + ".mo")).is_file())

    @unittest.skipUnless(shutil.which("glib-compile-schemas"), "glib-compile-schemas not installed")
    def test_the_settings_schema_compiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "schemas"
            shutil.copytree(EXT / "schemas", work)
            result = subprocess.run(["glib-compile-schemas", str(work)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((work / "gschemas.compiled").is_file())

    def test_upstream_still_leaves_window_blur_off(self):
        """If upstream ever flips this, our dconf override becomes decoration
        and this test should be the thing that says so."""
        tree = ET.parse(EXT / "schemas/org.gnome.shell.extensions.blur-my-shell.gschema.xml")
        for schema in tree.getroot().iter("schema"):
            if schema.get("id") == "org.gnome.shell.extensions.blur-my-shell.applications":
                keys = {k.get("name"): (k.find("default").text or "").strip() for k in schema.iter("key")}
                self.assertEqual(keys["blur"], "false")
                self.assertEqual(keys["enable-all"], "false")
                return
        self.fail("the applications schema is gone")


class TheDefault(unittest.TestCase):
    def test_it_enables_ours_and_keeps_ubuntus_bundle(self):
        value = dconf_section("org/gnome/shell")["enabled-extensions"]
        enabled = re.findall(r"'([^']+)'", value)
        self.assertIn(UUID, enabled)
        for uuid in UBUNTU_BUNDLE:
            self.assertIn(uuid, enabled, "%s would stop being enabled" % uuid)

    def test_it_turns_on_the_part_upstream_leaves_off(self):
        apps = dconf_section("org/gnome/shell/extensions/blur-my-shell/applications")
        self.assertEqual(apps["blur"], "true")
        self.assertEqual(apps["enable-all"], "true")

    def test_fullscreen_and_known_opaque_windows_are_excluded(self):
        apps = dconf_section("org/gnome/shell/extensions/blur-my-shell/applications")
        self.assertEqual(apps["unblur-when-fullscreen"], "true")
        blacklist = apps["blacklist"]
        for name in ("Plank", "Conky", "mpv", "vlc"):
            self.assertIn(name, blacklist)

    def test_power_saver_stays_on(self):
        top = dconf_section("org/gnome/shell/extensions/blur-my-shell")
        self.assertEqual(top["power-saver"], "true")

    def test_the_file_parses_as_a_keyfile(self):
        import configparser

        parser = configparser.ConfigParser()
        parser.optionxform = str
        parser.read_string(dconf_text())
        self.assertIn("org/gnome/shell", parser.sections())


class TheKillSwitch(unittest.TestCase):
    def run_toggle(self, *args):
        env = dict(os.environ)
        env["ZIENT_ETC"] = str(self.etc)
        env["PATH"] = "%s:%s" % (self.bin, env.get("PATH", ""))
        return subprocess.run(["sh", str(TOGGLE), *args], capture_output=True, text=True, env=env)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.etc = base / "etc"
        self.bin = base / "bin"
        self.bin.mkdir()
        self.calls = base / "dconf-calls"
        fake = self.bin / "dconf"
        fake.write_text('#!/bin/sh\necho "$@" >> %s\n' % self.calls, encoding="utf-8")
        fake.chmod(0o755)
        self.dropin = self.etc / "dconf/db/local.d/99-zient-blur-off"

    def tearDown(self):
        self.tmp.cleanup()

    def test_off_writes_a_dropin_that_disables_the_extension_and_updates_dconf(self):
        result = self.run_toggle("off")
        self.assertEqual(result.returncode, 0, result.stderr)
        body = self.dropin.read_text(encoding="utf-8")
        self.assertIn("[org/gnome/shell]", body)
        self.assertIn("disabled-extensions=['%s']" % UUID, body)
        self.assertEqual(self.calls.read_text().strip(), "update")

    def test_on_removes_it_again(self):
        self.run_toggle("off")
        self.run_toggle("on")
        self.assertFalse(self.dropin.exists())
        self.assertEqual(self.calls.read_text().split(), ["update", "update"])

    def test_status_says_which_way_it_is(self):
        self.assertIn("blur is on", self.run_toggle("status").stdout)
        self.run_toggle("off")
        self.assertIn("blur is off", self.run_toggle("status").stdout)

    def test_a_bad_argument_is_refused(self):
        self.assertEqual(self.run_toggle("maybe").returncode, 2)


class TheImage(unittest.TestCase):
    def test_postinst_compiles_the_extension_schemas(self):
        body = POSTINST.read_text(encoding="utf-8")
        self.assertIn("gnome-shell/extensions/*", body)
        self.assertIn('glib-compile-schemas "$schemas"', body)

    def test_the_extension_schemas_reach_the_system_directory_too(self):
        # Run 264's probe read "user-theme=No such schema" with the xml sitting
        # in the extension's own directory: a compiled copy there is the source
        # the extension reads, and the only reader that can see it. gsettings,
        # dconf and the probe read the default source, so the xml has to be
        # registered there as well, and every vendored extension, not just the
        # one that happened to be reported.
        body = POSTINST.read_text(encoding="utf-8")
        self.assertIn('install -m 0644 "$xml" "$system_schemas/', body)
        self.assertIn('glib-compile-schemas "$system_schemas"', body)
        self.assertIn("for dir in \"$R\"/usr/share/gnome-shell/extensions/*", body)

    def test_the_kill_switch_is_a_command_a_person_can_type(self):
        body = POSTINST.read_text(encoding="utf-8")
        self.assertIn('"zient-blur:/usr/lib/zient/blur-toggle"', body)
        self.assertIn("/usr/lib/zient/blur-toggle \\", body)

    def test_the_extension_is_packaged_with_the_image(self):
        # mkosi.extra is copied into the image as is, so the path in the tree is
        # the path in the image.
        self.assertTrue((EXT / "extension.js").is_file())
        self.assertTrue((EXT / "prefs.js").is_file())


class TheDoc(unittest.TestCase):
    def test_it_says_how_to_switch_blur_off_and_what_is_unmeasured(self):
        body = DOC.read_text(encoding="utf-8")
        self.assertIn("zient-blur off", body)
        self.assertIn("Tweaks", body)
        self.assertIn("no frame number", body)
        self.assertIn("blur-my-shell.pin.json", body)


if __name__ == "__main__":
    unittest.main()


class TheBlurProof(unittest.TestCase):
    """The blur has never been shown working in a guest, and a photograph of a
    window over the wallpaper is the only thing that shows it. The smoke test
    covers the four states a compositor effect can break: the lock screen, a
    resume from suspend, and a fullscreen window that must not be blurred."""

    CAPTURE = ROOT / "tools/capture-screenshots.sh"
    STORE = ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py"

    def setUp(self):
        self.capture = self.CAPTURE.read_text(encoding="utf-8")

    SEQUENCE = ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run"

    def setUp(self):
        self.capture = self.CAPTURE.read_text(encoding="utf-8")
        self.probe = self.SEQUENCE.read_text(encoding="utf-8")

    def test_the_extension_is_asked_whether_it_is_on(self):
        self.assertIn("gnome-extensions info blur-my-shell@aunetx", self.probe)

    def test_the_session_is_locked_and_unlocked(self):
        self.assertIn("loginctl lock-session", self.probe)
        self.assertIn("LockedHint", self.probe)
        self.assertIn("org.gnome.ScreenSaver.SetActive false", self.probe)

    def test_a_window_goes_fullscreen_and_the_picture_is_taken_there(self):
        self.assertIn("activate io.zient.Store /io/zient/Store/window/1 fullscreen", self.probe)
        self.assertIn("8-fullscreen.png", self.probe)

    def test_the_machine_suspends_and_the_host_wakes_it(self):
        self.assertIn("systemctl suspend", self.probe)
        self.assertIn('stage "suspend"', self.probe)
        self.assertIn("system_wakeup", self.capture)

    def test_the_blur_photograph_is_a_window_over_the_desktop(self):
        # The guest cannot take its own pictures: GNOME 50 refuses the shell's
        # screenshot method. The host photographs the stages, so the blur proof
        # is the window-up stage plus the guest's own attempt recorded beside it.
        self.assertIn('stage "blur-window-up"', self.probe)
        self.assertIn("8-blur-over-window.png", self.probe)

    def test_the_store_publishes_the_fullscreen_action_the_test_drives(self):
        self.assertIn('Gio.SimpleAction.new("fullscreen"', self.STORE.read_text(encoding="utf-8"))

    def test_the_pictures_come_out_of_a_shared_directory(self):
        # No login, no typed command, no console session: the guest writes into
        # the directory the host shared with -virtfs, and the host collects it.
        self.assertIn('--share "$SHARE"', self.capture)
        self.assertIn("zientshare", (ROOT / "tools/run-vm.sh").read_text(encoding="utf-8"))


class TheDumbPath(unittest.TestCase):
    """A photograph that does not depend on anything the guest runs.

    The share and its units are the good evidence; they are also a systemd
    service inside a guest, and four runs in a row came back empty because
    something in that chain failed silently. Two autostart entries with delays
    and the monitor's screendump cannot fail that way: if the desktop comes up,
    there is something on screen to photograph.
    """

    AUTOSTART = ROOT / "ci/autostart"
    OPENER = ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-open"
    CAPTURE = ROOT / "tools/capture-screenshots.sh"
    RUNVM = ROOT / "tools/run-vm.sh"

    def test_the_store_and_a_file_manager_open_on_a_delay(self):
        store = (self.AUTOSTART / "io.zient.CaptureStore.desktop").read_text(encoding="utf-8")
        files = (self.AUTOSTART / "io.zient.CaptureFiles.desktop").read_text(encoding="utf-8")
        self.assertIn("X-GNOME-Autostart-Delay=20", store)
        self.assertIn("X-GNOME-Autostart-Delay=30", files)
        self.assertIn("zient-capture-open store", store)
        self.assertIn("zient-capture-open files", files)

    def test_they_do_nothing_unless_the_host_asked_for_a_capture(self):
        opener = self.OPENER.read_text(encoding="utf-8")
        self.assertIn("opt/zient/capture", opener)
        # Either marker opens the capture; with neither, nothing happens.
        self.assertIn("ZIENT-CAPTURE", opener)
        self.assertIn(
            "/sys/firmware/qemu_fw_cfg/by_name/opt/zient/capture/raw", opener)
        self.assertIn("exit 0", opener)
        self.assertIn("-fw_cfg name=opt/zient/capture,string=1", self.RUNVM.read_text(encoding="utf-8"))

    def test_the_host_photographs_on_a_clock(self):
        capture = self.CAPTURE.read_text(encoding="utf-8")
        for name in ("fallback-1-firstrun.png", "fallback-5-store.png",
                     "fallback-7-blur.png", "fallback-9-last-frame.png"):
            self.assertIn("shot %s" % name, capture)
        self.assertIn("--capture", capture)
