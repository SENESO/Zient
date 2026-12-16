"""One screen from firmware to desktop.

The acceptance criterion in docs/boot-experience.md is measurable, and the
parts of it that live in this repository are checked here: no text on the
splash, one resolution through the handoff, one background for the splash, the
login screen and the desktop, and user switching left on.

What cannot be checked here is the only thing that really matters: whether the
transitions actually look like one screen on real hardware. That needs a booted
image, and docs/verification.md says so.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
SCRIPT = EXTRA / "usr/share/plymouth/themes/zient/zient.script"
GRUB = EXTRA / "etc/default/grub.d/zient.cfg"
GREETER = EXTRA / "etc/gdm3/greeter.dconf-defaults"
OVERRIDE = EXTRA / "usr/share/glib-2.0/schemas/99_zient.gschema.override"
DOC = ROOT / "docs/boot-experience.md"


class Splash(unittest.TestCase):
    def test_the_splash_shows_no_text(self):
        script = SCRIPT.read_text(encoding="utf-8")
        for call in ("SetMessageFunction", "Text(", "SetUpdateStatusFunction",
                     "SetKeyboardInputFunction"):
            self.assertNotIn(call, script, "the splash draws %s" % call)

    def test_the_splash_draws_the_mark_and_a_line(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('Image("logo.png")', script)
        self.assertIn('Image("pulse.png")', script)
        self.assertTrue((SCRIPT.parent / "logo.png").is_file())
        self.assertTrue((SCRIPT.parent / "pulse.png").is_file())


class OneResolution(unittest.TestCase):
    def test_the_kernel_keeps_the_mode_grub_picked(self):
        config = GRUB.read_text(encoding="utf-8")
        self.assertRegex(config, r"(?m)^GRUB_GFXPAYLOAD_LINUX=keep$")
        self.assertRegex(config, r"(?m)^GRUB_GFXMODE=")


class OneBackground(unittest.TestCase):
    def pictures(self, text):
        return set(re.findall(r"picture-uri(?:-dark)?='([^']+)'", text))

    def test_the_login_screen_draws_the_desktop_wallpaper(self):
        desktop = self.pictures(OVERRIDE.read_text(encoding="utf-8"))
        greeter = self.pictures(GREETER.read_text(encoding="utf-8"))
        self.assertTrue(desktop)
        self.assertEqual(greeter, desktop)

    def test_the_wallpaper_named_actually_exists(self):
        for uri in self.pictures(OVERRIDE.read_text(encoding="utf-8")):
            path = uri.replace("file://", "").lstrip("/")
            self.assertTrue((EXTRA / path).is_file(), uri)

    def test_the_login_screen_and_the_desktop_share_one_logo(self):
        override = OVERRIDE.read_text(encoding="utf-8")
        greeter = GREETER.read_text(encoding="utf-8")
        desktop_logo = re.search(r"\[org\.gnome\.login-screen\].*?logo='([^']+)'",
                                 override, re.DOTALL)
        greeter_logo = re.search(r"logo='([^']+)'", greeter)
        self.assertIsNotNone(desktop_logo)
        self.assertEqual(greeter_logo.group(1), desktop_logo.group(1))


class Switching(unittest.TestCase):
    def test_user_switching_is_not_locked_down(self):
        for path in (OVERRIDE, GREETER):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"disable-user-switching\s*=\s*true")


class TheCriterion(unittest.TestCase):
    def test_the_acceptance_criterion_is_written_down(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("black flash", doc)
        self.assertIn("resolution change", doc)
        for stage in ("Plymouth", "GRUB", "GDM", "fprintd"):
            self.assertIn(stage, doc, "the document does not mention %s" % stage)

    def test_the_roadmap_puts_this_before_the_third_shell_level(self):
        roadmap = (ROOT / "docs/roadmap.md").read_text(encoding="utf-8")
        self.assertIn("boot-experience.md", roadmap)
        self.assertLess(roadmap.index("Boot, login and lock experience"),
                        roadmap.index("Why before level 3"))


if __name__ == "__main__":
    unittest.main()
