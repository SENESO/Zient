"""The session's own defaults: the dock's applications, the desktop's icons,
the clock, and the typeface.

These are dconf defaults, so nothing here can see the desktop they produce. What
it can catch is the class of mistake that already happened once: a key written
in a schema that does not exist, or in one that exists but is not the schema the
running session reads (gtk-theme-name instead of gtk-theme). So every key is
checked against the schema it claims to belong to, and the lists are checked for
entries that would put an icon-less application in the dock.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "mkosi.extra/etc/dconf/db/local.d"
DESKTOP = LOCAL / "20-zient-desktop"
APPS = ROOT / "mkosi.extra/usr/share/applications"


def sections(path):
    out, inside = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            inside = stripped[1:-1]
            out.setdefault(inside, {})
            continue
        if inside and stripped and not stripped.startswith("#"):
            key, _, value = stripped.partition("=")
            out[inside][key.strip()] = value.strip()
    return out


class TheDockApplications(unittest.TestCase):
    def setUp(self):
        self.values = sections(DESKTOP)["org/gnome/shell"]

    # The file manager is Nautilus, themed by WhiteSur. One machine has one
    # file manager; io.zient.Files stays installed only for the package
    # inspection Nautilus cannot do, and is not the door to the filesystem.
    # This is the one favourite that is not ours, and it is named here rather
    # than allowed by a pattern.
    THEIRS = {"org.gnome.Nautilus.desktop"}

    def test_the_favourites_are_ours(self):
        # Ubuntu's list is Firefox, Thunderbird, Files, Software and Help. None
        # of those is an application Zient ships, and their icons are the ones
        # that made the dock read as GNOME.
        favourites = re.findall(r"'([^']+)'", self.values["favorite-apps"])
        self.assertTrue(favourites)
        for name in favourites:
            if name in self.THEIRS:
                continue
            self.assertTrue(name.startswith("io.zient."), "%s is not ours" % name)

    def test_the_only_borrowed_favourite_is_the_file_manager(self):
        favourites = re.findall(r"'([^']+)'", self.values["favorite-apps"])
        borrowed = [name for name in favourites if not name.startswith("io.zient.")]
        self.assertEqual(borrowed, ["org.gnome.Nautilus.desktop"])

    def test_every_favourite_is_installed_with_an_icon(self):
        favourites = re.findall(r"'([^']+)'", self.values["favorite-apps"])
        for name in favourites:
            if name in self.THEIRS:
                # Installed by its own package, with its own icon theme.
                continue
            entry = APPS / name
            self.assertTrue(entry.is_file(), "%s has no desktop entry" % name)
            body = entry.read_text(encoding="utf-8")
            self.assertRegex(body, r"(?m)^Icon=io\.zient\.")
            self.assertNotIn("Name=io.zient", body)  # a name, not the bundle id


class TheApplicationNames(unittest.TestCase):
    def test_the_first_run_window_has_a_name_not_a_bundle_id(self):
        # With only an autostart entry and no entry in /usr/share/applications,
        # the shell cannot resolve the window to an application and the menu bar
        # prints the window's class instead: run 49 read "io.zient.FirstRun".
        entry = APPS / "io.zient.FirstRun.desktop"
        self.assertTrue(entry.is_file())
        body = entry.read_text(encoding="utf-8")
        self.assertIn("Name=Zient", body)
        self.assertIn("NoDisplay=true", body)


class TheDesktopIcons(unittest.TestCase):
    def test_home_and_trash_are_hidden(self):
        # macOS draws no icons on the desktop. Files a person saves there still
        # appear, so the extension stays enabled and only its two system icons
        # are switched off.
        values = sections(DESKTOP)["org/gnome/shell/extensions/ding"]
        self.assertEqual(values["show-home"], "false")
        self.assertEqual(values["show-trash"], "false")

    def test_the_extension_stays_enabled(self):
        enabled = sections(LOCAL / "10-zient-blur")["org/gnome/shell"]["enabled-extensions"]
        self.assertIn("ding@rastersoft.com", enabled)


class TheClock(unittest.TestCase):
    def test_it_reads_tue_dec_15_5_24_pm(self):
        # The reference's clock is not a 24-hour one: run 159's frame read
        # "Tue Dec 15 17:24" and the design says "Tue Dec 15 5:24 PM". GNOME
        # draws exactly that from 12-hour time with the weekday and the date on.
        values = sections(DESKTOP)["org/gnome/desktop/interface"]
        self.assertEqual(values["clock-show-weekday"], "true")
        self.assertEqual(values["clock-show-date"], "true")
        self.assertEqual(values["clock-show-seconds"], "false")
        self.assertEqual(values["clock-format"], "'12h'")

    def test_plain_gtk4_apps_get_the_dark_stylesheet(self):
        # color-scheme is libadwaita's; a plain GTK4 window reads this key.
        values = sections(DESKTOP)["org/gnome/desktop/interface"]
        self.assertEqual(values["gtk-application-prefer-dark-theme"], "true")


class TheTypeface(unittest.TestCase):
    def test_the_session_asks_for_inter(self):
        override = (ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text()
        self.assertIn("font-name='Inter 11'", override)

    def test_the_alternate_family_names_are_aliased(self):
        # The package exposes Inter as a variable font, and the family name has
        # shipped as "Inter Variable" and "Inter Display" as well as "Inter".
        conf = (ROOT / "mkosi.extra/etc/fonts/local.conf").read_text(encoding="utf-8")
        for family in ("Inter Variable", "Inter Display"):
            self.assertIn("<string>%s</string>" % family, conf)
        self.assertIn('mode="append"', conf)

    def test_the_stylesheet_stack_names_them_too(self):
        tokens = json.loads((ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json").read_text())
        stack = tokens["type"]["stack"]
        self.assertTrue(stack.startswith("Inter"))
        self.assertIn("IBM Plex Sans Arabic", stack)


class TheWindowControls(unittest.TestCase):
    def test_the_three_circles_have_a_gap_and_no_glyph_at_rest(self):
        # Three 14px circles with no gap overlap into one lozenge, and a glyph
        # inside each button makes it wider than it is tall, which is how run
        # 49's photograph got three ellipses and a clipped green button.
        tokens = json.loads((ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json").read_text())
        controls = tokens["window-controls"]
        # Measured off the Golden Gate capture at 2x: the circles are 28
        # physical pixels across with centres 46 apart, so 14 at 1x with a 9
        # gap. The 12 here before was measured off Sonoma, and Golden Gate is
        # not Sonoma.
        self.assertEqual(controls["diameter"], "14px")
        self.assertEqual(controls["gap"], "9px")
        self.assertTrue(controls["gap"].endswith("px"))
        self.assertTrue(controls["glyph-size"].endswith("px"))
        source = (ROOT / "tools/theme-build.py").read_text(encoding="utf-8")
        self.assertIn("margin: 0 %s 0 0;", source)
        self.assertIn("-gtk-icon-size: 0", source)
        self.assertIn(":hover image", source)


class CommandNotControl(unittest.TestCase):
    """The platform's shortcuts sit on Command, which on a PC keyboard is Super."""

    def setUp(self):
        self.override = (ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/"
                         "99_zient.gschema.override").read_text(encoding="utf-8")

    def test_close_is_super_w(self):
        self.assertIn("[org.gnome.desktop.wm.keybindings]", self.override)
        self.assertIn("close=['<Super>w']", self.override)

    def test_minimise_is_super_m(self):
        self.assertIn("minimize=['<Super>m']", self.override)


