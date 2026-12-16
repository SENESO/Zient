"""The menu bar: the top bar arranged the way macOS arranges it.

The shell draws this, and the shell needs a booted session, so no test here can
see the bar itself. What can be tested is every link before that point: the
metadata the shell reads, a JavaScript file that parses, the stylesheet rule
that makes the bar translucent, the uuid sitting in the enabled list beside
Ubuntu's own, and the Arabic catalogue compiled where the shell looks for it.
The photograph from the capture script is the test that it is right.
"""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UUID = "zient-menubar@zient"
EXT = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions" / UUID
DCONF = ROOT / "mkosi.extra/etc/dconf/db/local.d/10-zient-blur"
PO = ROOT / "locale/ar/LC_MESSAGES/zient-menubar.po"
DOC = ROOT / "docs/menubar.md"

# Every extension gnome-shell-ubuntu-extensions ships in resolute (13 December
# 2026). enabled-extensions is one list, so ours has to sit beside them.
UBUNTU_BUNDLE = [
    "ding@rastersoft.com",
    "ubuntu-appindicators@ubuntu.com",
    "tiling-assistant@ubuntu.com",
    "snapd-prompting@canonical.com",
    "snapd-search-provider@canonical.com",
]

SOURCE = (EXT / "extension.js").read_text(encoding="utf-8")
STYLESHEET = (EXT / "stylesheet.css").read_text(encoding="utf-8")


def dconf_section(name):
    out, inside = {}, False
    for line in DCONF.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            inside = stripped == "[%s]" % name
            continue
        if inside and stripped and not stripped.startswith("#"):
            key, _, value = stripped.partition("=")
            out[key.strip()] = value.strip()
    return out


