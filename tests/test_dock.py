"""The dock's settings: the strip macOS has, expressed as defaults.

Dash to Dock is the component that draws our dock, so what can be changed from
here is what its schema offers: where the launcher sits, how a running
application is marked, and how translucent the strip is. What it does not offer
is magnification on hover, and no setting will produce it; that is recorded in
docs/dock.md next to the rest of the dock work.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCK_OVERRIDE = ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient-dock.gschema.override"
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
UUID = "zient-dock@zient"
EXT = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions" / UUID
DCONF = ROOT / "mkosi.extra/etc/dconf/db/local.d/10-zient-blur"
PO = ROOT / "locale/ar/LC_MESSAGES/zient-dock.po"
DOC = ROOT / "docs/dock.md"
SOURCE = (EXT / "extension.js").read_text(encoding="utf-8")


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




class TheExtension(unittest.TestCase):
    def test_the_metadata_matches_the_directory_and_runs_on_50(self):
        meta = json.loads((EXT / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["uuid"], UUID)
        self.assertEqual(EXT.name, UUID)
        self.assertIn("50", meta["shell-version"])
        self.assertIn("user", meta["session-modes"])
        self.assertEqual(meta["gettext-domain"], "zient-dock")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_javascript_parses(self):
        for name in ("extension.js", "magnify.js"):
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "check.mjs"
                copy.write_text((EXT / name).read_text(encoding="utf-8"), encoding="utf-8")
                result = subprocess.run(["node", "--check", str(copy)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, "%s: %s" % (name, result.stderr[-600:]))

    def test_it_is_the_only_dock_enabled(self):
        # Run 101's frame showed two strips, one inside the other: Ubuntu's Dash
        # to Dock and ours, both enabled. The answer then was to keep ours and
        # switch theirs off. On 16 December the user asked for Mac by any means
        # with any tools, so the answer is the other way round: the dock is
        # Ubuntu's Dash to Dock, configured in 10-zient-blur, and our strip is
        # retired. Still one dock - only the side changed - and this test now
        # guards that both never come back at once.
        value = dict(line.split("=", 1) for line in
                     DCONF.read_text(encoding="utf-8").splitlines()
                     if line.startswith("enabled-extensions"))["enabled-extensions"]
        enabled = [part.strip().strip("'") for part in value.strip("[]").split(",")]
        self.assertNotIn(UUID, enabled)
        self.assertIn("ubuntu-dock@ubuntu.com", enabled)
        self.assertNotIn("manualhide", SOURCE)

    def test_the_running_dot_fits_inside_the_strip(self):
        # The dot lives under the icon inside the button; a button as tall as the
        # icon alone pushes it out through the strip's bottom edge (run 101).
        self.assertIn("button.set_size(BASE, BASE + DOT)", SOURCE)

    def test_the_strip_sits_the_bottom_margin_above_the_edge(self):
        # Working the height out by hand counted the stylesheet's vertical
        # padding once in the size and again in the placement, and run 159's
        # frame showed the strip's bottom 5px above the screen edge instead of
        # the 12 BOTTOM asks for. The height has to come from the box.
        self.assertIn("get_preferred_height(-1)", SOURCE)
        self.assertIn("monitor.y + monitor.height - BOTTOM - height", SOURCE)
        self.assertNotIn("set_height(height)", SOURCE)

    def test_our_dock_is_disabled_not_merely_absent_from_the_list(self):
        # Run 159's session.txt showed ubuntu-dock@ubuntu.com enabled at runtime
        # although 10-zient-blur left it out of enabled-extensions. The same
        # happens to ours in reverse: Ubuntu's bundle comes back at first login,
        # so an extension that is merely absent from the list can still load.
        # disabled-extensions is the shell's own switch and it wins.
        body = DCONF.read_text(encoding="utf-8")
        self.assertRegex(body, r"disabled-extensions=\[[^\]]*'zient-dock@zient'")
        self.assertIn("disableExtension", SOURCE)
        # Run 160's frame had no dock at all: ExtensionState is not exported by
        # the extension module this file imports, and importing a name that is
        # not there is a link error, so the module never loaded.
        imported = [line for line in SOURCE.splitlines() if line.startswith("import {Extension")]
        self.assertEqual(len(imported), 1)
        self.assertNotIn("ExtensionState", imported[0])

    def test_the_trash_sits_behind_a_divider_with_both_states(self):
        # Run 161's frame had no trash at all: the one in run 159 belonged to
        # Ubuntu's dock, which sat behind ours. Ours draws its own, behind a
        # divider, and says whether it is empty - a full trash that looks empty
        # is a lie about the only thing this item is for.
        self.assertIn("_addTrash()", SOURCE)
        self.assertIn("zient-dock-divider", SOURCE)
        self.assertIn("'user-trash-symbolic'", SOURCE)
        self.assertIn("'user-trash-full-symbolic'", SOURCE)
        self.assertIn("trash:///", SOURCE)
        icons = ROOT / "mkosi.extra/usr/share/icons/Zient"
        for name in ("user-trash-symbolic", "user-trash-full-symbolic"):
            self.assertTrue(list(icons.rglob(name + ".svg")), name)

    def test_launchpad_is_a_plate_at_the_icon_size(self):
        # A 55% symbolic glyph beside the plates read as an icon-shaped hole.
        self.assertIn("icon_name: 'io.zient.Launchpad'", SOURCE)
        self.assertNotIn("view-grid-symbolic", SOURCE)

    def test_the_launcher_opens_the_apps_view_window(self):
        # The launcher opens the Apps view, which is a toplevel window of ours
        # rather than the shell's paged grid: an actor inside the shell was
        # photographed as an unchanged desktop in four runs, and the reference's
        # surface is a window.
        self.assertIn("'zient-appsview'", SOURCE)
        self.assertIn("log('zient-dock: launcher clicked')", SOURCE)
        self.assertNotIn("showAppsButton", SOURCE)

    def test_the_launcher_says_which_fault_it_hit(self):
        # Run 244's click drew nothing and left no line in the journal, so a
        # click that never reached the button and a spawn that threw were
        # indistinguishable. The click is answered before the spawn now, and the
        # child's output comes back through a pipe instead of the shell's stderr:
        # a GTK app that died on import says so in a line a capture can read.
        self.assertIn("log('zient-dock: launcher clicked')", SOURCE)
        self.assertIn("Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE", SOURCE)
        self.assertIn("communicate_utf8_async", SOURCE)
        self.assertIn("/usr/lib/zient/appsview/zient-appsview", SOURCE)

    def test_it_is_hidden_while_the_overview_is_up(self):
        self.assertIn("Main.overview.connect('showing'", SOURCE)
        self.assertIn("Main.overview.connect('hidden'", SOURCE)

    def test_the_arabic_catalogue_ships_where_the_shell_looks(self):
        body = PO.read_text(encoding="utf-8")
        self.assertIn('msgid "Launchpad"', body)
        self.assertRegex(body, r"msgstr \"[\u0600-\u06ff]")
        self.assertTrue((EXT / "locale/ar/LC_MESSAGES/zient-dock.mo").is_file())
        self.assertTrue((ROOT / "mkosi.extra/usr/share/locale/ar/LC_MESSAGES/zient-dock.mo").is_file())

    def test_the_doc_says_what_it_does_not_do(self):
        text = DOC.read_text(encoding="utf-8").lower()
        for gap in ("reorder", "preview", "monitor"):
            self.assertIn(gap, text)


class TheMagnification(unittest.TestCase):
    """The study's numbers, checked as arithmetic: no shell needed."""

    @classmethod
    def setUpClass(cls):
        if not shutil.which("node"):
            raise unittest.SkipTest("node not installed")
        cls.tmp = tempfile.TemporaryDirectory()
        work = Path(cls.tmp.name)
        shutil.copy(EXT / "magnify.js", work / "magnify.mjs")
        harness = work / "harness.mjs"
        harness.write_text("""
import {scaleFor, magnified, stripWidth} from './magnify.mjs';

const pointer = 12 + 3 * (48 + 8) + 24;
console.log(JSON.stringify({
    peak: scaleFor(0),
    one: scaleFor(1),
    two: scaleFor(2),
    three: scaleFor(3),
    far: scaleFor(10),
    seven: magnified(7, pointer, 48, 8, 12),
    widthSeven: stripWidth(7, 48, 8, 12),
    widthNone: stripWidth(0, 48, 8, 12),
}));
""", encoding="utf-8")
        result = subprocess.run(["node", str(harness)], capture_output=True, text=True)
        if result.returncode != 0:
            raise AssertionError(result.stderr[-800:])
        cls.measured = json.loads(result.stdout)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_peak_is_the_studys_1_4(self):
        self.assertAlmostEqual(self.measured["peak"], 1.4, places=3)

    def test_it_falls_off_to_nothing_at_three_neighbours(self):
        self.assertAlmostEqual(self.measured["three"], 1.0, places=3)
        self.assertAlmostEqual(self.measured["far"], 1.0, places=3)

    def test_the_falloff_never_goes_back_up(self):
        values = [self.measured[k] for k in ("peak", "one", "two", "three", "far")]
        self.assertEqual(values, sorted(values, reverse=True))

    def test_the_icon_under_the_pointer_stays_under_it(self):
        seven = self.measured["seven"]
        self.assertEqual(seven["nearest"], 3)
        self.assertEqual(seven["widths"][3], 67)          # 48 * 1.4, rounded
        self.assertEqual(seven["widths"][0], 48)          # three away: at rest
        self.assertNotEqual(seven["offset"], 0, "the strip has to move to keep the icon still")

    def test_the_strip_is_as_wide_as_its_icons(self):
        self.assertEqual(self.measured["widthSeven"], 7 * 48 + 6 * 8 + 24)
        self.assertEqual(self.measured["widthNone"], 24)


