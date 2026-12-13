"""Tests for the screenshot tool: the capture commands, the annotations, and the
Arabic reading, with the numbers it actually achieves on this machine.

The OCR tests render Arabic with Pango (so the letters are joined the way a
screen joins them) and read it back with tesseract. They skip, loudly, when the
Arabic language data is not installed, because a passing test that never ran is
worse than a skip.
"""

import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHOT_DIR = ROOT / "mkosi.extra/usr/lib/zient/shot"
CLI = SHOT_DIR / "zient-shot"

os.environ.setdefault("ZIENT_LOCALEDIR", str(ROOT / "mkosi.extra/usr/share/locale"))


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


S = load("zientshot", SHOT_DIR / "zientshot.py")


def tessdata():
    """Where the Arabic data is, if it is anywhere on this machine."""
    for candidate in (os.environ.get("TESSDATA_PREFIX"), "/tmp/tessdata",
                      "/usr/share/tesseract-ocr/4.00/tessdata"):
        if candidate and (Path(candidate) / "ara.traineddata").exists():
            return candidate
    return None


TESSDATA = tessdata()


def render(text, path, size=16, background=(1, 1, 1), ink=(0.05, 0.05, 0.05)):
    """Draw text the way a screen draws it: shaped, joined, anti-aliased."""
    import cairo
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, 900, 400)
    context = cairo.Context(surface)
    context.set_source_rgb(*background)
    context.paint()
    layout = PangoCairo.create_layout(context)
    layout.set_font_description(Pango.FontDescription("Noto Sans Arabic %d" % size))
    layout.set_text(text, -1)
    layout.set_width(860 * Pango.SCALE)
    layout.set_wrap(Pango.WrapMode.WORD)
    context.set_source_rgb(*ink)
    context.move_to(20, 20)
    PangoCairo.show_layout(context, layout)
    surface.write_to_png(str(path))
    return path


class Capture(unittest.TestCase):
    def test_a_region_is_passed_to_the_wayland_tool(self):
        argv = S.capture_command(region=(10, 20, 300, 200), tool="grim")
        self.assertEqual(argv[:3], ["grim", "-g", "10,20 300x200"])

    def test_gnome_screenshot_picks_the_region_itself(self):
        argv = S.capture_command(tool="gnome-screenshot", target="/tmp/x.png")
        self.assertIn("-a", argv)
        argv = S.capture_command(full=True, tool="gnome-screenshot", target="/tmp/x.png")
        self.assertNotIn("-a", argv)
        argv = S.capture_command(window=True, tool="gnome-screenshot", target="/tmp/x.png")
        self.assertIn("-w", argv)

    def test_no_tool_at_all_says_what_to_install(self):
        original = shutil.which
        shutil.which = lambda name: None
        try:
            with self.assertRaises(RuntimeError) as caught:
                S.capture_command()
        finally:
            shutil.which = original
        self.assertIn("gnome-screenshot", str(caught.exception))


class Clipboard(unittest.TestCase):
    def test_the_clipboard_command_is_a_real_tool(self):
        original = shutil.which
        shutil.which = lambda name: "/usr/bin/" + name if name == "wl-copy" else None
        try:
            self.assertEqual(S.clipboard_command(), ["wl-copy"])
        finally:
            shutil.which = original

    def test_empty_text_is_refused(self):
        with self.assertRaises(ValueError):
            S.copy("")


class Text(unittest.TestCase):
    def test_invisible_direction_marks_are_stripped(self):
        self.assertEqual(S.normalize("\u200fمرحبا\u200e"), "مرحبا")

    def test_runs_of_spaces_are_collapsed(self):
        self.assertEqual(S.normalize("a    b\n\n  c  "), "a b\nc")

    def test_mixed_scripts_on_one_line_are_flagged(self):
        self.assertTrue(S.mixed_direction("Wi-Fi متصل"))
        self.assertIsNotNone(S.warning_for("حجم الملف 12 MB"))

    def test_arabic_alone_is_not_flagged(self):
        self.assertFalse(S.mixed_direction("التحديثات جاهزة للتثبيت"))
        self.assertIsNone(S.warning_for("التحديثات جاهزة للتثبيت"))

    def test_a_file_that_is_not_there(self):
        with self.assertRaises(ValueError):
            S.ocr("/nonexistent/shot.png")

    def test_a_missing_language_names_the_package(self):
        directory = tempfile.mkdtemp()
        try:
            image = render("x", Path(directory) / "shot.png")
            with self.assertRaises(RuntimeError) as caught:
                S.ocr(image, langs="ara", tessdata=directory)
        finally:
            shutil.rmtree(directory, ignore_errors=True)
        self.assertIn("tesseract-ocr-ara", str(caught.exception))


