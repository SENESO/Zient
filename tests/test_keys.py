"""Tests for the keyboard shortcut profiles and the menus built from them.

The requirement is concrete: Windows conventions by default, a Mac profile as
the alternative, both switchable, and every Zient app reading its shortcuts
from the same place.
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEYS_DIR = ROOT / "mkosi.extra/usr/lib/zient/keys"
PROFILE_DIR = ROOT / "mkosi.extra/usr/share/zient/keys/profiles"
SHIPPED_DCONF = ROOT / "mkosi.extra/etc/dconf/db/local.d/00-zient-keys"
PREVIEW_DIR = ROOT / "mkosi.extra/usr/lib/zient/preview"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


os.environ["ZIENT_KEYS_DIR"] = str(PROFILE_DIR)
keys = load("zientkeys", KEYS_DIR / "zientkeys.py")
pv = load("zientpreview", PREVIEW_DIR / "zientpreview.py")


class Profiles(unittest.TestCase):
    def test_there_are_two_profiles_and_windows_is_the_default(self):
        self.assertEqual(keys.profiles(), ["mac", "windows"])
        self.assertEqual(keys.DEFAULT_PROFILE, "windows")
        self.assertEqual(keys.current(), "windows")

    def test_both_profiles_define_the_same_actions(self):
        windows = json.loads((PROFILE_DIR / "windows.json").read_text())
        mac = json.loads((PROFILE_DIR / "mac.json").read_text())
        self.assertEqual(sorted(windows["app"]), sorted(mac["app"]))
        self.assertEqual(sorted(windows["desktop"]), sorted(mac["desktop"]))

    def test_no_shortcut_is_defined_twice_in_a_profile(self):
        for name in keys.profiles():
            profile = json.loads((PROFILE_DIR / f"{name}.json").read_text())
            for section in ("app", "desktop"):
                combinations = list(profile[section].values())
                self.assertEqual(len(combinations), len(set(combinations)),
                                 f"{name}: {section} repeats a shortcut: {combinations}")

    def test_the_windows_profile_has_the_shortcuts_he_asked_for(self):
        wanted = {
            "desktop.show-desktop": "Super+D",
            "desktop.files": "Super+E",
            "desktop.lock": "Super+L",
            "desktop.system-monitor": "Ctrl+Shift+Escape",
            "desktop.run": "Super+R",
            "desktop.snap-left": "Super+Left",
            "desktop.snap-right": "Super+Right",
            "desktop.switch-apps": "Alt+Tab",
            "desktop.close-window": "Alt+F4",
            "desktop.screenshot": "Print",
            "edit.copy": "Ctrl+C",
            "edit.paste": "Ctrl+V",
            "edit.cut": "Ctrl+X",
            "edit.undo": "Ctrl+Z",
        }
        for action, combination in wanted.items():
            self.assertEqual(keys.accel(action, "windows"), combination, action)

    def test_the_mac_profile_uses_command_for_app_actions(self):
        for action in ("edit.copy", "edit.paste", "edit.undo", "file.open", "file.save"):
            self.assertTrue(keys.accel(action, "mac").startswith("Cmd+"), action)
        self.assertEqual(keys.accel("edit.undo", "mac"), "Cmd+Z")

    def test_an_unknown_action_or_profile_says_so(self):
        with self.assertRaises(KeyError):
            keys.accel("edit.teleport")
        with self.assertRaises(ValueError):
            keys.load("amiga")

    def test_gtk_spelling(self):
        self.assertEqual(keys.gtk_accel("edit.copy", "windows"), "<Primary>c")
        self.assertEqual(keys.gtk_accel("desktop.files", "windows"), "<Super>e")
        self.assertEqual(keys.to_gtk("Ctrl+Shift+Escape"), "<Primary><Shift>Escape")
        self.assertEqual(keys.to_gtk("F11"), "F11")


class DesktopDefaults(unittest.TestCase):
    def test_the_shipped_dconf_file_is_the_windows_profile(self):
        """The file in the image must be what the profile says, or the default lies."""
        self.assertEqual(SHIPPED_DCONF.read_text(), keys.dconf_text("windows"))

    def test_the_dconf_fragment_carries_the_required_bindings(self):
        text = SHIPPED_DCONF.read_text()
        for expected in ("show-desktop=['<Super>d']", "panel-run-dialog=['<Super>r']",
                         "lock=['<Super>l']", "toggle-tiled-left=['<Super>Left']",
                         "toggle-tiled-right=['<Super>Right']"):
            self.assertIn(expected, text)
        self.assertIn("binding='<Super>e'", text)
        self.assertIn("binding='<Primary><Shift>Escape'", text)
        self.assertIn("command='zient-system-monitor'", text)

    def test_the_mac_profile_moves_only_the_app_shortcuts(self):
        windows = keys.load("windows")["desktop"]
        mac = keys.load("mac")["desktop"]
        self.assertEqual(windows, mac)


class Menus(unittest.TestCase):
    def test_the_five_windows_menus_are_there_in_order(self):
        labels = [menu["label"] for menu in pv.menus()]
        self.assertEqual(labels, ["File", "Edit", "View", "Tools", "Help"])

    def test_every_menu_has_items_and_every_item_has_a_shortcut(self):
        for menu in pv.menus():
            self.assertTrue(menu["items"], menu["label"])
            for item in menu["items"]:
                self.assertTrue(item["id"])
                self.assertTrue(item["accel"], f"{menu['label']}/{item['id']} has no accelerator")
                self.assertTrue(item["keys"])

    def test_the_same_menu_serves_both_profiles(self):
        windows = {(menu["label"], item["id"]): item["keys"] for menu in pv.menus("windows") for item in menu["items"]}
        mac = {(menu["label"], item["id"]): item["keys"] for menu in pv.menus("mac") for item in menu["items"]}
        self.assertEqual(sorted(windows), sorted(mac))
        self.assertNotEqual(windows[("Edit", "undo")], mac[("Edit", "undo")])

    def test_preview_actions_all_exist_in_the_profiles(self):
        for menu in pv.menus():
            for item in menu["items"]:
                keys.accel(item["action"])  # raises if the profile does not know it


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ)
        env["ZIENT_KEYS_DIR"] = str(PROFILE_DIR)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["ZIENT_KEYS_PROFILE"] = str(ROOT / "tests/.keys-profile-tmp")
        return subprocess.run([sys.executable, str(KEYS_DIR / "zient-keys"), *args],
                              capture_output=True, text=True, env=env)

    def test_list_marks_the_profile_in_force(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("* windows", result.stdout)

    def test_get_prints_one_shortcut(self):
        self.assertEqual(self.run_cli("get", "desktop.run").stdout.strip(), "Super+R")

    def test_use_prints_the_dconf_it_would_write(self):
        result = self.run_cli("use", "mac", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would write /etc/dconf/db/local.d/00-zient-keys", result.stdout)
        self.assertIn("mac.json", result.stdout)

    def test_an_unknown_profile_is_refused(self):
        result = self.run_cli("use", "plan9", "--dry-run")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no shortcut profile", result.stderr)

    def test_arabic_output(self):
        env = dict(os.environ)
        env["ZIENT_KEYS_DIR"] = str(PROFILE_DIR)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["LANGUAGE"] = "ar"
        result = subprocess.run([sys.executable, str(KEYS_DIR / "zient-keys"), "use", "plan9"],
                                capture_output=True, text=True, env=env)
        self.assertNotIn("no shortcut profile", result.stderr)


if __name__ == "__main__":
    unittest.main()
