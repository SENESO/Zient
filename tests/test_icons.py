"""The icon set: one grid, one stroke, one theme that wins over Adwaita."""
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import importlib.util

spec = importlib.util.spec_from_file_location("icons_build", ROOT / "tools/icons-build.py")
icons_build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icons_build)

import iconplate
import phosphor_fill

THEME = ROOT / "mkosi.extra/usr/share/icons/Zient"
OVERRIDE = ROOT / "mkosi.extra/usr/share/glib-2.0/schemas/99_zient.gschema.override"


class TheSet(unittest.TestCase):
    def test_every_icon_is_installed_where_the_table_says(self):
        for name, entry in icons_build.ICONS.items():
            category = entry[0]
            path = THEME / "scalable" / category / (name + ".svg")
            self.assertTrue(path.is_file(), path)

    def test_the_files_match_the_table(self):
        """Editing an SVG by hand would break the shared grid silently."""
        for name, entry in icons_build.ICONS.items():
            category, body = entry[0], entry[1]
            stroke = entry[2] if len(entry) > 2 else icons_build.STROKE
            path = THEME / "scalable" / category / (name + ".svg")
            self.assertEqual(path.read_text(encoding="utf-8"),
                             icons_build.render(body, stroke), name)

    def test_one_grid_one_stroke(self):
        for name, entry in icons_build.ICONS.items():
            category = entry[0]
            text = (THEME / "scalable" / category / (name + ".svg")).read_text(encoding="utf-8")
            self.assertIn('width="16" height="16" viewBox="0 0 16 16"', text, name)
            declared = entry[2] if len(entry) > 2 else 1.5
            self.assertIn('stroke-width="%s"' % declared, text, name)
            self.assertIn('stroke-linecap="round"', text, name)

    def test_symbolic_icons_are_drawn_in_black_so_gtk_can_recolour_them(self):
        for name, entry in icons_build.ICONS.items():
            category = entry[0]
            text = (THEME / "scalable" / category / (name + ".svg")).read_text(encoding="utf-8")
            self.assertIn('stroke="#000000"', text, name)
            colours = set(re.findall(r"#[0-9a-fA-F]{3,6}", text))
            self.assertEqual(colours, {"#000000"}, "%s uses %s" % (name, colours))

    def test_names_end_in_symbolic(self):
        for name in icons_build.ICONS:
            self.assertTrue(name.endswith("-symbolic"), name)

    def test_shapes_stay_inside_the_grid(self):
        for name, entry in icons_build.ICONS.items():
            category, body = entry[0], entry[1]
            for number in re.findall(r"-?[0-9]+(?:\.[0-9]+)?", body):
                value = float(number)
                self.assertTrue(-0.01 <= value <= 16.01, "%s: %s is off the grid" % (name, number))


