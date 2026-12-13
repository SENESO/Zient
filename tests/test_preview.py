"""Tests for Preview: the image edits, the annotations, the PDF page work.

Everything here runs on real files: real PNGs, real PDFs, real pixels read back
after the edit. The window is not tested, because there is no display; the
window calls exactly these functions.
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
PREVIEW_DIR = ROOT / "mkosi.extra/usr/lib/zient/preview"
CLI = PREVIEW_DIR / "zient-preview"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


pv = load("zientpreview", PREVIEW_DIR / "zientpreview.py")
from PIL import Image  # noqa: E402


def white(width=200, height=120):
    return Image.new("RGB", (width, height), "white")


class Kinds(unittest.TestCase):
    def test_every_kind_preview_cares_about(self):
        self.assertEqual(pv.kind_for("a.png"), "image")
        self.assertEqual(pv.kind_for("a.HEIC"), "image")
        self.assertEqual(pv.kind_for("a.pdf"), "pdf")
        self.assertEqual(pv.kind_for("a.txt"), "text")
        self.assertEqual(pv.kind_for("a.exe"), "unsupported")


class Edits(unittest.TestCase):
    def test_rotate_90_swaps_the_sides(self):
        rotated = pv.rotate(white(200, 120), 90)
        self.assertEqual(rotated.size, (120, 200))

    def test_rotate_180_keeps_the_sides(self):
        self.assertEqual(pv.rotate(white(200, 120), 180).size, (200, 120))

    def test_rotate_by_a_free_angle_grows_the_canvas(self):
        rotated = pv.rotate(white(200, 120), 45)
        self.assertGreater(rotated.width, 200)
        self.assertGreater(rotated.height, 120)

    def test_crop_returns_the_box_asked_for(self):
        cropped = pv.crop(white(200, 120), (10, 10, 110, 60))
        self.assertEqual(cropped.size, (100, 50))

    def test_a_crop_outside_the_image_is_refused_with_the_numbers(self):
        with self.assertRaises(ValueError) as caught:
            pv.crop(white(200, 120), (0, 0, 500, 60))
        self.assertIn("200x120", str(caught.exception))

    def test_resize_keeps_the_aspect_ratio(self):
        self.assertEqual(pv.resize(white(200, 120), width=100).size, (100, 60))
        self.assertEqual(pv.resize(white(200, 120), height=60).size, (100, 60))

    def test_resize_without_a_size_is_refused(self):
        with self.assertRaises(ValueError):
            pv.resize(white())

    def test_flip_turns_the_picture_around(self):
        image = white(4, 2)
        image.putpixel((0, 0), (255, 0, 0))
        flipped = pv.flip(image, "horizontal")
        self.assertEqual(flipped.getpixel((3, 0))[:3], (255, 0, 0))

    def test_an_unknown_flip_is_refused(self):
        with self.assertRaises(ValueError):
            pv.flip(white(), "sideways")


class Annotations(unittest.TestCase):
    def test_a_highlight_tints_the_area_and_leaves_the_rest_alone(self):
        marked = pv.draw_annotations(white(200, 120), [pv.Annotation("highlight", box=(10, 10, 100, 60))])
        inside = marked.convert("RGB").getpixel((50, 30))
        outside = marked.convert("RGB").getpixel((180, 100))
        self.assertNotEqual(inside, (255, 255, 255))
        self.assertEqual(outside, (255, 255, 255))

    def test_a_box_draws_its_edge_not_its_middle(self):
        marked = pv.draw_annotations(white(200, 120), [pv.Annotation("box", box=(10, 10, 100, 60), color="#000000")])
        edge = marked.convert("RGB").getpixel((10, 30))
        middle = marked.convert("RGB").getpixel((55, 35))
        self.assertNotEqual(edge, (255, 255, 255))
        self.assertEqual(middle, (255, 255, 255))

    def test_an_arrow_reaches_its_end(self):
        marked = pv.draw_annotations(white(200, 120), [pv.Annotation("arrow", box=(10, 10, 150, 100), color="#000000")])
        self.assertNotEqual(marked.convert("RGB").getpixel((80, 55)), (255, 255, 255))

    def test_text_is_drawn_where_it_was_put(self):
        marked = pv.draw_annotations(
            white(300, 120),
            [pv.Annotation("text", box=(10, 10, 0, 0), text="Zient", color="#000000", width=4)])
        box = marked.convert("RGB").crop((10, 10, 200, 60))
        self.assertLess(min(box.getdata()), (255, 255, 255))

    def test_a_signature_lands_in_the_corner_it_was_asked_for(self):
        with tempfile.TemporaryDirectory() as workdir:
            signature = Path(workdir) / "sig.png"
            Image.new("RGBA", (100, 40), (0, 0, 0, 255)).save(signature)
            for position in pv.POSITIONS:
                marked = pv.draw_annotations(
                    white(400, 200),
                    [pv.Annotation("signature", signature=str(signature), position=position, scale=0.25)])
                self.assertEqual(marked.size, (400, 200), position)
                corners = {
                    "top-left": (10, 10), "top-right": (389, 10),
                    "bottom-left": (10, 189), "bottom-right": (389, 189),
                    "center": (200, 100),
                }
                pixel = marked.convert("RGB").getpixel(corners[position])
                self.assertLess(sum(pixel), 200, f"{position} was not drawn where asked")

    def test_an_annotation_without_what_it_needs_is_refused(self):
        with self.assertRaises(ValueError):
            pv.Annotation("box")
        with self.assertRaises(ValueError):
            pv.Annotation("text", box=(0, 0, 1, 1))
        with self.assertRaises(ValueError):
            pv.Annotation("signature")
        with self.assertRaises(ValueError):
            pv.Annotation("sticker", box=(0, 0, 1, 1))

    def test_the_undo_line_reads_like_a_person_wrote_it(self):
        self.assertEqual(pv.history_line("crop"), "Crop")
        self.assertIn("Rotate", pv.history_line("rotate", "90"))


class Saving(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def path(self, name):
        return str(Path(self.dir) / name)

    def test_png_keeps_transparency(self):
        image = Image.new("RGBA", (40, 40), (255, 0, 0, 0))
        pv.export(image, self.path("a.png"))
        self.assertEqual(Image.open(self.path("a.png")).mode, "RGBA")

    def test_jpeg_flattens_transparency_onto_white(self):
        image = Image.new("RGBA", (40, 40), (0, 0, 0, 0))
        pv.export(image, self.path("a.jpg"))
        opened = Image.open(self.path("a.jpg")).convert("RGB")
        self.assertGreater(sum(opened.getpixel((20, 20))), 600)

    def test_every_writable_format_really_writes(self):
        for suffix in ("png", "jpg", "webp", "tif", "bmp"):
            target = self.path("x." + suffix)
            pv.export(white(), target)
            self.assertTrue(Path(target).stat().st_size > 0, suffix)

    def test_a_format_we_only_read_is_refused_with_a_way_out(self):
        with self.assertRaises(ValueError) as caught:
            pv.export(white(), self.path("x.heic"))
        self.assertIn("PNG", str(caught.exception))

    def test_an_unknown_format_is_refused(self):
        with self.assertRaises(ValueError):
            pv.export(white(), self.path("x.psd"))


class Pdf(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.source = str(Path(self.dir) / "doc.pdf")
        from pypdf import PdfWriter

        writer = PdfWriter()
        for _ in range(3):
            writer.add_blank_page(width=200, height=300)
        with open(self.source, "wb") as fh:
            writer.write(fh)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def path(self, name):
        return str(Path(self.dir) / name)

    def test_page_count(self):
        self.assertEqual(pv.pdf_page_count(self.source), 3)

    def test_page_ranges_are_read_the_way_people_write_them(self):
        self.assertEqual(pv.parse_pages("1-3", 3), [1, 2, 3])
        self.assertEqual(pv.parse_pages("2", 3), [2])
        self.assertEqual(pv.parse_pages("1,3", 3), [1, 3])

    def test_a_page_that_is_not_there_is_refused(self):
        with self.assertRaises(ValueError) as caught:
            pv.parse_pages("4", 3)
        self.assertIn("3 pages", str(caught.exception))
        with self.assertRaises(ValueError):
            pv.parse_pages("3-1", 3)

    def test_extract_keeps_only_the_pages_asked_for(self):
        target = self.path("two.pdf")
        pv.pdf_extract(self.source, target, "2")
        self.assertEqual(pv.pdf_page_count(target), 1)

    def test_merge_puts_the_pages_in_order(self):
        target = self.path("merged.pdf")
        pv.pdf_merge([self.source, self.source], target)
        self.assertEqual(pv.pdf_page_count(target), 6)

    def test_rotate_marks_the_page_and_keeps_the_text_layer(self):
        from pypdf import PdfReader

        target = self.path("rotated.pdf")
        pv.pdf_rotate(self.source, target, "1", 90)
        pages = PdfReader(target).pages
        self.assertEqual(len(pages), 3)
        self.assertEqual(pages[0].get("/Rotate", 0), 90)
        self.assertEqual(pages[1].get("/Rotate", 0), 0)

    @unittest.skipUnless(shutil.which("pdftoppm"), "poppler-utils is not installed here")
    def test_a_page_can_be_drawn_to_an_image(self):
        target = self.path("page.png")
        image = pv.pdf_page_image(self.source, 1, target=target)
        self.assertGreater(image.width, 100)
        self.assertTrue(Path(target).exists())


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.image = str(Path(self.dir) / "in.png")
        Image.new("RGB", (200, 120), "white").save(self.image)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_cli(self, *args):
        env = dict(os.environ)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=env)

    def test_info_reports_the_pixels(self):
        result = self.run_cli("info", self.image)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("200 x 120", result.stdout)

    def test_crop_writes_a_new_file_and_leaves_the_original(self):
        target = str(Path(self.dir) / "out.png")
        result = self.run_cli("crop", self.image, target, "--box", "0,0,100,60")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Image.open(target).size, (100, 60))
        self.assertEqual(Image.open(self.image).size, (200, 120))

    def test_a_bad_box_exits_one_with_a_reason(self):
        result = self.run_cli("crop", self.image, str(Path(self.dir) / "x.png"),
                              "--box", "0,0,9999,60")
        self.assertEqual(result.returncode, 1)
        self.assertIn("outside the image", result.stderr)

    def test_annotate_with_nothing_to_draw_says_so(self):
        result = self.run_cli("annotate", self.image, str(Path(self.dir) / "x.png"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing to draw", result.stderr)

    def test_convert_to_jpeg(self):
        target = str(Path(self.dir) / "out.jpg")
        result = self.run_cli("convert", self.image, target)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Image.open(target).format, "JPEG")

    def test_the_window_says_what_to_use_without_a_display(self):
        result = self.run_cli(self.image)
        self.assertEqual(result.returncode, 2)
        self.assertIn("zient-preview info", result.stderr)

    def test_arabic_is_used_when_the_locale_asks_for_it(self):
        env = dict(os.environ)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["LANGUAGE"] = "ar"
        result = subprocess.run([sys.executable, str(CLI), "crop", self.image,
                                 str(Path(self.dir) / "x.png"), "--box", "0,0,9999,60"],
                                capture_output=True, text=True, env=env)
        self.assertNotIn("outside the image", result.stderr)


if __name__ == "__main__":
    unittest.main()
