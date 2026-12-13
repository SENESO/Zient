"""The login screen: Wayland only, one picture, the same themes as the desktop.

The greeter is the first surface a person sees and the easiest one to forget,
because nobody looks at it while working. What is checked here is the part that
lives in this repository: GDM is configured rather than left to defaults, there
is no X session to fall back to, and the greeter draws the same background,
logo, icons and cursor as the session behind it.

What cannot be checked here: that GDM starts, that the greeter draws, and that
the handoff from the splash does not flash. Those need a booted image.
"""

import configparser
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
CUSTOM = EXTRA / "etc/gdm3/custom.conf"
GREETER = EXTRA / "etc/gdm3/greeter.dconf-defaults"
OVERRIDE = EXTRA / "usr/share/glib-2.0/schemas/99_zient.gschema.override"
PACKAGES = ROOT / "mkosi.conf.d"


class GdmSettings(unittest.TestCase):
    def setUp(self):
        self.config = configparser.ConfigParser()
        self.config.read_string(CUSTOM.read_text(encoding="utf-8"))

    def test_the_file_parses_and_says_what_it_must(self):
        self.assertEqual(self.config["daemon"].get("waylandenable"), "true")
        self.assertEqual(self.config["security"].get("disallowtcp"), "true")
        self.assertEqual(self.config["chooser"].get("allowroot"), "false")
        # Timed login stays off: it would sign the first person in after a
        # countdown without them asking, which is a different promise from the
        # image signing its own shipped account in.
        self.assertEqual(self.config["daemon"].get("timedloginenable"), "false")

    def test_the_image_signs_in_the_account_it_ships(self):
        # GDM cannot start a session without an account and the installer does
        # not run on a booted image, so the image carries one and signs it in.
        # Installing replaces it; see the note in the file itself.
        self.assertEqual(self.config["daemon"].get("automaticloginenable"), "true")
        self.assertEqual(self.config["daemon"].get("automaticlogin"), "zient")

    def test_the_postinst_creates_the_account_it_signs_in(self):
        body = (ROOT / "mkosi.postinst.chroot").read_text(encoding="utf-8")
        self.assertIn("useradd", body)
        self.assertIn("zient:zient", body)

    def test_wayland_is_stated_rather_than_inherited(self):
        # A default that changes upstream would reopen a session we never test.
        self.assertIn("WaylandEnable=true", CUSTOM.read_text(encoding="utf-8"))


class WaylandOnly(unittest.TestCase):
    def package_lines(self):
        for path in sorted(PACKAGES.glob("*.conf")):
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    yield path.name, line

    def test_no_x_server_is_installed(self):
        for name, line in self.package_lines():
            for package in ("xserver-xorg", "xorg", "xwayland", "gdm3-x11"):
                self.assertNotIn(package, line, "%s asks for %s" % (name, package))

    def test_no_x_session_is_shipped(self):
        self.assertFalse((EXTRA / "usr/share/xsessions").exists(),
                         "an X session file would offer a session we do not test")



class TheGreeterLooksLikeTheDesktop(unittest.TestCase):
    def keys(self, text, section):
        block = re.search(r"\[%s\]\n(.*?)(?:\n\[|\Z)" % re.escape(section), text, re.DOTALL)
        if not block:
            return {}
        return dict(re.findall(r"(?m)^([a-z-]+)='?([^'\n]+)'?$", block.group(1)))

    def test_the_greeter_uses_our_icon_and_cursor_theme(self):
        interface = self.keys(GREETER.read_text(encoding="utf-8"), "org/gnome/desktop/interface")
        self.assertEqual(interface.get("icon-theme"), "Zient")
        self.assertEqual(interface.get("cursor-theme"), "Zient")
        self.assertEqual(interface.get("color-scheme"), "prefer-dark")

    def test_the_greeter_text_setting_matches_the_desktop(self):
        interface = self.keys(GREETER.read_text(encoding="utf-8"), "org/gnome/desktop/interface")
        override = OVERRIDE.read_text(encoding="utf-8")
        self.assertIn("font-name='%s'" % interface["font-name"], override)

    def test_the_themes_it_names_are_installed(self):
        self.assertTrue((EXTRA / "usr/share/icons/Zient/index.theme").is_file())
        self.assertTrue((EXTRA / "usr/share/icons/Zient/cursors/index.theme").is_file())

    def test_the_logo_is_the_bare_mark_and_it_exists(self):
        logo = self.keys(GREETER.read_text(encoding="utf-8"), "org/gnome/login-screen")["logo"]
        self.assertTrue(logo.endswith("zient-mark.svg"))
        self.assertTrue((EXTRA / logo.lstrip("/")).is_file(), logo)


if __name__ == "__main__":
    unittest.main()