class TheTheme(unittest.TestCase):
    def test_the_theme_inherits_colloid_then_papirus(self):
        # What we drew wins; what we did not draw comes from Colloid, then from
        # Papirus, and Adwaita is the last resort rather than the second one.
        # WhiteSur's icon theme is deliberately absent: it redraws Apple's icons
        # and its GPL covers the author's work, not Apple's trade dress.
        index = (THEME / "index.theme").read_text(encoding="utf-8")
        self.assertIn("Inherits=MacTahoe-dark,WhiteSur-dark,Colloid-Dark,Papirus-Dark,Adwaita,hicolor", index)
        # WhiteSur used to be deliberately absent here, because its icon theme
        # redraws Apple's icons and its licence covers the author's work rather
        # than Apple's trade dress. The same is true of MacTahoe's, and he asked
        # for ready-made Mac icons anyway: that decision is his, and it is
        # recorded here so nobody later reads the chain as an accident.

    def test_every_category_directory_is_declared(self):
        index = (THEME / "index.theme").read_text(encoding="utf-8")
        for category in {entry[0] for entry in icons_build.ICONS.values()}:
            self.assertIn("[scalable/%s]" % category, index)

    def test_every_directory_the_theme_has_is_declared(self):
        # A directory that exists but is not in Directories is invisible to icon
        # lookup, and the fallback is silent: our own apps resolved to Adwaita in
        # run 101 because scalable/apps was never declared, and the change that
        # declared it was lost in a rebase without a single test noticing.
        index = (THEME / "index.theme").read_text(encoding="utf-8")
        declared = index.split("Directories=", 1)[1].splitlines()[0].split(",")
        for path in sorted(THEME.iterdir()):
            if path.name == "scalable" and path.is_dir():
                for category in sorted(path.iterdir()):
                    if category.is_dir():
                        self.assertIn("scalable/%s" % category.name, declared,
                                      "scalable/%s is not in Directories" % category.name)
        # The masker writes into <out>/<size>/apps, so those have to be declared
        # too or the masked third-party icons resolve to nothing.
        for size in (512, 256, 128, 64, 48, 32):
            self.assertIn("%d/apps" % size, declared)

    def test_the_desktop_uses_our_theme_which_inherits_colloid(self):
        # Selecting a parent theme directly dropped our applications' icons and
        # filled the dock with one generic diamond (run 79). Ours wins, Colloid
        # fills the gaps, Papirus catches what Colloid misses.
        override = OVERRIDE.read_text(encoding="utf-8")
        self.assertIn("icon-theme='Zient'", override)
        index = (ROOT / "mkosi.extra/usr/share/icons/Zient/index.theme").read_text(encoding="utf-8")
        self.assertIn("Inherits=MacTahoe-dark,WhiteSur-dark,Colloid-Dark,Papirus-Dark,Adwaita,hicolor", index)
        # The theme it inherits is fetched at build time, pinned by version and
        # checksum: vendoring it cost 52 MB of repository for a theme that is
        # not packaged in Ubuntu.
        provenance = (ROOT / "tools/colloid/README.md").read_text(encoding="utf-8")
        self.assertIn("SHA-256", provenance)
        self.assertIn("2026-08-10", provenance)
        self.assertTrue((ROOT / "tools/colloid/install.sh").is_file())
        self.assertTrue((ROOT / "tools/colloid/LICENSE").is_file())
        self.assertTrue((ROOT / "mkosi.conf.d/20-packages-desktop.conf").read_text(
            encoding="utf-8").count("papirus-icon-theme") == 1)

    def test_the_generator_is_idempotent(self):
        """Running it twice must not rewrite files; drift means someone edited output."""
        first = subprocess.run([sys.executable, str(ROOT / "tools/icons-build.py")],
                               capture_output=True, text=True, check=True)
        self.assertEqual(first.stdout.strip(), "already current")


class NoStraySizes(unittest.TestCase):
    def test_no_code_hardcodes_a_text_size(self):
        """Sizes come from the scale; anything else is a bug the theme cannot fix."""
        offenders = []
        for path in list(ROOT.glob("tools/*.py")) + list(ROOT.glob("tests/*.py")):
            if path.name in {"theme-build.py", "test_theme.py", "test_icons.py"}:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "font-size" in line and "zient-" not in line:
                    offenders.append("%s:%d" % (path.name, number))
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()