class TheExtension(unittest.TestCase):
    def test_it_sits_where_the_shell_looks(self):
        self.assertTrue((EXT / "metadata.json").is_file())
        self.assertTrue((EXT / "extension.js").is_file())

    def test_the_metadata_matches_the_directory_and_runs_on_50(self):
        meta = json.loads((EXT / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["uuid"], UUID)
        self.assertEqual(EXT.name, UUID)
        self.assertIn("50", meta["shell-version"])
        self.assertIn("user", meta["session-modes"])
        self.assertEqual(meta["gettext-domain"], "zient-menubar")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_javascript_parses(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "extension.mjs"
            copy.write_text(SOURCE, encoding="utf-8")
            result = subprocess.run(["node", "--check", str(copy)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr[-800:])

    def test_it_is_an_extension_with_both_halves(self):
        self.assertIn("export default class", SOURCE)
        self.assertIn("extends Extension", SOURCE)
        self.assertIn("enable()", SOURCE)
        self.assertIn("disable()", SOURCE)

    def test_it_puts_back_what_it_moved(self):
        # A bar that hides the pill and moves the clock has to undo both, or
        # switching the extension off leaves a desktop with no clock.
        self.assertIn("_restoreClock", SOURCE)
        self.assertIn("_restoreWorkspacePill", SOURCE)
        self.assertIn("remove_style_class_name('zient-menubar')", SOURCE)
        self.assertIn("this._tracker.disconnect", SOURCE)

    def test_the_application_menu_reads_the_focused_application(self):
        self.assertIn("Shell.WindowTracker.get_default()", SOURCE)
        self.assertIn("notify::focus-app", SOURCE)
        self.assertIn("addToStatusArea(ROLE, this._appMenu, 0, 'left')", SOURCE)

    def test_the_name_comes_from_the_desktop_entry_not_the_id(self):
        # Shell.App.get_name() returns the id when the shell could not match the
        # window to an installed entry, and run 101 showed exactly that:
        # "io.calamares.calamares" where "Installer" belongs. The bar resolves
        # the entry itself rather than showing whatever the tracker handed it.
        self.assertIn("_displayName()", SOURCE)
        self.assertIn("Gio.DesktopAppInfo.new", SOURCE)
        self.assertIn("get_startup_wm_class", SOURCE)
        self.assertIn("no desktop entry for", SOURCE)
        self.assertNotIn("this._app.get_name()", SOURCE)

    def test_the_clock_is_appended_not_pushed_to_the_front(self):
        # The clock is appended to the right cluster rather than inserted at its
        # front, so it lands after the control centre as the reference has it.
        self.assertIn("Main.panel._rightBox.add_child(container);", SOURCE)
        self.assertNotIn("insert_child_at_index(container, 0)", SOURCE)

    def test_the_right_side_is_the_reference_s_four_items(self):
        # Golden Gate's capture, measured: battery when there is one, wifi,
        # control centre, clock. No volume (it lives in Control Centre), no
        # input source (only shown when more than one layout is enabled), and
        # no Spotlight item at all - the last thing on the bar is the clock.
        self.assertNotIn("zient-volume", SOURCE)
        self.assertNotIn("zient-input", SOURCE)
        self.assertNotIn("_addSearch", SOURCE)
        self.assertNotIn("system-search-symbolic", SOURCE)
        self.assertIn("zient-wifi", SOURCE)
        self.assertIn("zient-control", SOURCE)

    def test_the_status_glyphs_are_the_reference_s_size_and_ours(self):
        # The reference's drawn shape is 11.5 to 13 points, and the glyph fills
        # its own box, so the box is 16: drawing a full-box glyph at 13 made a
        # caret where a Mac has a wifi fan (run 178's frame). Every one of them
        # is a file our own theme carries, so none can fall back to a
        # placeholder.
        self.assertIn("icon_size: 16", SOURCE)
        theme = ROOT / "mkosi.extra/usr/share/icons/Zient"
        for icon in ("network-wireless-symbolic",
                     "battery-symbolic",
                     "io.zient.ControlCentre-symbolic"):
            self.assertIn(icon, SOURCE)
            self.assertTrue(list(theme.rglob(icon + ".svg")), icon)
        # The battery is drawn only on a machine that has one.
        self.assertIn("_hasBattery()", SOURCE)
        self.assertIn("/sys/class/power_supply/", SOURCE)
        # The order is one list, written after everything is added.
        self.assertIn("_orderRightBox()", SOURCE)
        self.assertIn("set_child_at_index(child, index)", SOURCE)

    def test_the_bar_is_translucent_and_the_name_is_bold(self):
        self.assertIn("#panel.zient-menubar", STYLESHEET)
        self.assertRegex(STYLESHEET, r"background-color:\s*rgba\(")
        # The panel is named in the selector: the shell theme's own rule for a
        # panel button's label is more specific than a bare class, and with a
        # bare class every title on the bar came out at one weight (01:19 frame).
        self.assertRegex(STYLESHEET,
                         r"#panel\s+\.zient-appmenu-name\s*\{[^}]*font-weight:\s*700")

    def test_the_menus_come_from_the_window_actions(self):
        # Edit and View exist because the focused window publishes the actions
        # behind them, and the doc has to say where they come from.
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("org.gtk.Actions", doc)
        self.assertIn("org.gtk.Menus", doc)

    def test_edit_and_view_are_built_from_what_is_offered(self):
        for action in ("text.undo", "text.redo", "clipboard.cut", "clipboard.copy",
                       "clipboard.paste", "selection.select-all",
                       "view-all", "view-installed", "view-updates", "focus-search"):
            self.assertIn("'%s'" % action, SOURCE, action)
        # Nothing is offered that the window did not say it has.
        self.assertIn("names.includes(action)", SOURCE)

    def test_an_application_with_no_actions_gets_no_menus(self):
        # The callback is skipped when the focus moved, and an empty answer
        # adds nothing: both are the guard against a dead menu.
        self.assertIn("if (this._app !== app || !this._menus)", SOURCE)
        self.assertIn("if (edit.length)", SOURCE)
        self.assertIn("if (view.length)", SOURCE)


class TheDefault(unittest.TestCase):
    def test_the_bar_is_unites_and_ours_is_out_of_the_session(self):
        # The bar is Unite now: a maintained extension that puts the focused
        # application's menus in the panel beats our copy of the same idea, and
        # it declares support for GNOME 50. Our menubar stays in the tree and
        # out of the session, so a frame that says Unite cannot reach the
        # measurements can bring it back with one line.
        value = dconf_section("org/gnome/shell")["enabled-extensions"]
        enabled = re.findall(r"'([^']+)'", value)
        self.assertIn("unite@hardpixel.eu", enabled)
        self.assertNotIn(UUID, enabled)
        for uuid in UBUNTU_BUNDLE:
            self.assertIn(uuid, enabled, "%s would stop being enabled" % uuid)
        disabled = dconf_section("org/gnome/shell").get("disabled-extensions", "")
        self.assertIn(UUID, disabled)

    def test_the_catalogue_has_every_string_the_extension_asks_for(self):
        body = PO.read_text(encoding="utf-8")
        for msgid in ("Application menu", "New Window", "Quit", "File", "Window",
                      "Close Window", "Minimize", "Zoom", "Full Screen",
                      "Edit", "View", "Undo", "Redo", "Cut", "Copy", "Paste",
                      "Select All", "All apps", "Installed", "Updates", "Search"):
            self.assertIn('msgid "%s"' % msgid, body)

    def test_each_one_is_actually_translated(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "po2mo_menubar", ROOT / "tools/po2mo.py")
        po2mo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(po2mo)
        entries = po2mo.parse_po(PO.read_text(encoding="utf-8"))
        for msgid in ("Application menu", "New Window", "Quit", "File", "Window",
                      "Close Window", "Minimize", "Zoom", "Full Screen"):
            translated = entries.get(msgid, "")
            self.assertTrue(translated, msgid)
            self.assertRegex(translated, r"[\u0600-\u06ff]", msgid)

    def test_the_compiled_catalogue_is_where_the_shell_reads_it(self):
        self.assertTrue((EXT / "locale/ar/LC_MESSAGES/zient-menubar.mo").is_file())
        self.assertTrue((ROOT / "mkosi.extra/usr/share/locale/ar/LC_MESSAGES/zient-menubar.mo").is_file())


if __name__ == "__main__":
    unittest.main()
