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
        self.assertEqual(keys.profiles(), ["command", "windows"])
        self.assertEqual(keys.DEFAULT_PROFILE, "windows")
        self.assertEqual(keys.current(), "windows")

    def test_both_profiles_define_the_same_actions(self):
        windows = json.loads((PROFILE_DIR / "windows.json").read_text())
        command = json.loads((PROFILE_DIR / "command.json").read_text())
        self.assertEqual(sorted(windows["app"]), sorted(command["app"]))
        self.assertEqual(sorted(windows["desktop"]), sorted(command["desktop"]))

    def test_no_shortcut_is_defined_twice_in_a_profile(self):
        for name in keys.profiles():
            profile = json.loads((PROFILE_DIR / f"{name}.json").read_text())
            for section in ("app", "desktop"):
                # A binding may be a list (the input-source switch carries
                # every combo Windows uses), so flatten before comparing.
                found = [combo for value in profile[section].values()
                         for combo in (value if isinstance(value, list) else [value])]
                self.assertEqual(len(found), len(set(found)),
                                 f"{name}: {section} repeats a shortcut: {found}")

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
            self.assertTrue(keys.accel(action, "command").startswith("Cmd+"), action)
        self.assertEqual(keys.accel("edit.undo", "command"), "Cmd+Z")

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

    def test_the_mac_profile_moves_the_desktop_keys_too(self):
        windows = keys.load("windows")["desktop"]
        command = keys.load("command")["desktop"]
        self.assertEqual(sorted(windows), sorted(command),
                         "both profiles have to bind the same desktop actions")
        self.assertNotEqual(windows, command)


class Complete(unittest.TestCase):
    """The rule: a profile never promises a key that does nothing."""

    def test_both_profiles_name_the_same_actions(self):
        def actions(name):
            data = keys.load(name)
            return set(data["app"]) | set(data["desktop"]) | set(data.get("unavailable", {}))
        self.assertEqual(actions("windows"), actions("command"))

    def test_the_input_source_combos_are_reserved(self):
        """Windows switches language with Alt+Shift and layout with Super+Space.
        Both are in the profile, and both are reserved so no later change can
        quietly take either one for something else."""
        for combination in ("Alt+Shift", "Super+Space", "Shift+Alt", "Shift+Super+Space"):
            self.assertIn(combination, keys.SHELL_RESERVED, combination)
        self.assertEqual(keys.collisions("windows"), {})

    def test_nothing_takes_a_key_gnome_already_uses(self):
        """The launcher was bound to Super+Space, which is how people switch
        between Arabic and English. That is a worse bug than a missing
        shortcut, so it fails here rather than in someone's session."""
        for name in keys.profiles():
            self.assertEqual(keys.collisions(name), {}, "%s steals a GNOME key" % name)

    def test_the_input_source_switch_survives_both_profiles(self):
        windows = keys.load("windows")["desktop"]
        self.assertEqual(windows["desktop.input-source"], ["Alt+Shift", "Super+Space"])
        self.assertEqual(windows["desktop.input-source-backward"],
                         ["Shift+Alt", "Shift+Super+Space"])
        self.assertEqual(keys.load("command")["desktop"]["desktop.input-source"], ["Ctrl+Space"])
        self.assertEqual(keys.load("windows")["app"]["launcher.open"], "Super")
        self.assertEqual(keys.load("command")["app"]["launcher.open"], "Cmd+Space")

    def test_no_key_is_bound_twice_in_a_profile(self):
        for name in keys.profiles():
            self.assertEqual(keys.conflicts(name), {}, "%s has a conflict" % name)

    def test_every_desktop_action_has_somewhere_to_go(self):
        for name in keys.profiles():
            for action in keys.load(name)["desktop"]:
                self.assertIn(action, keys.DESKTOP_BINDINGS,
                              "%s is offered but nothing implements it" % action)

    def test_every_unavailable_action_says_why(self):
        for name in keys.profiles():
            missing = keys.unavailable(name)
            self.assertTrue(missing, "a profile with nothing unavailable is suspicious")
            for action, reason in missing.items():
                self.assertGreater(len(reason.split()), 8,
                                   "%s: the reason for %s is too thin" % (name, action))

    def test_everything_lists_both_kinds(self):
        rows = keys.everything("windows")
        self.assertEqual({row["status"] for row in rows}, {"implemented", "unavailable"})
        self.assertEqual(len(rows), len(keys.load("windows")["app"])
                         + len(keys.load("windows")["desktop"])
                         + len(keys.unavailable("windows")))

    def test_the_windows_bindings_he_listed_are_all_there(self):
        desktop = keys.load("windows")["desktop"]
        expected = {
            "desktop.show-desktop": "Super+D",
            "desktop.files": "Super+E", "desktop.settings": "Super+I",
            "desktop.lock": "Super+L", "desktop.run": "Super+R",
            "desktop.task-view": "Super+Tab", "desktop.snap-left": "Super+Left",
            "desktop.snap-right": "Super+Right", "desktop.snap-up": "Super+Up",
            "desktop.snap-down": "Super+Down", "desktop.workspace-left": "Super+Ctrl+Left",
            "desktop.workspace-right": "Super+Ctrl+Right", "desktop.app-1": "Super+1",
            "desktop.app-9": "Super+9", "desktop.displays": "Super+P",
            "desktop.screenshot-region": "Super+Shift+S", "desktop.switch-apps": "Alt+Tab",
            "desktop.close-window": "Alt+F4", "desktop.system-monitor": "Ctrl+Shift+Escape",
        }
        for action, combination in expected.items():
            self.assertEqual(desktop.get(action), combination, action)
        app = keys.load("windows")["app"]
        self.assertEqual(app["file.rename"], "F2")
        self.assertEqual(app["view.refresh"], "F5")

    def test_the_mac_bindings_he_listed_are_all_there(self):
        data = keys.load("command")
        self.assertEqual(data["app"]["launcher.open"], "Cmd+Space")
        expected = {"desktop.switch-apps": "Cmd+Tab",
                    "desktop.task-view": "Ctrl+Up", "desktop.close-window": "Cmd+W",
                    "desktop.minimize": "Cmd+M", "desktop.window-cycle": "Cmd+Backtick"}
        for action, combination in expected.items():
            self.assertEqual(data["desktop"].get(action), combination, action)
        self.assertEqual(data["app"]["app.quit"], "Cmd+Q")
        self.assertEqual(data["app"]["file.new"], "Cmd+N")
        self.assertEqual(data["app"]["app.preferences"], "Cmd+Comma")
        self.assertEqual(data["app"]["file.close"], "Cmd+W")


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
        command = {(menu["label"], item["id"]): item["keys"] for menu in pv.menus("command") for item in menu["items"]}
        self.assertEqual(sorted(windows), sorted(command))
        self.assertNotEqual(windows[("Edit", "undo")], command[("Edit", "undo")])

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
        result = self.run_cli("use", "command", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("would write /etc/dconf/db/local.d/00-zient-keys", result.stdout)
        self.assertIn("command.json", result.stdout)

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
