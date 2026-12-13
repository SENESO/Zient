"""Tests for the phone front end: the device list, the commands, the Arabic.

The device output parsed here is the real shape `kdeconnect-cli --list-devices`
prints, taken from the upstream source: "- <name>: <id> (paired and reachable)
via <address>". The Arabic notification tests are the point: a phone message in
Arabic has to keep its direction and its punctuation at the right end.
"""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHONE_DIR = ROOT / "mkosi.extra/usr/lib/zient/phone"
CLI = PHONE_DIR / "zient-phone"

os.environ.setdefault("ZIENT_LOCALEDIR", str(ROOT / "mkosi.extra/usr/share/locale"))

LISTING = """- Pixel 7: 1a2b3c4d5e6f7a8b (paired and reachable) via 192.168.1.24
- سامسونج جالاكسي: 9988776655443322 (paired)
- Tablet: aabbccddeeff0011 (reachable)
- Old phone: ffffeee00001111
"""


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


P = load("zientphone", PHONE_DIR / "zientphone.py")


class Devices(unittest.TestCase):
    def setUp(self):
        self.devices = P.parse_devices(LISTING)

    def test_every_device_is_read_with_its_state(self):
        self.assertEqual(len(self.devices), 4)
        pixel = self.devices[0]
        self.assertEqual(pixel["name"], "Pixel 7")
        self.assertEqual(pixel["id"], "1a2b3c4d5e6f7a8b")
        self.assertTrue(pixel["paired"] and pixel["reachable"])
        self.assertEqual(pixel["via"], "192.168.1.24")

    def test_the_three_states_are_told_apart(self):
        self.assertEqual(P.state_words(self.devices[0]), "connected now")
        self.assertEqual(P.state_words(self.devices[1]), "paired, not in reach")
        self.assertEqual(P.state_words(self.devices[2]), "in reach, not paired yet")
        self.assertEqual(P.state_words(self.devices[3]), "not paired")

    def test_an_arabic_phone_name_reads_right_to_left(self):
        self.assertEqual(self.devices[1]["direction"], "rtl")

    def test_noise_is_ignored(self):
        self.assertEqual(P.parse_devices("1 device found\n\n"), [])

    def test_one_connected_phone_is_chosen_on_its_own(self):
        self.assertEqual(P.choose_device(self.devices)["name"], "Pixel 7")

    def test_nothing_connected_says_what_to_do(self):
        only_offline = [d for d in self.devices if not (d["paired"] and d["reachable"])]
        with self.assertRaises(LookupError) as caught:
            P.choose_device(only_offline)
        self.assertIn("no phone is connected", str(caught.exception))

    def test_two_connected_phones_are_not_guessed_between(self):
        two = P.parse_devices(LISTING) + [{"name": "Second", "id": "1234", "paired": True,
                                           "reachable": True, "via": None, "direction": "ltr"}]
        with self.assertRaises(LookupError) as caught:
            P.choose_device(two)
        self.assertIn("more than one", str(caught.exception))

    def test_a_named_phone_is_found_by_name_or_id(self):
        self.assertEqual(P.choose_device(self.devices, "pixel 7")["id"], "1a2b3c4d5e6f7a8b")
        self.assertEqual(P.choose_device(self.devices, "1a2b3c4d5e6f7a8b")["name"], "Pixel 7")
        with self.assertRaises(KeyError):
            P.choose_device(self.devices, "iPhone")


class Commands(unittest.TestCase):
    def setUp(self):
        self.device = P.parse_devices(LISTING)[0]

    def test_the_commands_are_kdeconnects_own(self):
        self.assertEqual(P.pair_command(self.device),
                         ["kdeconnect-cli", "--pair", "--device", "1a2b3c4d5e6f7a8b"])
        self.assertEqual(P.share_command(self.device, "/tmp/a.pdf"),
                         ["kdeconnect-cli", "--share", "/tmp/a.pdf", "--device", "1a2b3c4d5e6f7a8b"])
        self.assertEqual(P.ring_command(self.device)[1], "--ring")

    def test_the_plugins_for_the_three_jobs_are_named(self):
        self.assertEqual(P.plugin_names(["send-files", "notifications", "remote"]),
                         ["share", "notifications", "mousepad"])

    def test_each_plugin_explains_what_it_is_for(self):
        lines = P.plugin_lines()
        self.assertTrue(any("share" in line for line in lines))
        self.assertTrue(any("touchpad" in line for line in lines))