if __name__ == "__main__":
    unittest.main()


class TheDockIsReadableOverAWindow(unittest.TestCase):
    """Run 111's blur frame: the words of the window behind the dock read
    straight through it. Blur my Shell's dash component cannot help, because it
    hooks Ubuntu's dash and zient-dock hides that dash."""

    CSS = (ROOT / "mkosi.extra/usr/share/gnome-shell/extensions/zient-dock@zient/stylesheet.css")

    def test_the_strip_is_opaque_enough_to_keep_words_out(self):
        import re
        text = self.CSS.read_text(encoding="utf-8")
        block = text[text.index(".zient-dock {"):]
        block = block[:block.index("}")]
        match = re.search(r"background-color:\s*rgba\([^,]+,[^,]+,[^,]+,\s*([0-9.]+)\)", block)
        self.assertIsNotNone(match, block)
        self.assertGreaterEqual(float(match.group(1)), 0.80)

class TheDockMasksItsOwnIcons(unittest.TestCase):
    """One plate for every tile, drawn by the dock.

    An application that ships a square icon will never apply our mask, so the
    mask cannot live in the icon theme alone: the 01:19 guest frame has one tile
    at 42x42 with a filled fraction of 0.961 among six at 48x48 and 0.90.
    """

    SOURCE = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions/zient-dock@zient/extension.js"

    def test_every_app_tile_goes_through_the_mask(self):
        source = self.SOURCE.read_text(encoding="utf-8")
        self.assertIn("_maskedIcon(app, BASE)", source)
        self.assertNotIn("const icon = app.create_icon_texture(BASE);", source)

    def test_the_plate_is_the_same_shape_as_the_icon_theme_plate(self):
        # One shape, measured from the artwork we ship: the dock's clip and the
        # masker's plate are the same number, and this is what keeps them so.
        import importlib.util, re
        source = self.SOURCE.read_text(encoding="utf-8")
        dock = float(re.search(r"SQUIRCLE_EXPONENT = ([\d.]+)", source).group(1))
        spec = importlib.util.spec_from_file_location("iconplate", ROOT / "tools/iconplate.py")
        plate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(plate)
        self.assertEqual(dock, plate.MEASURED_EXPONENT)
        # Measured off MacTahoe's own tiles at 256 px, and recorded there with the
        # files: the corner run is 22.8% of the plate's side at an inset of 0.062.
        self.assertAlmostEqual(plate.MEASURED_EXPONENT, 5.0, places=2)
        # And the dock draws the plate at the same size inside the tile, or its
        # tiles sit 14% larger than the grid's.
        self.assertIn("const PLATE_SIDE = 0.875;", self.SOURCE.read_text(encoding="utf-8"))

    def test_an_icon_that_cannot_be_masked_says_so(self):
        source = self.SOURCE.read_text(encoding="utf-8")
        self.assertIn("drawn unmasked", source)
        self.assertIn("could not mask", source)

