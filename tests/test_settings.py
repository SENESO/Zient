"""The decisions behind the Settings window.

The window needs a desktop and NetworkManager; these functions do not, and they
are where the answers live: whether the radio is on, what the status row says,
which networks are saved, which are in range, and who the sidebar's account row
is. The pane list is checked too, because a row that opens an empty pane is the
fault this window is meant not to have.
"""

import importlib.machinery
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "mkosi.extra/usr/lib/zient/settings/zientsettings.py"
WINDOW = ROOT / "mkosi.extra/usr/lib/zient/settings/zient-settings"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


zs = load_module("zientsettings", MODULE)


class FakeRun:
    """Answers one command with one stdout, the way nmcli would."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, argv, **kwargs):
        self.calls.append(argv)
        for needle, stdout in self.answers.items():
            if needle in " ".join(argv):
                return type("Result", (), {"stdout": stdout, "returncode": 0})()
        return type("Result", (), {"stdout": "", "returncode": 1})()


class TheWirelessState(unittest.TestCase):
    def test_the_radio_says_enabled_or_off(self):
        self.assertEqual(zs.wifi_radio(FakeRun({"radio wifi": "enabled\n"})), "enabled")
        self.assertTrue(zs.wifi_enabled(FakeRun({"radio wifi": "enabled\n"})))
        self.assertFalse(zs.wifi_enabled(FakeRun({"radio wifi": "disabled\n"})))

    def test_a_missing_daemon_is_unknown_and_not_a_crash(self):
        self.assertEqual(zs.wifi_radio(FakeRun({})), "unknown")
        self.assertEqual(zs.general_state(FakeRun({})), "unknown")

    def test_the_status_row_names_the_network_it_is_on(self):
        run = FakeRun({"radio wifi": "enabled\n",
                       "ACTIVE,SSID": "yes:Home\nno:Neighbour\n"})
        self.assertEqual(zs.active_ssid(run), "Home")
        self.assertEqual(zs.status_sentence(run), "Connected to Home")

    def test_a_wireless_radio_that_is_off_says_off(self):
        run = FakeRun({"radio wifi": "disabled\n"})
        self.assertEqual(zs.status_sentence(run), "Off")

    def test_a_cable_connection_is_not_called_wireless(self):
        run = FakeRun({"radio wifi": "enabled\n", "STATE": "connected\n"})
        self.assertEqual(zs.status_sentence(run), "Connected by cable")


class TheNetworkLists(unittest.TestCase):
    def test_only_wireless_connections_are_saved_networks(self):
        run = FakeRun({"connection show": "Home:802-11-wireless\nWired:802-3-ethernet\nCafe:802-11-wireless\n"})
        self.assertEqual(zs.known_networks(run), ["Home", "Cafe"])

    def test_a_colon_in_a_name_does_not_split_it(self):
        run = FakeRun({"connection show": "Flat:2:802-11-wireless\n"})
        self.assertEqual(zs.known_networks(run), ["Flat:2"])

    def test_networks_in_range_are_sorted_and_hidden_ones_dropped(self):
        # The last line is a hidden network: no SSID, so nobody can choose it.
        run = FakeRun({"device wifi list": " :Strong:88:WPA2\n :Weak:20:WPA2\n :Strong:80:WPA2\n ::40:WPA2\n"})
        found = zs.other_networks(run)
        self.assertEqual([name for name, _s, _c in found], ["Strong", "Weak"])
        self.assertEqual(found[0][1], 88)
        self.assertTrue(found[0][2])

    def test_an_open_network_is_not_marked_secured(self):
        run = FakeRun({"device wifi list": " :Cafe:70:--\n"})
        self.assertFalse(zs.other_networks(run)[0][2])

    def test_nothing_in_range_is_an_empty_list_not_a_crash(self):
        self.assertEqual(zs.other_networks(FakeRun({})), [])


class TheAccountRow(unittest.TestCase):
    def test_the_local_user_is_named_and_carries_our_label(self):
        account = zs.account()
        self.assertTrue(account["name"])
        self.assertEqual(account["detail"], "Zient Account")
        self.assertTrue(account["initials"])


class TheAppearance(unittest.TestCase):
    def test_the_mode_is_read_from_the_colour_scheme(self):
        run = FakeRun({"color-scheme": "'prefer-dark'"})
        self.assertEqual(zs.appearance_mode(run), "dark")
        run = FakeRun({"color-scheme": "'default'"})
        self.assertEqual(zs.appearance_mode(run), "light")

    def test_setting_the_mode_sets_the_scheme_and_the_theme_together(self):
        run = FakeRun({})
        zs.set_appearance("dark", run)
        written = [" ".join(call) for call in run.calls]
        self.assertTrue(any("color-scheme prefer-dark" in line for line in written), written)
        self.assertTrue(any("gtk-theme MacTahoe-Dark" in line for line in written), written)

    def test_the_accent_is_one_of_the_ones_the_pane_draws(self):
        self.assertEqual(zs.accent(FakeRun({"accent-color": "'teal'"})), "teal")
        self.assertEqual(zs.accent(FakeRun({"accent-color": "'nonsense'"})), "blue")
        with self.assertRaises(ValueError):
            zs.set_accent("nonsense", FakeRun({}))

    def test_a_wallpaper_is_set_for_both_schemes(self):
        run = FakeRun({})
        zs.set_wallpaper("/tmp/w.png", run)
        written = [" ".join(call) for call in run.calls]
        self.assertTrue(any("picture-uri file:///tmp/w.png" in line for line in written), written)
        self.assertTrue(any("picture-uri-dark file:///tmp/w.png" in line for line in written), written)


class ThePaneList(unittest.TestCase):
    def test_only_panes_that_work_are_listed(self):
        keys = [key for key, _title in zs.PANES]
        self.assertIn("wifi", keys)
        # The reference's rows for things this image does not have are not here,
        # and neither is a pane that would open empty.
        titles = " ".join(zs.pane_titles()).lower()
        self.assertNotIn("screen time", titles)
        self.assertNotIn("siri", titles)

    def test_every_listed_pane_has_its_own_tile(self):
        source = WINDOW.read_text(encoding="utf-8")
        for key, _title in zs.PANES:
            self.assertIn('"%s": (' % key, source,
                          "the sidebar would draw the fallback tile for %r" % key)

    def test_every_listed_pane_is_built_by_the_window(self):
        source = WINDOW.read_text(encoding="utf-8")
        for key, _title in zs.PANES:
            self.assertIn('add_named(self.%s_pane()' % key, source)


class TheWindow(unittest.TestCase):
    def setUp(self):
        self.source = WINDOW.read_text(encoding="utf-8")

    def test_it_does_not_use_libadwaita(self):
        # Adwaita draws its own header bar and its own controls whatever the
        # theme says; the wizard learned that the expensive way.
        self.assertNotIn("Adw", self.source)
        self.assertIn("gi.require_version(\"Gtk\", \"4.0\")", self.source)

    def test_the_lights_are_ours_and_inside_the_sidebar(self):
        self.assertIn('self.set_titlebar(Gtk.Box())', self.source)
        self.assertIn("Gtk.WindowHandle()", self.source)
        self.assertIn('add_css_class("zient-light")', self.source)

    def test_every_glyph_is_drawn_here(self):
        # No borrowed artwork: each mark is a path in this file.
        self.assertIn("def svg_texture(", self.source)
        self.assertIn("WIFI_MARK = (", self.source)
        self.assertIn("LOCK_MARK = (", self.source)
        self.assertIn("CHECK_MARK = (", self.source)
        # No borrowed artwork and no borrowed font: the note in the docstring
        # says so, and nothing here reads a file from the system's icon sets.
        for borrowed in (".icns", "SF-Pro", "sf-pro", "apple/", "Apple Inc"):
            self.assertNotIn(borrowed, self.source)
        self.assertIn("no Apple asset is used", self.source)

    def test_it_prints_what_it_would_show(self):
        self.assertIn("--print", self.source)


class TheCommandLine(unittest.TestCase):
    def test_it_answers_without_a_desktop(self):
        # --print is answered before GTK is imported, so the pane list and the
        # readings can be checked on a machine with no display.
        result = subprocess.run([sys.executable, str(WINDOW), "--print"],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("panes: Wi-Fi", result.stdout)
        self.assertIn("account:", result.stdout)


if __name__ == "__main__":
    unittest.main()
