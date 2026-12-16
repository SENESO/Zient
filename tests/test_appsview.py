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

    def test_it_lists_the_applications_the_desktop_offers(self):
        # --list is the one path a test image can run: no display, no window.
        self.assertIn('if "--list" in args:', self.source)
        self.assertIn("app.should_show()", self.source)


if __name__ == "__main__":
    unittest.main()