class TheAppIcons(unittest.TestCase):
    """One geometry for every app icon: same canvas, same mark, same stroke."""

    APPS_DIR = THEME / "scalable" / "apps"

    def test_every_app_with_a_launcher_entry_has_an_icon(self):
        for desktop in (ROOT / "mkosi.extra/usr/share/applications").glob("*.desktop"):
            text = desktop.read_text(encoding="utf-8")
            # NoDisplay=true is an entry with no tile: the app grid does not list
            # it, so it needs no app icon. io.zient.Launcher is one of those - the
            # app is installed and runs, and it is not a grid tile.
            if re.search(r"^NoDisplay=true$", text, re.M):
                continue
            for name in re.findall(r"^Icon=(\S+)$", text, re.M):
                if not name.startswith("io.zient."):
                    continue  # an Adwaita icon name, which the theme inherits
                self.assertTrue((self.APPS_DIR / (name + ".svg")).is_file(), name)

    def test_every_app_icon_is_on_the_shared_canvas(self):
        canvas = iconplate.CANVAS
        for name in icons_build.APPS:
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            self.assertIn('width="%d" height="%d" viewBox="0 0 %d %d"'
                          % (canvas, canvas, canvas, canvas), text, name)

    def test_the_mark_is_a_superellipse_not_a_rounded_rectangle(self):
        # The plate is 87.5% of the canvas now, so the outline is drawn at that
        # size and translated into place; the shape itself is unchanged.
        mark = iconplate.squircle(iconplate.CANVAS * iconplate.PLATE_SIDE)
        for name in icons_build.APPS:
            if name in self.OBJECTS:
                continue
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            self.assertIn(mark, text, name)
            # The plate is the first thing drawn: nothing rectangular before it.
            self.assertLess(text.index(mark),
                            text.find("<rect") if "<rect" in text else len(text), name)

    def test_every_app_icon_has_exactly_two_gradient_stops(self):
        # The plate has two stops. An object icon carries its own gradients on
        # top - paper, leather, pencil, metal - so the two-stop rule is the
        # plate's, and the object's are checked only for having stops at all.
        for name in icons_build.APPS:
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            if name in self.OBJECTS:
                self.assertGreaterEqual(text.count("<stop"), 2, name)
            else:
                self.assertEqual(text.count("<stop"), 2, name)

    # The six that are objects rather than glyphs on a plate, drawn in
    # tools/appobjects.py, each following the macOS icon for the same job. macOS
    # is not all objects - App Store is a blue plate with a white composition,
    # Terminal a black plate with a prompt - so these two tests scope to the
    # glyph icons, which is where the rule they check still holds.
    # Taken from the module, so the list cannot drift from what is actually
    # drawn: Shot left it when MacTahoe's own artwork replaced it.
    import appobjects
    OBJECTS = tuple(sorted(list(appobjects.OBJECTS) + list(appobjects.PLATE_OBJECTS)))

    def test_glyphs_use_their_declared_artwork_and_optical_scale(self):
        for name, (glyph, _, _) in icons_build.APPS.items():
            if name in self.OBJECTS:
                continue
            if name in icons_build.SESSION_INK:
                box, body = (0, 0, 100, 100), icons_build.SESSION_INK[name]
            else:
                box, body = phosphor_fill.GLYPHS[glyph]
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            self.assertIn(body, text, name)
            self.assertIn("scale(%.6f)" % iconplate.place(box)[0], text, name)

    def test_session_tiles_match_the_pinned_desktop_entries(self):
        defaults = ROOT / "mkosi.extra/etc/dconf/db/local.d/20-zient-desktop"
        favorites = next(line for line in defaults.read_text().splitlines()
                         if line.startswith("favorite-apps="))
        desktop_dir = ROOT / "mkosi.extra/usr/share/applications"
        used = set()
        for desktop_id in re.findall(r"'([^']+)[.]desktop'", favorites):
            if desktop_id == "org.gnome.Nautilus":
                used.add(desktop_id)
            else:
                entry = (desktop_dir / (desktop_id + ".desktop")).read_text()
                used.add(re.search(r"^Icon=(.+)$", entry, re.M).group(1))
        self.assertEqual(used, set(icons_build.SESSION_TILES))
        self.assertEqual(used, set(icons_build.SESSION_INK))

    def test_nothing_but_white_is_drawn_on_the_mark(self):
        for name in icons_build.APPS:
            if name in self.OBJECTS:
                continue
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            glyph = text.split("<g transform=", 1)[1]
            self.assertNotIn('stroke="#', glyph, name)
            self.assertNotIn('fill="#', glyph.replace('fill="#FFFFFF"', "", 1), name)

    def test_a_bare_object_carries_no_plate(self):
        # The user settled it: the natural one is not in the middle of a plate.
        # An object icon is the object, drawn on the canvas; only the apps whose
        # macOS icon really is a plate get a plate. What a bare object does carry
        # is the frame's own silhouette as a clip, so nothing crosses it - that is
        # docs/icon-spec.md section 1, and it is not a plate: there is no plate
        # gradient and no plate rect behind the drawing.
        import appobjects
        for name in appobjects.OBJECTS:
            text = (self.APPS_DIR / (name + ".svg")).read_text(encoding="utf-8")
            self.assertNotIn('id="plate-', text, name)
            self.assertEqual(text.count("<clipPath "), 1, name)
            self.assertIn('id="frame-clip"', text, name)

    def test_a_white_glyph_stays_readable_on_every_hue(self):
        def luminance(colour):
            parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
            return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

        for name, (_, light, dark) in icons_build.APPS.items():
            for colour in (light, dark):
                ratio = 1.05 / (luminance(colour) + 0.05)
                self.assertGreaterEqual(ratio, 3.0, "%s: %s is %.2f:1 against white" % (name, colour, ratio))

    def test_the_app_icon_set_is_one_hue_per_app(self):
        hues = [light for _, light, _ in icons_build.APPS.values()]
        self.assertEqual(len(hues), len(set(hues)))


