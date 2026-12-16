"""The store window's words, and the fact that it exists at all.

The window itself needs GTK and a display, neither of which exists on the
machine this repo is built on, so what is tested here is the view model that
decides every line, the desktop entry that makes the app reachable from the
overview, and that the window refuses politely instead of crashing when GTK is
missing.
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
STORE_DIR = ROOT / "mkosi.extra/usr/lib/zient/store"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
DESKTOP = ROOT / "mkosi.extra/usr/share/applications/io.zient.Store.desktop"
PO = ROOT / "locale/ar/LC_MESSAGES/zient-store.po"
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


sys.path.insert(0, str(STORE_DIR))
store = load("zientstore_window_test", STORE_DIR / "zientstore.py")
view = load("zientstoreview", STORE_DIR / "storeview.py")
window = load("zientstorewindow", STORE_DIR / "storewindow.py")
catalog = json.loads(CATALOG.read_text(encoding="utf-8"))


class TheSections(unittest.TestCase):
    def test_all_eight_are_there_with_their_counts(self):
        rows = view.section_rows(catalog)
        self.assertEqual(len(rows), 8)
        self.assertEqual(sum(row["count"] for row in rows), len(catalog["apps"]))
        for row in rows:
            self.assertTrue(row["name"])

    def test_an_empty_section_is_kept_and_says_zero(self):
        thin = dict(catalog, apps=[a for a in catalog["apps"] if a.get("section") != "education"])
        rows = {row["id"]: row for row in view.section_rows(thin)}
        self.assertEqual(rows["education"]["count"], 0)
        self.assertTrue(rows["education"]["empty"])


class TheCards(unittest.TestCase):
    def test_every_app_gets_a_card(self):
        self.assertEqual(len(view.cards(catalog)), len(catalog["apps"]))

    def test_a_section_filters_and_a_term_searches(self):
        graphics = view.cards(catalog, section="graphics")
        self.assertTrue(graphics)
        self.assertTrue(all(card["section"] == "graphics" for card in graphics))
        hits = view.cards(catalog, term="محرر")
        self.assertTrue(hits, "the Arabic search found nothing")

    def test_an_early_alpha_app_says_so_on_its_card(self):
        card = view.cards(catalog, term="photocraft")[0]
        self.assertTrue(card["early"])
        self.assertIn("alpha", card["status"])

    def test_a_blocked_app_is_marked_on_the_card(self):
        blocked = [a for a in catalog["apps"] if a.get("blocked")]
        if not blocked:
            self.skipTest("no blocked app in the catalog")
        card = view.cards(catalog, term=blocked[0]["id"])[0]
        self.assertTrue(card["blocked"])


class TheDetailPage(unittest.TestCase):
    def test_it_leads_with_what_the_app_is_and_what_it_does_not_do(self):
        page = view.detail(catalog, "photocraft")
        headings = [block["heading"] for block in page["blocks"]]
        self.assertEqual(headings[0], "What it is")
        self.assertEqual(headings[1], "What it does not do yet")
        self.assertIn("Where this came from", headings)
        self.assertTrue(page["blocks"][1]["lines"])

    def test_gaps_and_untested_items_are_both_shown(self):
        page = view.detail(catalog, "photocraft")
        app = next(a for a in catalog["apps"] if a["id"] == "photocraft")
        for gap in app["compat"]["gaps"]:
            self.assertIn(gap, page["blocks"][1]["lines"])
        for item in app["compat"]["not_tested"]:
            self.assertIn(item, page["blocks"][1]["lines"])

    def test_an_unknown_app_has_no_page(self):
        self.assertIsNone(view.detail(catalog, "no-such-app"))

    def test_a_missing_check_date_says_not_recorded_rather_than_inventing_one(self):
        app = json.loads(json.dumps(next(a for a in catalog["apps"] if a["id"] == "photocraft")))
        app["upstream"].pop("read", None)
        app["compat"].pop("verified", None)
        thin = dict(catalog, apps=[app])
        page = view.detail(thin, "photocraft")
        source_block = [b for b in page["blocks"] if b["heading"] == "Where this came from"][0]
        self.assertTrue(any("not recorded" in line for line in source_block["lines"]))


class TheLooksBlock(unittest.TestCase):
    """The store never promises a look it cannot deliver."""

    def block(self, chrome):
        app = json.loads(json.dumps(next(a for a in catalog["apps"] if a["id"] == "photocraft")))
        if chrome is None:
            app.pop("chrome", None)
        else:
            app["chrome"] = chrome
        page = view.detail(dict(catalog, apps=[app]), "photocraft")
        return [b for b in page["blocks"] if b["heading"] == "How it looks"][0]["lines"][0]

    def test_an_app_that_draws_its_own_window_says_so(self):
        self.assertIn("draws its own window", self.block("self-drawn"))

    def test_an_app_that_follows_the_system_says_so(self):
        self.assertIn("system look", self.block("system"))

    def test_a_partly_themed_app_says_which_part(self):
        self.assertIn("standard controls", self.block("partial"))

    def test_an_unrecorded_app_says_it_is_not_recorded_rather_than_guessing(self):
        self.assertIn("not recorded", self.block(None))


class TheInstalledList(unittest.TestCase):
    def test_only_what_the_system_reports_appears(self):
        rows = view.installed_rows(catalog, {"photocraft"})
        self.assertEqual([row["id"] for row in rows], ["photocraft"])

    def test_nothing_installed_is_an_empty_list_not_a_guess(self):
        self.assertEqual(view.installed_rows(catalog, set()), [])

    def test_an_unknown_id_is_ignored(self):
        self.assertEqual(view.installed_rows(catalog, {"not-in-catalog"}), [])


class TheDesktopEntry(unittest.TestCase):
    def setUp(self):
        import configparser

        parser = configparser.ConfigParser()
        parser.optionxform = str
        parser.read_string(DESKTOP.read_text(encoding="utf-8"))
        self.entry = parser["Desktop Entry"]

    def test_it_opens_the_window_and_nothing_else(self):
        self.assertEqual(self.entry["Exec"], "zient-store gui")
        self.assertEqual(self.entry["Type"], "Application")
        self.assertEqual(self.entry["Terminal"], "false")

    def test_it_is_named_in_both_languages(self):
        self.assertIn("Name", self.entry)
        self.assertIn("Name[ar]", self.entry)
        self.assertIn("Comment[ar]", self.entry)

    def test_the_icon_is_one_the_builder_knows(self):
        # Either one the builder draws, or a MacTahoe name we adopted on
        # purpose: the store's icon is the theme's Appstore artwork now.
        icons = (ROOT / "tools/icons-build.py").read_text(encoding="utf-8")
        icon = self.entry["Icon"]
        self.assertTrue('"%s"' % icon in icons or icon == "Appstore",
                        "%s is neither drawn by the builder nor an adopted Mac icon" % icon)


class TheCommand(unittest.TestCase):
    def test_gui_is_a_command(self):
        result = subprocess.run(
            [sys.executable, str(STORE_DIR / "zient-store"), "--help"],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("gui", result.stdout)

    def test_without_gtk_it_says_so_instead_of_a_traceback(self):
        env = dict(os.environ)
        env.pop("DISPLAY", None)
        env["GI_TYPELIB_PATH"] = "/nonexistent"
        result = subprocess.run(
            [sys.executable, str(STORE_DIR / "zient-store"), "gui"],
            capture_output=True, text=True, env=env,
        )
        self.assertIn(result.returncode, (0, 2))
        self.assertNotIn("Traceback", result.stderr)


def gtk4():
    """GTK 4 with a display, or None. The suite normally has neither."""
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk
    except (ImportError, ValueError):
        return None
    started = Gtk.init_check()
    if isinstance(started, tuple):
        started = started[0]
    return Gtk if started else None


class TheToolbar(unittest.TestCase):
    """The search field and the traffic lights share one row.

    On the system itself the field was drawn under the lights: its left edge and
    the first letters of its placeholder sat beneath the green button. The rig's
    GTK happens to leave room, which is why a rig screenshot never showed it, so
    the reservation is tested as arithmetic here and as geometry where a display
    exists.
    """

    GAP = 8

    WIDTH = 1000

    def test_an_item_under_the_lights_is_moved_one_gap_past_them(self):
        # Controls 60 wide from the header's edge, the item already at 42.
        self.assertEqual(view.toolbar_start(0, 60, 42, self.GAP, self.WIDTH), 26)

    def test_an_item_the_platform_already_cleared_does_not_move(self):
        self.assertEqual(view.toolbar_start(0, 72, 85, self.GAP, self.WIDTH), 0)

    def test_an_item_that_starts_before_the_lights_gets_all_of_their_width(self):
        # A bar that lays its title out across the whole width starts the item
        # at the edge, under every one of the lights.
        self.assertEqual(view.toolbar_start(0, 60, 0, self.GAP, self.WIDTH), 68)

    def test_a_header_that_puts_the_lights_elsewhere_reserves_nothing(self):
        # Lights on the right: they are on the other side of the bar.
        self.assertEqual(view.toolbar_start(900, 72, 16, self.GAP, self.WIDTH), 0)

    def test_the_gap_is_the_token_not_a_number_in_the_window(self):
        self.assertEqual(window.control_gap(window.tokens(TOKENS)), 8)
        self.assertEqual(window.control_gap({}), 8)
        self.assertEqual(window.pixels("14px", 0), 14)
        self.assertEqual(window.pixels(None, 3), 3)

    def settled(self, Gtk, margin):
        """A realised header, and the widgets in it, after the main loop ran."""
        from gi.repository import GLib

        holder = Gtk.Window()
        holder.set_default_size(1000, 680)
        header, search, title = window.header_bar(Gtk, self.GAP)
        title.set_margin_start(margin)
        holder.set_titlebar(header)
        holder.set_child(Gtk.Label(label="body"))
        holder.present()

        loop = GLib.MainLoop()
        GLib.timeout_add(600, lambda: (loop.quit(), False)[1])
        loop.run()
        self.addCleanup(holder.destroy)
        return header, search, title

    def bounds(self, header, widget):
        found, box = widget.compute_bounds(header)
        self.assertTrue(found, "the widget was never allocated")
        return box

    def test_the_window_name_is_drawn_after_the_traffic_lights(self):
        Gtk = gtk4()
        if Gtk is None:
            self.skipTest("no GTK 4 and no display here")
        header, _search, title = self.settled(Gtk, 0)
        lights = self.bounds(header, window.window_controls(header))
        name = self.bounds(header, title)
        self.assertGreaterEqual(
            name.get_x(), lights.get_x() + lights.get_width() + self.GAP - 1,
            "the window's name starts inside the window controls",
        )

    def test_the_reservation_runs_on_the_real_header(self):
        """The measurement happens, on the widgets, not only in the arithmetic.

        A header this GTK lays out already leaves room, so what can be seen here
        is that the reservation ran and decided zero; the case where it has to
        move something is the arithmetic above, and the system's own header.
        """
        Gtk = gtk4()
        if Gtk is None:
            self.skipTest("no GTK 4 and no display here")
        header, _search, _title = self.settled(Gtk, 0)
        self.assertTrue(
            hasattr(header, "zient_toolbar_reserved"),
            "the header was never measured: the reservation did not run",
        )
        self.assertEqual(header.zient_toolbar_reserved, 0)

    def test_the_search_field_is_a_trailing_toolbar_item(self):
        Gtk = gtk4()
        if Gtk is None:
            self.skipTest("no GTK 4 and no display here")
        header, search, _title = self.settled(Gtk, 0)
        field = self.bounds(header, search)
        self.assertGreater(
            field.get_x(), header.get_width() / 2,
            "the search field is not at the trailing end of the bar",
        )
        self.assertAlmostEqual(field.get_width(), 240, delta=2)

    def test_the_name_and_the_sidebar_separation_are_in_the_stylesheet(self):
        css = (ROOT / "mkosi.extra/etc/gtk-4.0/gtk.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.zient-title\s*\{[^}]*font-weight:\s*600")
        self.assertRegex(css, r"\.zient-sidebar-pane\s*\{[^}]*border-right:\s*1px solid")


class TheTranslation(unittest.TestCase):
    def test_every_new_msgid_is_translated(self):
        body = PO.read_text(encoding="utf-8")
        for msgid in (
            "What it is",
            "What it does not do yet",
            "Where this came from",
            "Not installable",
            "not recorded",
            "Install",
            "Details",
            "Search, in Arabic or English",
            "All apps",
            "How it looks",
            "Installed from the store",
            "Updates",
            "Nothing from the store is installed yet.",
        ):
            self.assertIn('msgid "%s"' % msgid, body, msgid)


class CommandShortcuts(unittest.TestCase):
    """Super is the Command key on a PC keyboard, and the window's two
    shortcuts sit on it rather than on Control."""

    def test_quit_and_close_are_on_super(self):
        source = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn('set_accels_for_action("app.quit", ["<Super>q"])', source)
        self.assertIn('set_accels_for_action("window.close", ["<Super>w"])', source)


if __name__ == "__main__":
    unittest.main()


class TheSessionScheme(unittest.TestCase):
    """The store has to go dark because the session is dark, not because a
    harness told it to. Run 72 showed a light store next to a dark wizard in one
    session: the wizard reads the colour scheme through libadwaita, the store
    read nothing at all."""

    def test_prefer_dark_means_dark(self):
        self.assertTrue(window.wants_dark("prefer-dark"))

    def test_default_and_prefer_light_mean_light(self):
        self.assertFalse(window.wants_dark("default"))
        self.assertFalse(window.wants_dark("prefer-light"))
        self.assertFalse(window.wants_dark(""))

    def test_the_window_applies_the_setting_to_gtk(self):
        source = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("gtk_application_prefer_dark_theme", source)
        self.assertIn('get_string("color-scheme")', source)
        # It is applied before the application is created, so the first frame
        # is already dark rather than flashing light.
        self.assertLess(source.index("apply_session_scheme(Gio, Gtk)"),
                        source.index("app = Gtk.Application("))


class TheSidebar(unittest.TestCase):
    """The sidebar's rows carry a symbol, and the store wears the theme where
    nothing can outrank it. Both were asked for from run 68's photograph: rows
    with no icon, and theme rules that never reached the window."""

    def test_every_section_row_names_symbolic_icons(self):
        for row in view.section_rows(catalog):
            self.assertTrue(row["icon"], row)
            for name in row["icon"]:
                self.assertTrue(name.endswith("-symbolic"), name)

    def test_every_section_has_a_generic_last_resort(self):
        # A name the icon theme does not have is a blank space in a photograph,
        # so the last candidate is always one every theme carries.
        for section, candidates in view.SECTION_ICONS.items():
            self.assertGreaterEqual(len(candidates), 1, section)
        self.assertTrue(view.FALLBACK_ICON.endswith("-symbolic"))

    def test_the_first_name_the_theme_has_is_the_one_used(self):
        have = {"view-app-grid-symbolic"}
        self.assertEqual(view.pick_icon(("view-app-grid-symbolic", "other-symbolic"), have.__contains__),
                         ("view-app-grid-symbolic", False))
        self.assertEqual(view.pick_icon(("missing-symbolic", "view-app-grid-symbolic"), have.__contains__),
                         ("view-app-grid-symbolic", False))

    def test_a_theme_with_none_of_them_falls_back_and_says_so(self):
        name, fell_back = view.pick_icon(("missing-symbolic",), set().__contains__)
        self.assertEqual(name, view.FALLBACK_ICON)
        self.assertTrue(fell_back)

    def test_the_store_loads_the_theme_above_everything(self):
        source = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("def load_theme_above_everything", source)
        self.assertIn("Gtk.STYLE_PROVIDER_PRIORITY_USER", source)
        self.assertIn('"gtk-dark.css" if wants_dark(scheme) else "gtk.css"', source)


class TheCardGrid(unittest.TestCase):
    """Run 109's store frame, read back as three rules.

    Twelve identical Details buttons in a grid made the store read as a table
    with a colour chip, the section count was a bare parenthesis in the label's
    own weight, and the window opened at a fixed height that put its last row of
    cards under the dock.
    """

    SOURCE = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")

    def test_the_card_is_the_click_target(self):
        self.assertIn("def card_button(card, role=", self.SOURCE)
        self.assertIn('button.add_css_class("zient-card")', self.SOURCE)
        self.assertIn("button.set_child(box)", self.SOURCE)
        # The one Details button is the hero's; a shelf card has none.
        self.assertEqual(self.SOURCE.count('Gtk.Button(label=_("Details"))'), 1)
        self.assertIn('details.add_css_class("suggested-action")', self.SOURCE)

    def test_the_action_shows_on_hover_and_on_keyboard_focus(self):
        for name in ("zient-overrides-dark.css", "zient-overrides-light.css"):
            css = (ROOT / "mkosi.extra/etc/gtk-4.0" / name).read_text(encoding="utf-8")
            self.assertIn(".zient-card-action {", css, name)
            self.assertIn(".zient-card:hover .zient-card-action", css, name)
            self.assertIn(".zient-card:focus .zient-card-action", css, name)
            block = css[css.index("\n.zient-card-action {"):]
            self.assertIn("opacity: 0;", block[:block.index("}")], name)
            # The featured card is the exception: its action is always shown,
            # because it is the one thing the page is putting forward.
            self.assertIn(".zient-card-hero .zient-card-action", css, name)

    def test_the_card_does_not_keep_the_theme_button_fill(self):
        for name in ("zient-overrides-dark.css", "zient-overrides-light.css"):
            css = (ROOT / "mkosi.extra/etc/gtk-4.0" / name).read_text(encoding="utf-8")
            block = css[css.index(".zient-card {"):]
            self.assertIn("background-image: none;", block[:block.index("}")], name)

    def test_the_sidebar_carries_no_counts(self):
        # A list of categories with numbers beside them reads as Settings; the
        # parent said so about run 120's frame. A store's sidebar is places to go.
        self.assertNotIn('(%d)") % (row_data["name"]', self.SOURCE)
        self.assertNotIn('chip.add_css_class("zient-count")', self.SOURCE)

    def test_the_window_is_sized_to_the_room_it_has(self):
        class Geometry:
            def __init__(self, width, height):
                self.width, self.height = width, height

        class Monitor:
            def __init__(self, geometry, scale=1.0):
                self.geometry = geometry
                self.scale = scale

            def get_geometry(self):
                return self.geometry

            def get_scale(self):
                return self.scale

        class Monitors:
            def __init__(self, geometry, scale=1.0):
                self.geometry = geometry
                self.scale = scale

            def get_n_items(self):
                return 1

            def get_item(self, index):
                return Monitor(self.geometry, self.scale)

        class Display:
            def __init__(self, width, height, scale=1.0):
                self.geometry = Geometry(width, height)
                self.scale = scale

            def get_monitors(self):
                return Monitors(self.geometry, self.scale)

        small = window.window_size(Display(1280, 800))
        large = window.window_size(Display(1920, 1200))
        # The dock sits at the bottom of the screen: a window as tall as the
        # display puts its last row underneath it, which is the photograph.
        self.assertLess(small[1], 800)
        self.assertLess(small[0], 1280)
        self.assertGreater(large[1], small[1])
        # A fractional scale means the geometry is the framebuffer and the
        # window is measured in bigger units: run 125 asked for 1080, was told
        # the screen was 1280, and filled it.
        scaled = window.window_size(Display(1280, 800, 1.18))
        self.assertLess(scaled[0], small[0])
        self.assertLess(scaled[1], small[1])
        # A display that cannot be measured still gets a window, not a crash.
        self.assertEqual(window.window_size(None), (1000, 680))

    def test_the_blur_stage_asks_the_window_to_fill_the_screen(self):
        self.assertIn('Gio.SimpleAction.new("maximize", None)', self.SOURCE)


class TheContentPane(unittest.TestCase):
    """Run 112's frame: the file manager's folder names sat in the gaps between
    the cards, because the whole window was glass."""

    SOURCE = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")

    def test_the_cards_sit_on_an_opaque_surface(self):
        self.assertEqual(self.SOURCE.count('add_css_class("zient-content-pane")'), 3)
        for name in ("zient-overrides-dark.css", "zient-overrides-light.css"):
            css = (ROOT / "mkosi.extra/etc/gtk-4.0" / name).read_text(encoding="utf-8")
            self.assertIn(".zient-content-pane {", css, name)

    def test_the_shelf_rows_share_their_width(self):
        # The home page is rows of equal cards under headings now; the width
        # comes from the row, not from a request on each card.
        self.assertIn("line.set_homogeneous(True)", self.SOURCE)
        self.assertNotIn("flow.set_column_homogeneous(True)", self.SOURCE)


class TheSubtitle(unittest.TestCase):
    """Run 117's frame: eleven of fifteen cards ended in an ellipsis, which is
    what made a correct grid read as cramped."""

    def test_the_card_subtitle_is_short_enough_to_read(self):
        for app in catalog["apps"]:
            line = view.card_subtitle(app.get("category", ""))
            self.assertLessEqual(len(line), 18, "%s: %r" % (app["id"], line))

    def test_the_full_category_is_kept_for_the_detail_page(self):
        # The card shortens the label; it does not rewrite the catalogue.
        page = view.detail(catalog, "lightcraft")
        self.assertIsNotNone(page)
        self.assertTrue(any("Photo library and raw developer" in line
                            for block in page["blocks"] for line in block["lines"])
                        or page["subtitle"])


class TheHomeShelf(unittest.TestCase):
    """The store's home is a shelf: one thing put forward, then rows under
    headings. Run 120's grid was eighteen tiles of identical weight with no
    headings, which is what the parent called a design disaster."""

    def test_the_home_leads_with_a_featured_app(self):
        featured = view.featured(catalog)
        self.assertTrue(featured)
        self.assertLessEqual(len(featured), 3)
        for card in featured:
            self.assertTrue(card["title"])

    def test_the_home_is_the_apps_without_category_headings(self):
        # The sidebar is the navigation. Repeating its names as headings put the
        # same list on the screen twice, which is what the parent saw; the home
        # page is the featured area and then the apps.
        source = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertNotIn("home_sections", source)
        # The page is cards and nothing between them; the only title-2 left is
        # the heading of the Installed and Updates pages.
        self.assertEqual(2, source.count('add_css_class("title-2")'))

    def test_a_section_choice_is_that_section(self):
        cards = view.cards(catalog, "graphics")
        self.assertTrue(cards)
        self.assertTrue(all(card["section"] == "graphics" for card in cards))

    def test_a_search_finds_apps(self):
        self.assertTrue(view.cards(catalog, None, "craft"))


class Zoom(unittest.TestCase):
    """The green light zooms to the window's best size; it does not maximise.

    macOS grows a window to what its content wants and leaves the screen's edge
    alone; GTK's maximise covers everything including the dock. Both the green
    button and a double-click on the title bar call this.
    """

    class FakeWindow:
        def __init__(self, width, height, natural):
            self.width, self.height = width, height
            self.natural = natural
            self.size = (width, height)
            self.maximized = False

        def get_width(self):
            return self.width

        def get_height(self):
            return self.height

        def get_preferred_size(self):
            class Requisition:
                pass

            requisition = Requisition()
            requisition.width, requisition.height = self.natural
            return requisition, requisition

        def get_display(self):
            raise RuntimeError("no display in a test")

        def set_default_size(self, width, height):
            self.size = (width, height)

        def is_maximized(self):
            return self.maximized

        def unmaximize(self):
            self.maximized = False

    def test_zoom_grows_to_the_content_and_back(self):
        fake = self.FakeWindow(800, 600, (900, 700))
        window.zoom(fake)
        self.assertEqual(fake.size, (900, 700))
        window.zoom(fake)
        self.assertEqual(fake.size, (800, 600))

    def test_zoom_never_shrinks_a_window(self):
        fake = self.FakeWindow(1000, 800, (700, 500))
        window.zoom(fake)
        self.assertEqual(fake.size, (1000, 800))

    def test_zoom_is_clamped_to_the_work_area(self):
        fake = self.FakeWindow(800, 600, (4000, 3000))
        original = window.work_area
        window.work_area = lambda _window: (1280, 570)
        try:
            window.zoom(fake)
        finally:
            window.work_area = original
        self.assertEqual(fake.size, (1280, 570))


class ModuleImports(unittest.TestCase):
    """A function that names storeview has to import it.

    Run 137's frame was an empty store: app_icon_name called storeview.match_desktop
    without the import the rest of the module does inside each function, and the
    NameError aborted the card loop. No other test caught it, because none builds
    a card through GTK.
    """

    def test_app_icon_name_imports_storeview(self):
        source = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        start = source.index("def app_icon_name(")
        end = source.index("\ndef ", start + 1)
        self.assertIn("import storeview", source[start:end])
        self.assertIn("storeview.", source[start:end])

class TheLightTrace(unittest.TestCase):
    """Where the traffic lights are, printed after the window has been laid out.

    Run 49706947612's frame draws amber and green and no red one, and the trace
    it published was taken at map time, when every light is still allocated at
    -1,-1 2x2. That trace can say how many lights exist and nothing about where
    they went, so it cannot tell a missing widget from a broken allocation.
    """

    def test_the_pane_is_pinned_to_its_width(self):
        # A Paned shrinks its start child to that child's minimum: the trace put
        # the lights at -25, 0, 25 in the window and the frame has the sidebar's
        # labels cut by the same amount at the window's left edge.
        body = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("sidebar_column.set_size_request(geometry[\"sidebar-width\"], -1)", body)
        self.assertIn("split.set_resize_start_child(False)", body)
        self.assertIn("split.set_shrink_start_child(False)", body)
        # And the numbers are printed rather than inferred.
        self.assertIn("sidebar column at %d,%d %dx%d, paned position %d", body)

    def test_the_light_row_starts_at_the_left_of_the_pane(self):
        # Run 49739409165's trace put the lights at -25, 0 and 25 in the window:
        # the close light sat a whole light-and-gap outside the left edge, which
        # is why the frame has amber and green and no red.
        body = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("top_area.set_halign(Gtk.Align.START)", body)
        self.assertIn("controls.set_halign(Gtk.Align.START)", body)

    def test_the_lights_are_printed_again_after_layout(self):
        body = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("light %d at %d,%d %dx%d", body)
        self.assertIn("light %d drawn at %d,%d %dx%d mapped=%s visible=%s", body)
        # The second print is inside drawn(), which runs a frame after the map.
        drawn = body.split("def drawn():", 1)[1].split("GLib.timeout_add", 1)[0]
        self.assertIn("light %d drawn at", drawn)
        self.assertIn("get_allocation()", drawn)

    def test_the_widget_tree_is_dumped_once_drawn(self):
        # The store frame carries a dark circle with a white X half outside the
        # window's top-left corner. Our lights draw no glyph at rest, by CSS, and
        # it appears in no other window's frame, so it is this window's and has to
        # be named before it is removed. The dump names it.
        body = (STORE_DIR / "storewindow.py").read_text(encoding="utf-8")
        self.assertIn("def _widget_tree(window, tag):", body)
        self.assertIn("store-tree.txt", body)
        drawn = body.split("def drawn():", 1)[1].split("GLib.timeout_add", 1)[0]
        self.assertIn("_widget_tree(window,", drawn)