class TheIconAudit(unittest.TestCase):
    """The dock's icon audit has to leave evidence in two places.

    Run 49711855874 reached journal-early before the lock and still published an
    icons-journal.txt with zero lines, while the dock's other log lines were in
    the journal: something between enable() and the audit's first line goes
    missing, and a list that depends on one channel cannot say which. The audit
    now says when it is scheduled and when it starts, and writes its lines to a
    file in the capture share as well as to the journal.
    """

    def setUp(self):
        self.body = (ROOT / "mkosi.extra/usr/share/gnome-shell/extensions/zient-dock@zient/extension.js"
                     ).read_text(encoding="utf-8")

    def test_it_says_that_it_was_scheduled_and_that_it_started(self):
        self.assertIn("zient-icons: audit scheduled", self.body)
        self.assertIn("zient-icons: audit running", self.body)
        # Scheduled from enable(), so a missing "scheduled" line means the
        # extension's own enable did not run, and a scheduled line without a
        # running one means the timeout never fired.
        enable = self.body.split("enable() {", 1)[1].split("this._dock = new ZientDock()", 1)[0]
        self.assertIn("audit scheduled", enable)

    def test_the_name_index_walks_below_the_theme_root(self):
        # Run 49739409165 logged "0 icon names read from the Zient theme on disk":
        # the icons sit at scalable/apps/x.svg, two levels down, and a one-level
        # listing found nothing.
        text = self.body
        self.assertIn("const walk = (file, depth) =>", text)
        self.assertIn("depth > 3", text)
        self.assertIn("walk(file.get_child(name), depth + 1)", text)
        self.assertIn("walk(Gio.File.new_for_path(root), 0)", text)

        # Run 49716499647 logged "audit scheduled" and "audit running" and then
        # nothing: no per-app line, no failure line, no file. The one statement
        # between them that was not inside a try was the loop over the apps, so
        # the count comes first and the loop is wrapped.
        self.assertIn("app system returned", self.body)
        self.assertIn("could not walk the applications", self.body)
        audit = self.body.split("_auditIcons() {", 1)[1]
        count_at = audit.index("app system returned")
        loop_at = audit.index("for (const app of apps)")
        self.assertLess(count_at, loop_at)

    def test_it_writes_the_lines_to_a_file_as_well_as_the_journal(self):
        self.assertIn("icons-audit.txt", self.body)
        self.assertIn("GLib.file_set_contents", self.body)
        self.assertIn("/run/zient-share", self.body)
        self.assertIn("lines.push(", self.body)
        self.assertIn("resolved=${resolved ? 'yes' : 'no'}", self.body)

    def test_the_audit_is_a_method_of_the_extension_it_is_called_on(self):
        # Run 49723803380 logged the answer the whole night was waiting for:
        # "JS ERROR: TypeError: this._auditIcons is not a function". The method
        # had been written into the dock's own class, and enable() calls it on the
        # extension, so the timeout ran, logged "audit running", and threw. It
        # belongs to the class whose enable() calls it, and this test says so.
        text = self.body
        extension = text.index("class ZientDockExtension")
        dock = text.index("class ZientDock {")
        audit = text.index("_auditIcons() {")
        self.assertLess(extension, audit)
        self.assertLess(audit, dock, "_auditIcons is a method of the wrong class")
        # And the call site is the extension's own enable().
        enable = text[extension:text.index("    _unloadUbuntuDock() {")]
        self.assertIn("this._auditIcons()", enable)

    def test_the_icon_theme_is_asked_for_in_the_way_this_shell_answers(self):
        # Run 49727482500 logged "no icon theme to audit with: TypeError:
        # (intermediate value).IconTheme.get_default is not a function". GNOME 50
        # has no St.IconTheme.get_default, and the same call was in the dock's own
        # masking path, where the failure was swallowed and produced unmasked
        # artwork instead of a plate.
        text = self.body
        self.assertIn("function iconTheme()", text)
        self.assertIn("function lookupIcon(theme, name, size)", text)
        # The modern spelling comes first, and the old one is guarded.
        modern = text.index("St.Settings.get().icon_theme")
        old = text.index("typeof St.IconTheme.get_default === 'function'")
        self.assertLess(modern, old)
        # Exactly one place still spells it, the guarded fallback inside the
        # helper: no call site reaches for it directly.
        # One line still spells it: the guarded fallback, whose label names it too.
        self.assertEqual(text.count("St.IconTheme.get_default()"), 2, text.count("St.IconTheme.get_default()"))
        self.assertIn("if (typeof St.IconTheme.get_default === 'function')", text)
        self.assertIn("const theme = iconTheme().theme;", text)
        self.assertIn("index.names.has(candidate)", text)
        self.assertIn("lookupIcon(theme, name, size)", text)
        # And the audit says how many names it read and from which theme.
        self.assertIn("icon names read from the ${index.theme} theme on disk", text)

    def test_the_overview_names_what_it_draws(self):
        # Two blank cards sit under the search field in every grid frame: about
        # 190x115, no label, filled with the wallpaper's gradient. They are not
        # workspace thumbnails - workspacesView.js gives ThumbnailsBox opacity 0
        # and scale 0.5 in APP_GRID - so the frame has to be asked what they are.
        text = self.body
        self.assertIn("function overviewTree()", text)
        self.assertIn("function writeOverviewTree(tag)", text)
        self.assertIn("overview-tree.txt", text)
        self.assertIn("global.get_window_actors()", text)
        self.assertIn("Main.overview.connectObject('showing'", text)
        # Written where the capture picks it up, and small enough to read: an
        # actor below 100x60 is a label or a glyph.
        self.assertIn("actor.width >= 100 && actor.height >= 60", text)
        self.assertIn("'/run/zient-share', 'overview-tree.txt'", text)
        # Run 49752777790 wrote "overview: visible / no state" and then nothing:
        # the walk started at Main.overview, which is the delegate and not an
        # actor, so it had no get_children and no width. The actor is the layout
        # manager's overview group, and each showing is appended rather than
        # replacing the file, because the first showing of a run has no windows.
        self.assertIn("Main.layoutManager?.overviewGroup", text)
        self.assertIn("depth <= 2", text)
        self.assertIn("append_to(Gio.FileCreateFlags.NONE, null)", text)
        # The grid's order is printed too, with the key that can override it:
        # the frame's order is not the one appDisplay.js says it sorts to.
        self.assertIn("app-picker-layout", text)
        self.assertIn("grid: ${items.size} items in the display's map", text)

    def test_the_app_info_is_asked_for_in_the_way_this_shell_answers(self):
        # Run 49745531680 read 258 names off the disk and then logged
        # "desktop=none icon=none resolved=no" on all 73 applications:
        # app.app_info is undefined for every Shell.App on GNOME 50, so a correct
        # index resolved nothing. The dock's mask read the same property, and the
        # same run logged "no artwork found for org.gnome.Nautilus.desktop, drawn
        # unmasked" 19 times. One helper, both callers, and the entry on disk is
        # the answer of last resort.
        text = self.body
        self.assertIn("function appInfo(app)", text)
        self.assertNotIn("const info = app.app_info;", text)
        self.assertEqual(text.count("const info = appInfo(app);"), 2,
                         text.count("const info = appInfo(app);"))
        method = text.index("typeof app.get_app_info === 'function'")
        prop = text.index("if (app.app_info)", method)
        disk = text.index("Gio.DesktopAppInfo.new(app.get_id())", prop)
        self.assertLess(method, prop)
        self.assertLess(prop, disk)

    def test_the_audit_reads_the_names_from_disk_rather_than_asking_the_shell(self):
        # Two spellings of the shell's lookup API answered "none" on GNOME 50 -
        # run 49730943940 logged "theme from none" and "neither St.Settings nor
        # St.IconTheme answered". The audit's question is whether a name resolves
        # to a file, so it reads the files.
        text = self.body
        self.assertIn("function themeIconNames()", text)
        self.assertIn("org.gnome.desktop.interface", text)
        self.assertIn("icon-theme", text)
        self.assertIn("icon names read from the ${index.theme} theme on disk", text)
        audit = text.split("_auditIcons() {", 1)[1].split("_addApp(app) {", 1)[0]
        self.assertIn("index.names.has(candidate)", audit)
        self.assertIn("index.names.size === 0", audit)

    def test_the_plate_loads_the_file_when_the_shell_answers_nothing(self):
        # Run 49752777790 fixed app_info and the audit resolved 60 of 73 names,
        # while the dock still logged "no artwork found ... drawn unmasked" seven
        # times: the names were right and lookupIcon() against the shell's St
        # theme answered nothing. The files are on disk, so the plate loads one.
        text = self.body
        self.assertIn("function iconFileMap()", text)
        self.assertIn("function iconFileFor(names)", text)
        self.assertIn("iconFileFor(gicon.get_names())", text)
        self.assertIn("GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, true)", text)
        # A line per tile with the file it was drawn from, so the run proves it.
        self.assertIn("plate from ${source}", text)
        mask = text.split("_maskedIcon(app, size) {", 1)[1].split("_masked = ", 1)[0]
        fallback = mask.index("iconFileFor(gicon.get_names())")
        giveup = mask.index("no artwork found")
        self.assertLess(fallback, giveup, "the disk has to be tried before giving up")


