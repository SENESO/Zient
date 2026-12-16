"""The Apps view window: the code that has to run before any pixel of it exists.

Run 244 is why this file exists. Its launcher click drew nothing, and the
window's own constructor raised on the first build: fill() read a filter the
window had never set, so the app died before it was mapped and the only record
was a traceback the capture did not read. A syntax error or an attribute read
before its assignment is not visible in a photograph of a desktop that did not
change, so it is checked here.
"""

import pathlib
import py_compile
import re
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "mkosi.extra/usr/lib/zient/appsview/zient-appsview"


class TheWindow(unittest.TestCase):
    def setUp(self):
        self.source = SCRIPT.read_text(encoding="utf-8")

    def test_it_compiles(self):
        # py_compile rather than import: GTK4 is not in the test image, and an
        # import that cannot happen is not a syntax check.
        with tempfile.TemporaryDirectory() as cache:
            py_compile.compile(str(SCRIPT), cfile=str(pathlib.Path(cache) / "a.pyc"),
                               doraise=True)

    def test_nothing_reads_the_window_size_before_it_is_worked_out(self):
        # Run 259's appsview-run.txt: "AttributeError: 'Window' object has no
        # attribute 'window_width'" raised from set_default_size in the
        # constructor, so the window never mapped. The size comes from the
        # monitor, and nothing may ask for it before that has run.
        window = self.source.split("class Window(", 1)[1]
        constructor = window.split("def _load_css", 1)[0]
        self.assertLess(constructor.index("self.window_width = round("),
                        constructor.index("self.set_default_size("))

    def test_the_filter_is_set_before_the_first_fill(self):
        window = self.source.split("class Window(", 1)[1]
        constructor = window.split("def _load_css", 1)[0]
        self.assertIn('self._filter = ""', constructor)
        self.assertLess(constructor.index('self._filter = ""'),
                        constructor.index("self.fill()"))

    def test_every_attribute_the_first_fill_reads_is_set(self):
        # _visible() is the first build's only reader of window state.
        visible = self.source.split("def _visible", 1)[1].split("def ", 1)[0]
        for name in set(re.findall(r"self\.(_[a-z_]+)", visible)):
            self.assertIn(f"self.{name} =", self.source,
                          f"_visible reads self.{name}, which nothing assigns")

    def test_the_window_has_no_titlebar_but_is_still_decorated(self):
        # The reference's top edge is the search row: no header bar, no window
        # buttons. Run 252 drew GTK's default header saying "Apps" with two of
        # its three lights, and run 257 is what undecorating cost - an
        # undecorated transparent surface did not map, so there was no window in
        # the frame at all. The decoration stays and the titlebar is emptied.
        self.assertIn("set_titlebar(Gtk.Box())", self.source)
        self.assertNotIn("set_decorated(False)", self.source)

    def test_a_name_is_never_truncated(self):
        # "Color Profile ..." and "Language Su..." were ellipsized to the cell.
        self.assertNotIn("set_ellipsize(3)", self.source)
        self.assertIn("label.set_wrap(True)", self.source)

    def test_a_settings_panel_is_not_an_application(self):
        # The rule docs/apps-view-spec.md states, applied in code.
        self.assertIn("PANEL_CATEGORIES", self.source)
        self.assertIn("X-GNOME-Settings-Panel", self.source)
        self.assertIn("NOT_IN_THE_APPS_VIEW", self.source)

    def test_one_program_is_one_tile(self):
        # Two entries both called "Screenshot" in run 252's grid.
        self.assertIn("chosen[name] = app", self.source)

    def test_it_lists_the_applications_the_desktop_offers(self):
        # --list is the one path a test image can run: no display, no window.
        self.assertIn('if "--list" in args:', self.source)
        self.assertIn("app.should_show()", self.source)


if __name__ == "__main__":
    unittest.main()