class TheDistroMark(unittest.TestCase):
    NAMES = ("distributor-logo.svg", "distributor-logo-zient.svg", "zient-logo.svg")

    def test_every_name_gnome_asks_for_is_the_same_mark(self):
        texts = set()
        for name in self.NAMES:
            path = ROOT / "mkosi.extra/usr/share/icons/hicolor/scalable/apps" / name
            self.assertTrue(path.is_file(), name)
            texts.add(path.read_text(encoding="utf-8"))
        self.assertEqual(len(texts), 1, "the three logo files have drifted apart")

    def mark(self):
        return (ROOT / "mkosi.extra/usr/share/icons/hicolor/scalable/apps/zient-logo.svg").read_text(encoding="utf-8")

    def test_the_mark_is_built_on_the_app_icon_geometry(self):
        text = self.mark()
        mark = iconplate.squircle(iconplate.CANVAS * iconplate.PLATE_SIDE)
        self.assertIn(mark, text)
        # One plate, drawn once: the rim that used to draw it a second time is
        # gone, because Apple's plates have no rim.
        self.assertEqual(text.count(mark), 1)

    def test_the_mark_is_a_filled_form_not_a_stroke_drawing(self):
        # A stroke drawing dies at 32 pixels: the thin line turns to mush before
        # the shape reads. The mark is filled, like every vendor mark it is
        # judged against, and every glyph path says so itself.
        glyph = self.mark().rsplit("<g transform=", 1)[1]
        paths = glyph.split("<path d=")[1:]
        self.assertEqual(len(paths), 3, "the mark is three filled planes")
        for path in paths:
            self.assertIn('stroke="none"', path)
            self.assertIn('fill="#FFFFFF"', path)

    def test_the_mark_has_exactly_two_values(self):
        # Two planes of one colour: the front face at full strength and the back
        # face at half. A third value would be a third plane and a muddier mark.
        text = self.mark()
        self.assertEqual(text.count("fill-opacity"), 1)
        self.assertIn('fill-opacity="%s"' % icons_build.APP_LOGO_BACK, text)
        self.assertGreater(icons_build.APP_LOGO_BACK, 0.4)
        self.assertLess(icons_build.APP_LOGO_BACK, 0.7)

    def test_the_letter_stays_inside_the_glyph_box(self):
        # The letter is drawn on the 16 grid and must keep the family's margin:
        # a glyph that touches the tile edge reads as a mistake at dock size.
        import re
        body = icons_build.LOGO
        numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", re.sub(r"(?:fill|stroke|opacity)[a-z-]*=\"[^\"]*\"", "", body))]
        xs = numbers[0::2]
        ys = numbers[1::2]
        self.assertGreaterEqual(min(xs), 3.0)
        self.assertLessEqual(max(xs), 13.0)
        self.assertGreaterEqual(min(ys), 3.0)
        self.assertLessEqual(max(ys), 13.0)

    def test_the_mark_is_registered_as_a_glyph_of_the_family(self):
        self.assertEqual(icons_build.APP_GLYPHS["logo"], icons_build.LOGO)

    def test_the_mark_is_not_the_placeholder_any_more(self):
        text = (ROOT / "mkosi.extra/usr/share/icons/hicolor/scalable/apps/zient-logo.svg").read_text(encoding="utf-8")
        self.assertNotIn("placeholder", text.lower())