@unittest.skipUnless(TESSDATA, "the Arabic OCR data is not installed here (tesseract-ocr-ara)")
class ArabicReading(unittest.TestCase):
    """What Arabic OCR actually gives on this machine, measured."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def read(self, text, size=16, **kwargs):
        path = render(text, Path(self.dir) / "shot.png", size=size, **kwargs)
        return S.ocr(path, tessdata=TESSDATA)

    def test_a_short_ui_line_reads_back_exactly(self):
        result = self.read("التحديثات جاهزة للتثبيت")
        self.assertEqual(S.character_error_rate("التحديثات جاهزة للتثبيت", result["text"]), 0.0)

    def test_a_sentence_reads_back_exactly(self):
        text = "افتح الملف ثم اضغط على حفظ. يمكنك الرجوع إلى الحالة السابقة في أي وقت."
        self.assertEqual(S.character_error_rate(text, self.read(text)["text"]), 0.0)

    def test_screen_like_colours_still_read(self):
        text = "المستخدم لا يحتاج إلى طرفية لإكمال هذه الخطوة"
        result = self.read(text, size=15, background=(0.94, 0.94, 0.94), ink=(0.25, 0.25, 0.25))
        self.assertEqual(S.character_error_rate(text, result["text"]), 0.0)

    def test_small_text_is_still_readable(self):
        text = "التحديثات جاهزة للتثبيت"
        for size in (12, 14, 20):
            result = self.read(text, size=size)
            self.assertLess(S.character_error_rate(text, result["text"]), 0.1, size)

    def test_several_lines_come_back_in_reading_order(self):
        lines = ["الإعدادات العامة", "التحديثات جاهزة للتثبيت", "اضغط على تثبيت الآن"]
        result = self.read("\n".join(lines))
        self.assertEqual(result["lines"], lines)

    def test_punctuation_is_the_known_small_error(self):
        """Arabic commas come back as Latin ones; the words are right."""
        text = "قائمة التسوق: حليب، خبز، زيت"
        result = self.read(text)
        self.assertLess(S.character_error_rate(text, result["text"]), 0.15)
        self.assertIn("قائمة التسوق", result["text"])

    def test_a_line_mixing_arabic_and_latin_is_flagged_when_both_survive(self):
        result = self.read("Wi-Fi متصل")
        self.assertTrue(result["warning"] or S.mixed_direction(result["text"]) is False)

    def test_the_mixed_case_is_measurably_weak(self):
        """The honest number: a mixed line is much worse than an Arabic one."""
        pure = "التحديثات جاهزة للتثبيت"
        mixed = "Wi-Fi متصل"
        pure_rate = S.character_error_rate(pure, self.read(pure)["text"])
        mixed_rate = S.character_error_rate(mixed, self.read(mixed)["text"])
        self.assertLess(pure_rate, 0.05)
        self.assertGreater(mixed_rate, 0.2, "if this ever passes, the warning can be removed")


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_cli(self, *args, **env_extra):
        env = dict(os.environ)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        if TESSDATA:
            env["TESSDATA_PREFIX"] = TESSDATA
        env.update(env_extra)
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=env)

    def test_a_dry_run_says_what_it_would_run(self):
        result = self.run_cli("screen", "--dry-run", "--save", str(Path(self.dir) / "x.png"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("gnome-screenshot", result.stdout)

    def test_ocr_prints_the_text(self):
        if not TESSDATA:
            self.skipTest("no Arabic OCR data here")
        image = render("التحديثات جاهزة للتثبيت", Path(self.dir) / "in.png")
        result = self.run_cli("ocr", str(image))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("التحديثات جاهزة للتثبيت", result.stdout)

    def test_ocr_can_copy_to_the_clipboard(self):
        if not TESSDATA:
            self.skipTest("no Arabic OCR data here")
        image = render("التحديثات جاهزة للتثبيت", Path(self.dir) / "in.png")
        fake = Path(self.dir) / "bin"
        fake.mkdir()
        target = Path(self.dir) / "clipboard.txt"
        (fake / "wl-copy").write_text("#!/bin/sh\ncat > '%s'\n" % target)
        (fake / "wl-copy").chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = "%s:%s" % (fake, env["PATH"])
        result = self.run_cli("ocr", str(image), "--copy", PATH=env["PATH"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("التحديثات جاهزة للتثبيت", target.read_text())

    def test_annotate_draws_on_the_screenshot(self):
        from PIL import Image

        image = render("ملاحظة", Path(self.dir) / "in.png")
        out = Path(self.dir) / "out.png"
        result = self.run_cli("annotate", str(image), str(out), "--box", "0,0,200,60")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.exists())
        self.assertNotEqual(Image.open(image).tobytes(), Image.open(out).tobytes())

    def test_annotate_with_nothing_to_draw_says_so(self):
        image = render("x", Path(self.dir) / "in.png")
        result = self.run_cli("annotate", str(image), str(Path(self.dir) / "o.png"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing to draw", result.stderr)


if __name__ == "__main__":
    unittest.main()