class OurOwnIconsAreNotPlated(unittest.TestCase):
    """The dock's plate is for bare artwork, not for icons already on our canvas.

    Every one of our icons is drawn on the Zient canvas - a bare object at its
    macOS parent's extent, or a plate where macOS itself uses one. The dock's
    masker draws each application's artwork into the plate silhouette and scales
    it to 87.5% first, so plating ours shrank them and cut their corners with the
    plate clip: the same icon came out smaller in the dock than in the grid.
    """

    def setUp(self):
        self.body = (EXT / "extension.js").read_text()

    def test_our_own_names_skip_the_plate(self):
        mask = self.body.split("_maskedIcon(app, size) {", 1)[1].split("_masked = ", 1)[0]
        self.assertIn("name.startsWith('io.zient.')", mask)
        self.assertIn("name === 'zient-logo'", mask)
        self.assertIn("is our own canvas, drawn unmasked", mask)
        # The test comes before the plate is ever drawn.
        self.assertLess(mask.index("is our own canvas"), mask.index("_platePath(cr, size)"))

    def test_everything_else_is_still_plated(self):
        # MacTahoe and the GNOME fallbacks are bare artwork; the plate is what
        # shapes them, so the exemption must be by name and not a blanket one.
        mask = self.body.split("_maskedIcon(app, size) {", 1)[1].split("_masked = ", 1)[0]
        self.assertIn("_platePath(cr, size)", mask)
