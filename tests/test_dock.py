"""The dock's settings: the strip macOS has, expressed as defaults.

Dash to Dock is the component that draws our dock, so what can be changed from
here is what its schema offers: where the launcher sits, how a running
application is marked, and how translucent the strip is. What it does not offer
is magnification on hover, and no setting will produce it; that is recorded in
docs/dock.md next to the rest of the dock work.
"""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCK_OVERRIDE = ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient-dock.gschema.override"
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"


class TheDock(unittest.TestCase):
    """The dock's part of the same change, where it is a setting and not code."""

    def setUp(self):
        self.text = DOCK_OVERRIDE.read_text(encoding="utf-8")

    def section(self, name):
        out, inside = {}, False
        for line in self.text.splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                inside = stripped == "[%s]" % name
                continue
            if inside and stripped and not stripped.startswith("#"):
                key, _, value = stripped.partition("=")
                out[key.strip()] = value.strip()
        return out

    def test_the_launcher_is_at_the_left_end_in_both_sessions(self):
        for name in ("org.gnome.shell.extensions.dash-to-dock",
                     "org.gnome.shell.extensions.dash-to-dock:ubuntu"):
            self.assertEqual(self.section(name)["show-apps-at-top"], "true", name)

    def test_a_running_app_is_marked_with_a_dot(self):
        self.assertEqual(self.section("org.gnome.shell.extensions.dash-to-dock")
                         ["running-indicator-style"], "'DOTS'")

    def test_the_strip_is_translucent_and_the_opacity_is_a_token(self):
        tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
        opacity = self.section("org.gnome.shell.extensions.dash-to-dock")["background-opacity"]
        self.assertEqual(float(opacity), tokens["dock"]["background-opacity"])
        self.assertLess(float(opacity), 1.0)




if __name__ == "__main__":
    unittest.main()