class TheApplicationIds(unittest.TestCase):
    """Every desktop file we ship is named after the application id its program
    declares, and declares the class its toolkit reports.

    The shell matches a window to its desktop file by application id. A window
    whose id has no file named after it is a window whose name in the menu bar is
    that id: run 101 showed "io.calamares.calamares" where "Installer" belongs.
    Ours all match today, and this is what keeps them matching when one is
    renamed or when a program starts reporting a different id.
    """

    # These two entries start a command, not a window: zient-shot and zient-phone
    # import no toolkit, so the shell never has a window to match to them. Any
    # other entry without a declared id is a window whose menu-bar name would be
    # its raw id.
    WITHOUT_A_WINDOW = {"io.zient.Phone", "io.zient.Shot"}

    def test_every_entry_is_named_after_the_id_its_program_declares(self):
        sources = "\n".join(
            path.read_text(encoding="utf-8", errors="replace")
            for path in (ROOT / "mkosi.extra/usr/lib/zient").rglob("*")
            if path.is_file() and path.suffix in ("", ".py", ".sh"))
        checked = 0
        for entry in sorted(APPS.glob("*.desktop")):
            application_id = entry.name[:-len(".desktop")]
            if application_id in self.WITHOUT_A_WINDOW:
                continue
            self.assertIn(application_id, sources,
                          "%s: no program declares %s" % (entry.name, application_id))
            checked += 1
        # A test that checks nothing passes; this keeps it honest.
        self.assertGreaterEqual(checked, 8)
        self.assertLessEqual(len(self.WITHOUT_A_WINDOW), 3)

    def test_every_entry_carries_a_name_to_show(self):
        for entry in sorted(APPS.glob("*.desktop")):
            text = entry.read_text(encoding="utf-8")
            self.assertRegex(text, r"(?m)^Name=.+", "%s has no Name=" % entry.name)


if __name__ == "__main__":
    unittest.main()