class TheMaskerLog(unittest.TestCase):
    """Every desktop entry is named, with the icon it asked for and the outcome.

    The failure lines alone could not answer why KDE Connect's tiles carry
    upstream's grey circle instead of our plate: a log that only speaks when
    something is missing cannot say whether an app was skipped, shared an icon
    name with another entry, or was never seen at all.
    """

    def test_each_desktop_entry_is_accounted_for_by_name(self):
        body = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")
        self.assertIn('"  masking %s (Icon=%s)"', body)
        self.assertIn('"  no artwork for %s (Icon=%s)"', body)
        self.assertIn('"  already named by an earlier entry: %s (Icon=%s)"', body)

class TheHideList(unittest.TestCase):
    """Which entries leave the grid, and why each one is on the list.

    Evidence: run 49711855874's masker.txt says "catalogue names 89 apps: 72
    resolved to an icon, 17 have none", and its "no icon for:" line names the
    seventeen. Twelve of them are command-line tools whose packages ship a
    desktop entry - a tile is a claim that there is an application behind it, and
    a tool with no window is not one.
    """

    HIDE = ROOT / "tools/hide-desktop-entries.txt"
    TOOL = ROOT / "tools/desktop-hide.py"

    def listed(self):
        rows = {}
        for raw in self.HIDE.read_text(encoding="utf-8").splitlines():
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            name, _, reason = raw.partition("\t")
            rows[name.strip()] = reason.strip()
        return rows

    def test_every_listed_entry_says_why(self):
        rows = self.listed()
        self.assertGreaterEqual(len(rows), 10)
        for name, reason in rows.items():
            self.assertTrue(reason, "%s is on the hide list with no reason" % name)

    def test_the_list_holds_desktop_files_not_catalogue_names(self):
        # The first version of this list was built from the catalogue's app ids
        # and twelve of its seventeen lines named files no package installs: the
        # tool reported no-such-entry for ever, and a list with entries that do
        # not exist teaches a reader that the list is unreliable. The masker's log
        # names the installed desktop files; a catalogue id is not one.
        rows = self.listed()
        for name in ("dotnet-sdk", "nodejs", "python-tools", "rust-toolchain",
                     "go-toolchain", "openjdk", "podman", "postgresql",
                     "openssh-server", "tmux", "gamemode", "mangohud"):
            self.assertNotIn(name, rows,
                             "%s is a catalogue id, not a desktop file the image installs" % name)
        # This one is a real desktop file, and its Icon= is an absolute path.
        self.assertIn("python3.14", rows)
        # These five need artwork, not hiding: they are applications.
        for name in ("obs-studio", "zeroad", "luanti", "gnome-sushi",
                     "gnome-shell-extension-manager"):
            self.assertNotIn(name, rows,
                             "%s is an application; hiding it is not the fix" % name)

    def test_the_services_and_handlers_are_named_by_their_desktop_file(self):
        rows = self.listed()
        for name in ("org.kde.kded6", "org.kde.kiod6", "org.gnome.goa-daemon",
                     "ktelnetservice6", "nautilus-autorun-software"):
            self.assertIn(name, rows, "%s is a service or handler still in the grid" % name)

    def test_the_kde_connect_duplicates_are_hidden_but_the_application_is_not(self):
        rows = self.listed()
        for name in ("org.kde.kdeconnect.daemon", "org.kde.kdeconnect.handler",
                     "org.kde.kdeconnect.nonplasma", "org.kde.kdeconnect.sms"):
            self.assertIn(name, rows, "%s shares Icon=kdeconnect and is still visible" % name)
        self.assertNotIn("org.kde.kdeconnect.app", rows,
                         "the application itself must stay in the grid")

    def test_a_glob_rule_covers_every_settings_panel(self):
        # A panel is not an application: on the reference, System Settings'
        # panels do not appear in Launchpad. Run 49716499647's masker.txt names 28
        # gnome-*-panel entries, and Printers and Search show as white glyphs
        # because those two entries ask for a -symbolic name.
        import fnmatch, subprocess, tempfile
        self.assertIn("*-panel.desktop", self.listed())
        for name in ("gnome-printers-panel.desktop", "gnome-search-panel.desktop",
                     "gnome-wifi-panel.desktop"):
            self.assertTrue(fnmatch.fnmatch(name, "*-panel.desktop"), name)
        # And it is expanded against the image rather than listed name by name.
        with tempfile.TemporaryDirectory() as root:
            apps = pathlib.Path(root) / "usr/share/applications"
            apps.mkdir(parents=True)
            for name in ("gnome-printers-panel.desktop", "gnome-search-panel.desktop",
                         "org.gnome.Terminal.desktop"):
                (apps / name).write_text("[Desktop Entry]\nName=X\n", encoding="utf-8")
            out = subprocess.run([sys.executable, str(self.TOOL), "--root", root],
                                 capture_output=True, text=True).stdout
            self.assertIn("hidden (2): gnome-printers-panel gnome-search-panel", out)
            for name in ("gnome-printers-panel.desktop", "gnome-search-panel.desktop"):
                text = (apps / name).read_text(encoding="utf-8")
                self.assertIn("NoDisplay=true", text)
            # An application is not caught by the rule.
            self.assertNotIn("NoDisplay", (apps / "org.gnome.Terminal.desktop").read_text(encoding="utf-8"))

    def test_it_hides_an_entry_rewrites_a_visible_one_and_is_idempotent(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as root:
            apps = pathlib.Path(root) / "usr/share/applications"
            apps.mkdir(parents=True)
            (apps / "python3.14.desktop").write_text("[Desktop Entry]\nType=Application\n", encoding="utf-8")
            (apps / "org.kde.kded6.desktop").write_text("[Desktop Entry]\nNoDisplay=false\n", encoding="utf-8")
            run = lambda: subprocess.run([sys.executable, str(self.TOOL), "--root", root],
                                         capture_output=True, text=True).stdout
            first = run()
            self.assertIn("hidden", first)
            self.assertIn("hidden (1): python3.14", first)
            self.assertIn("overridden:false (1): org.kde.kded6", first)
            self.assertIn("no-such-entry", first)  # the rest are not on this fake root
            self.assertIn("NoDisplay=true", (apps / "python3.14.desktop").read_text(encoding="utf-8"))
            text = (apps / "org.kde.kded6.desktop").read_text(encoding="utf-8")
            self.assertEqual(text.count("NoDisplay"), 1, text)
            self.assertIn("NoDisplay=true", text)
            second = run()
            self.assertIn("already", second)
            self.assertNotIn("hidden ", second)
            self.assertIn("0 changed", second)

class TheHiddenEntriesInTheMasker(unittest.TestCase):
    """An entry the grid does not show is not an application to draw for.

    Run 49716499647's masker still said "catalogue names 89 apps: 72 resolved to
    an icon, 17 have none" after the command-line entries were hidden, because
    NoDisplay=true does not remove the desktop file. The count has to describe
    what a person can see, and the skip has to be on the parsed key: a
    NoDisplay=true inside a comment or a translated key is not the entry saying
    it should be hidden.
    """

    def setUp(self):
        self.source = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")

    def test_the_skip_is_on_the_parsed_key_not_on_the_text(self):
        self.assertIn("def entry_keys(", self.source)
        self.assertIn("def is_hidden(", self.source)
        self.assertIn('if "[" in key:', self.source)  # a localized key is not the key
        self.assertIn('group != "Desktop Entry"', self.source)
        self.assertIn('get("NoDisplay", "").lower() == "true"', self.source)

    def test_our_own_apps_are_masked_even_when_they_are_hidden(self):
        # NoDisplay means "do not list me in the app grid"; it says nothing about
        # artwork. io.zient.FirstRun is hidden and ours, and the first skip left
        # it unplated - a fault that would surface months later in a screenshot
        # nobody expected.
        source = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")
        self.assertIn("OUR_APPS = (", source)
        self.assertIn('"io.zient.FirstRun"', source)
        self.assertIn("although it is hidden: it is one of ours", source)
        for name in ("io.zient.Store", "io.zient.Files", "io.zient.Phone"):
            self.assertIn('"%s"' % name, source)
        # The exception is checked before the entry is counted as skipped.
        block = source.split("if is_hidden(text):", 1)[1].split("hidden.append(", 1)[0]
        self.assertIn("OUR_APPS", block)

    def test_the_hidden_entries_are_counted_and_named(self):
        self.assertIn('skipped %d entries marked NoDisplay: %s', self.source)
        self.assertIn("installed, hidden = installed_icons(", self.source)
        # And they are not added to the mask.
        after = self.source.split("installed, hidden = installed_icons(", 1)[1]
        self.assertIn("for desktop_id, icon in installed:", after)

    def test_it_parses_what_a_person_meant(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("masker", ROOT / "tools/mask-app-icons.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(module.is_hidden("[Desktop Entry]\nName=X\nNoDisplay=true\n"))
        self.assertTrue(module.is_hidden("[Desktop Entry]\nNoDisplay = TRUE\n"))
        # None of these is the entry saying it should be hidden.
        self.assertFalse(module.is_hidden("[Desktop Entry]\nName=X\n# NoDisplay=true\n"))
        self.assertFalse(module.is_hidden("[Desktop Entry]\nName=X\nNoDisplay[de]=true\n"))
        self.assertFalse(module.is_hidden("[Desktop Entry]\nName=X\nNoDisplay=false\n"))
        self.assertFalse(module.is_hidden("[Other]\nNoDisplay=true\n[Desktop Entry]\nName=X\n"))

class TheVendoredArtwork(unittest.TestCase):
    """MacTahoe is vendored, and what we derive from it is GPL-3.0.

    The decision was the parent's on the user's "do what you want": MacTahoe
    (vinceliuice, GPL-3.0) over the MIT set with unmeasured coverage. The licence
    travels with the artwork, our derived tiles inherit it, and the sources ship.
    """

    VENDOR = ROOT / "mkosi.extra/usr/share/zient/vendor/mactahoe"

    def test_the_licence_travels_with_the_artwork(self):
        self.assertTrue((self.VENDOR / "COPYING").is_file(), "the GPL text is not beside the artwork")
        licence = (self.VENDOR / "COPYING").read_text(encoding="utf-8")
        self.assertIn("GNU GENERAL PUBLIC LICENSE", licence)
        self.assertIn("Version 3", licence)
        readme = (self.VENDOR / "README.md").read_text(encoding="utf-8")
        self.assertIn("vinceliuice/MacTahoe-icon-theme", readme)
        self.assertIn("GPL-3.0", readme)
        # Scope, in the vendor record itself.
        self.assertIn("only the icons the grid and the dock actually draw", readme)

    def test_the_first_derived_tile_is_terminal(self):
        tile = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps/org.gnome.Terminal.svg"
        self.assertTrue(tile.is_file(), "Terminal has no derived tile")
        body = tile.read_text(encoding="utf-8")
        self.assertIn("<svg", body)
        # The artwork's own ground, not a white glyph on our plate: the shape it
        # carries is a rounded tile.
        self.assertGreater(len(body), 1000)

    def test_the_masker_keeps_the_names_our_theme_already_ships(self):
        source = (ROOT / "tools/mask-app-icons.py").read_text(encoding="utf-8")
        self.assertIn("kept %d names our theme already ships", source)
        self.assertIn("names = [name for name in names if name not in ours]", source)

    def test_every_object_fits_inside_its_plate(self):
        # A rectangular body inside a squircle is clipped at the corners whatever
        # its size, so the guard is a build failure, not a habit: the object's
        # silhouette has to sit inside the plate's safe area (2 ** (-1/5) of the
        # side, where the squircle meets its own diagonal).
        import appobjects
        for name in appobjects.OBJECTS:
            fit = appobjects.check_fit(name)
            for margin in fit["margins"]:
                self.assertGreaterEqual(margin, appobjects.BARE_MARGIN - 1e-9, name)

    def test_an_object_that_reaches_the_outline_is_refused(self):
        import appobjects
        with self.assertRaises(ValueError):
            appobjects.check_fit("io.zient.Notes", (0.0, 100.0, 500.0, 500.0))
        with self.assertRaises(ValueError):
            appobjects.check_fit("io.zient.Notes", (100.0, 100.0, 1024.0, 500.0))
        # And a body that fits the canvas but not a plate is refused when the
        # icon is a plate icon.
        with self.assertRaises(ValueError):
            appobjects.check_fit("io.zient.Notes", (80.9, 5.1, 946.2, 1010.7), plate=True)