class Notifications(unittest.TestCase):
    def test_an_arabic_notification_reads_right_to_left(self):
        notification = P.format_notification("WhatsApp", "رسالة جديدة", "وصلت الحزمة، يرجى الاستلام اليوم.")
        self.assertEqual(notification["direction"], "rtl")

    def test_an_english_notification_reads_left_to_right(self):
        self.assertEqual(P.format_notification("Signal", "New message", "hello")["direction"], "ltr")

    def test_arabic_lines_carry_the_direction_mark(self):
        notification = P.format_notification("WhatsApp", "رسالة جديدة", "نص")
        lines = P.notification_lines(notification)
        self.assertTrue(lines[0].startswith("\u200f"))

    def test_english_lines_do_not_carry_the_mark(self):
        lines = P.notification_lines(P.format_notification("Signal", "Hello", "text"))
        self.assertFalse(lines[0].startswith("\u200f"))

    def test_a_long_body_is_wrapped(self):
        body = " ".join(["كلمة"] * 40)
        lines = P.notification_lines(P.format_notification("App", "عنوان", body), width=30)
        self.assertGreater(len(lines), 3)
        self.assertLess(max(len(line) for line in lines), 40)

    def test_the_app_is_named_under_the_text(self):
        lines = P.notification_lines(P.format_notification("WhatsApp", "عنوان", "نص"))
        self.assertTrue(any("WhatsApp" in line for line in lines))

    def test_a_notification_without_a_title_falls_back_to_the_app(self):
        notification = P.format_notification("Telegram", "", "نص")
        self.assertIn("Telegram", P.notification_lines(notification)[0])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.bin = Path(self.dir) / "bin"
        self.bin.mkdir()
        self.log = Path(self.dir) / "calls.log"
        script = (
            "#!/bin/sh\n"
            "echo \"$@\" >> " + repr(str(self.log)) + "\n"
            "case \"$1\" in\n"
            "  --list-devices) printf '%s' \"$FAKE_LIST\";;\n"
            "  --share) echo shared;;\n"
            "esac\n"
            "exit 0\n")
        (self.bin / "kdeconnect-cli").write_text(script)
        (self.bin / "kdeconnect-cli").chmod(0o755)
        (self.bin / "pidof").write_text("#!/bin/sh\nexit ${FAKE_PIDOF:-0}\n")
        (self.bin / "pidof").chmod(0o755)

    def env(self, **extra):
        env = dict(os.environ)
        env["PATH"] = "%s:%s" % (self.bin, env["PATH"])
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["FAKE_LIST"] = LISTING
        env.update(extra)
        return env

    def run_cli(self, *args, **extra):
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=self.env(**extra))

    def test_devices_lists_them_with_their_state(self):
        result = self.run_cli("devices")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Pixel 7", result.stdout)
        self.assertIn("connected now", result.stdout)

    def test_status_says_the_daemon_is_up(self):
        result = self.run_cli("status", FAKE_PIDOF="0")
        self.assertIn("daemon: running", result.stdout)

    def test_send_a_file_to_the_connected_phone(self):
        target = Path(self.dir) / "note.pdf"
        target.write_text("x")
        result = self.run_cli("send", str(target), "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--share", result.stdout)
        self.assertIn("1a2b3c4d5e6f7a8b", result.stdout)

    def test_sending_a_file_that_is_not_there(self):
        result = self.run_cli("send", str(Path(self.dir) / "gone.pdf"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no file at", result.stderr)

    def test_remote_explains_the_plugins(self):
        result = self.run_cli("remote", "Pixel 7")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("mousepad", result.stdout)
        self.assertIn("remotekeyboard", result.stdout)

    def test_missing_kdeconnect_is_explained(self):
        result = self.run_cli("devices", PATH="/usr/bin:/bin")
        self.assertEqual(result.returncode, 1)
        self.assertIn("kdeconnect", result.stderr)

    def test_arabic_output(self):
        result = self.run_cli("devices", LANGUAGE="ar")
        self.assertNotIn("connected now", result.stdout)


if __name__ == "__main__":
    unittest.main()