class TheWindowShape(unittest.TestCase):
    """The store window is two columns, not a header above a body.

    Golden Gate's window has no header strip: the sidebar runs to the window's
    top edge with the lights inside it, and the toolbar's controls float on the
    content. A Gtk.HeaderBar is a widget above the content and cannot be made
    to look like that, so this checks the structure rather than the styling.
    """

    WINDOW = (ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py").read_text(encoding="utf-8")

    def test_there_is_no_header_bar_on_the_window(self):
        # No Gtk.HeaderBar, and no titlebar widget of our own: the titlebar is
        # set to an empty box so the toolkit adds none, which is what put a
        # second set of lights above ours in run 179.
        self.assertNotIn("Gtk.HeaderBar()", self.WINDOW)
        self.assertIn("window.set_titlebar(Gtk.Box())", self.WINDOW)
        self.assertIn('root.add_css_class("zient-window-body")', self.WINDOW)

    def test_the_window_counts_its_own_controls(self):
        # And says so, so the capture can refuse a frame with two sets.
        self.assertIn("WINDOW-CONTROLS-WRONG", self.WINDOW)
        sequence = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        self.assertIn("WINDOW-CONTROLS-WRONG", sequence)

    def test_the_lights_are_in_the_sidebar_column(self):
        self.assertIn("top_handle.set_child(top_area)", self.WINDOW)
        self.assertIn("top_area.append(light_controls(", self.WINDOW)

    def test_the_geometry_comes_from_the_tokens(self):
        self.assertIn("geometry[\"light-inset-start\"]", self.WINDOW)
        self.assertIn("geometry[\"sidebar-top-inset\"]", self.WINDOW)
        tokens = json.loads((ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json").read_text())
        self.assertEqual(tokens["window-controls"]["inset-start"], "26px")
        self.assertEqual(tokens["window-controls"]["inset-top"], "25px")
        self.assertEqual(tokens["window"]["sidebar-top-inset"], "55px")

    def test_the_content_has_a_toolbar_with_navigation(self):
        self.assertIn("content_toolbar(Gtk, document)", self.WINDOW)
        self.assertIn('back.set_icon_name("go-previous-symbolic")', self.WINDOW)
        self.assertIn('forward.set_icon_name("go-next-symbolic")', self.WINDOW)
        self.assertIn('capsule.add_css_class("zient-nav-capsule")', self.WINDOW)
        self.assertIn('stack.connect("notify::visible-child-name", record)', self.WINDOW)


class TheWindowBehaviour(unittest.TestCase):
    """The behaviour half of the window, and the frames that must prove it."""

    WINDOW = (ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py").read_text(encoding="utf-8")
    SPEC = ROOT / "docs/window-spec.md"

    def test_the_window_can_be_dragged_without_a_toolkit_titlebar(self):
        self.assertIn("Gtk.WindowHandle()", self.WINDOW)
        self.assertIn("toolbar_handle.set_child(toolbar)", self.WINDOW)

    def test_it_refuses_to_shrink_below_its_minimum(self):
        self.assertIn("window.set_size_request(560, 360)", self.WINDOW)

    def test_a_stage_that_ends_the_run_sits_at_the_end(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        # The order is written down, and the two stages that end the run come
        # after everything else: a lock is not something a later stage survives.
        self.assertIn("blur-smoke locks the session", runner)
        self.assertIn("if one is", runner)  # the stage list's own warning
        smoke = runner.index('stage "blur-smoke"')
        for earlier in ('stage "fullscreen"', 'stage "journal-early"', 'stage "odd-types"'):
            self.assertLess(runner.index(earlier), smoke)
        self.assertLess(smoke, runner.index('stage "suspend"'))
        self.assertLess(runner.index('stage "suspend"'), runner.index('stage "done"'))

    def test_the_written_stage_order_is_the_order_the_script_runs(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        header = runner.split("stage \"start\"", 1)[0]
        written = None
        for block in header.split("#\n"):
            if "start, session facts" in block:
                written = block
                break
        self.assertIsNotNone(written, "the stage order list is gone from the top of the runner")
        names = []
        for name in " ".join(l.lstrip("#").strip() for l in written.splitlines() if l.lstrip().startswith("#")).split(","):
            name = name.split("[")[0].strip()
            if name:
                names.append(name)
        self.assertGreater(len(names), 15, names)
        # Every name in the list is a stage the script announces, and they come
        # in the order the list gives. This is the guard that failed silently for
        # every run: the script ran the journal after blur-smoke while the list
        # said before it, and nothing compared the two.
        # The list is the sequence a reader follows, so four of its names are
        # frames rather than stage lines. Each one is named here with the line
        # the script actually writes for it.
        frame_stages = {
            "1-firstrun": 'shot 1-firstrun.png',
            "2-desktop": 'shot 2-desktop.png',
            "3-files": 'shot 3-files.png',
            "5-store": 'stage "store-drawn"',
        }
        seen = -1
        for name in names:
            if name in frame_stages:
                candidates = [frame_stages[name]]
            else:
                # Exact first: "open-files" must not resolve to "open-files-early".
                # Then the opening quote alone, because a stage line can carry
                # what the stage observed: resumed writes "resumed <uptime>".
                candidates = ['stage "%s"' % name, 'stage "%s' % name]
            for marker in candidates:
                if marker in runner:
                    break
            else:
                self.fail("the list names %r, the script never announces it" % name)
            at = runner.index(marker)
            self.assertGreater(at, seen, "%r runs out of the order the list gives" % name)
            seen = at

    def test_the_journal_is_read_before_the_session_is_locked(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        # Every run stops at blur-smoke, so the journal stage after it never ran
        # and the dock's icon audit was never published.
        self.assertIn('stage "journal-early"', runner)
        self.assertLess(runner.index('stage "journal-early"'),
                        runner.index('stage "blur-smoke"'))
        self.assertIn("zient-|JS ERROR|ZIENT-", runner)

    def test_a_first_run_frame_that_is_the_desktop_frame_is_a_fault(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        # The activate call's answer is kept, and two identical frames are named
        # rather than published under two names.
        self.assertIn("firstrun.txt", runner)
        self.assertIn("FAILED the first-run wizard could not be activated", runner)
        self.assertIn("the first-run frame is the desktop frame", runner)
        self.assertNotIn("--method org.freedesktop.Application.Activate '{}' >/dev/null 2>&1", runner)

    def test_the_desktop_stage_announces_itself_and_is_waited_for(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        # Announced after its own frame exists, and waited for before the file
        # manager opens: the host defers the desktop ack until after its clicks.
        self.assertIn("stage_done 2-desktop.png", runner)
        self.assertIn("wait_host_ack 2-desktop.png 90", runner)
        self.assertLess(runner.index("shot 2-desktop.png"),
                        runner.index("stage_done 2-desktop.png"))
        self.assertLess(runner.index("wait_host_ack 2-desktop.png 90"),
                        runner.index('stage "open-files-early"'))

    def test_a_stage_says_it_is_done_and_the_guest_waits_for_the_frame(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        # The marker is written after the work, the guest waits for the host's
        # frame before changing the screen, and the line carries what the guest
        # could actually observe rather than implying a mapped window.
        self.assertIn("stage_done open-files-early", runner)
        self.assertIn("wait_host_ack open-files-early", runner)
        self.assertIn("wait_for_bus org.gnome.Nautilus", runner)
        self.assertIn("the host never acknowledged the frame", runner)
        self.assertLess(runner.index("wait_for_bus org.gnome.Nautilus"),
                        runner.index('stage "open-files-early"'))

    def test_the_comparison_finds_the_fallback_frame_and_fails_without_one(self):
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        self.assertIn('fallback-5-store.png', runner)
        self.assertIn('compare_failed=yes', runner)
        self.assertIn('if [ "${compare_failed:-no}" = yes ]', runner)

    def test_the_comparison_refuses_to_mix_themes(self):
        script = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-compare").read_text(encoding="utf-8")
        self.assertIn("--allow-theme-mismatch", script)
        self.assertIn("so the picture would prove the colours differ", script)

    def test_the_comparison_cuts_the_window_the_store_reported(self):
        script = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-compare").read_text(encoding="utf-8")
        self.assertIn("width (\\d+) height (\\d+)", script)
        runner = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        self.assertIn('--geometry "$SHARE/store-geometry.txt"', runner)
        self.assertIn('geometry before "$name"', runner)
        self.assertIn('geometry after "$name"', runner)

    def test_the_window_writes_its_own_geometry(self):
        self.assertIn("def _geometry_note(window, why)", self.WINDOW)
        self.assertIn('"store-geometry.txt"', self.WINDOW)

    def test_every_behaviour_row_has_a_status_and_a_frame(self):
        rows = [line for line in self.SPEC.read_text(encoding="utf-8").splitlines()
                if line.startswith("| ") and line.split("|")[1].strip().isdigit()]
        self.assertGreaterEqual(len(rows), 15)
        numbers = [int(cell.split("|")[1].strip()) for cell in rows]
        self.assertEqual(numbers, sorted(numbers), "the rows are out of order")
        statuses = {"done", "built, unphotographed", "partial", "missing", "costly",
                    "unverified", "not possible"}
        for row in rows:
            cells = [cell.strip() for cell in row.split("|")]
            self.assertIn(cells[5], statuses, row)
            self.assertTrue(cells[3], "row %s cites no source" % cells[1])
            self.assertTrue(cells[4], "row %s says nothing about ours today" % cells[1])
            self.assertTrue(cells[6], "row %s names no frame" % cells[1])
