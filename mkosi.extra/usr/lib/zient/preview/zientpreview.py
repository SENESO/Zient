"""Open a file, look at it, change it, save it.

The window is a thin skin over this module: every decision about what a file
is, what can be done to it, and what the result will be lives here, so it can
be tested without a display.
"""

import gettext
import os
from pathlib import Path

DOMAIN = "zient-preview"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

# What we can read and write. HEIC and AVIF are read-only here: Pillow needs an
# extra plugin to write them, and a viewer that silently writes a broken file is
# worse than one that offers JPEG instead.
IMAGE_FORMATS = {
    "png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP",
    "tif": "TIFF", "tiff": "TIFF", "bmp": "BMP", "gif": "GIF",
}
READ_ONLY_FORMATS = {"heic": "HEIF", "avif": "AVIF"}
PDF_SUFFIXES = {".pdf"}
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".log", ".json", ".yaml", ".yml", ".ini", ".conf", ".sh", ".py", ".rs"}

ANNOTATION_KINDS = ("highlight", "box", "arrow", "text", "signature")
POSITIONS = ("top-left", "top-right", "bottom-left", "bottom-right", "center")

HIGHLIGHT_ALPHA = 90
DEFAULT_QUALITY = 88


def kind_for(path):
    """What this file is, as far as Preview is concerned."""
    suffix = Path(path).suffix.lower().lstrip(".")
    if suffix == "pdf":
        return "pdf"
    if suffix in IMAGE_FORMATS or suffix in READ_ONLY_FORMATS:
        return "image"
    if Path(path).suffix.lower() in TEXT_SUFFIXES:
        return "text"
    return "unsupported"


def open_image(path):
    from PIL import Image, ImageOps

    image = Image.open(path)
    # A phone photo carries its rotation in EXIF; show it the way the camera
    # meant it, and drop the tag so a later save does not rotate it twice.
    image = ImageOps.exif_transpose(image)
    if image.mode not in ("RGB", "RGBA", "L"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    return image


def rotate(image, degrees):
    """Rotate by any angle. 90/180/270 are exact; the rest expands the canvas."""
    from PIL import Image

    degrees = float(degrees)
    if degrees % 360 == 0:
        return image.copy()
    return image.rotate(degrees, expand=True, resample=Image.Resampling.BICUBIC)


def flip(image, axis):
    if axis not in ("horizontal", "vertical"):
        raise ValueError(_("flip is either horizontal or vertical, not %s") % axis)
    from PIL import Image
    return image.transpose(Image.Transpose.FLIP_LEFT_RIGHT if axis == "horizontal"
                           else Image.Transpose.FLIP_TOP_BOTTOM)


def crop(image, box):
    """Crop to (left, top, right, bottom), refusing a box that is not on the image."""
    left, top, right, bottom = [int(round(value)) for value in box]
    width, height = image.size
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError(_("that crop is outside the image: %dx%d, you asked for %d,%d to %d,%d")
                         % (width, height, left, top, right, bottom))
    return image.crop((left, top, right, bottom))


def resize(image, width=None, height=None):
    """Resize keeping the aspect ratio unless both sides are given."""
    from PIL import Image

    if not width and not height:
        raise ValueError(_("give a width or a height"))
    original_width, original_height = image.size
    if width and not height:
        height = round(original_height * width / original_width)
    elif height and not width:
        width = round(original_width * height / original_height)
    width, height = max(1, int(width)), max(1, int(height))
    return image.resize((width, height), Image.Resampling.LANCZOS)


class Annotation:
    """One mark on the page: a highlight, a box, an arrow, a note or a signature."""

    def __init__(self, kind, box=None, color="#ffd54f", width=4, text=None, signature=None,
                 position="bottom-right", scale=0.2):
        if kind not in ANNOTATION_KINDS:
            raise ValueError(_("unknown annotation: %s") % kind)
        self.kind = kind
        self.box = tuple(box) if box else None
        self.color = color
        self.width = int(width)
        self.text = text
        self.signature = signature
        self.position = position
        self.scale = float(scale)
        if kind in ("highlight", "box") and not self.box:
            raise ValueError(_("a %s needs a box") % kind)
        if kind == "text" and not text:
            raise ValueError(_("a text note needs its text"))
        if kind == "signature" and not signature:
            raise ValueError(_("a signature needs the image to place"))

    def describe(self):
        if self.kind == "text":
            return _("text note: %s") % self.text
        if self.kind == "signature":
            return _("signature at %s") % self.position
        return _("%s at %d,%d") % (self.kind, self.box[0], self.box[1])


def _arrow(draw, box, color, width):
    from PIL import ImageDraw

    left, top, right, bottom = box
    draw.line([(left, top), (right, bottom)], fill=color, width=width)
    head = max(8, width * 3)
    draw.polygon([(right, bottom),
                  (right - head, bottom - head // 3),
                  (right - head // 3, bottom - head)], fill=color)


def draw_annotations(image, annotations):
    """Draw every mark on a copy of the image and return it."""
    from PIL import Image, ImageDraw, ImageFont

    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    for note in annotations:
        if note.kind == "highlight":
            fill = _rgba(note.color, HIGHLIGHT_ALPHA)
            draw.rectangle(note.box, fill=fill)
        elif note.kind == "box":
            draw.rectangle(note.box, outline=note.color, width=note.width)
        elif note.kind == "arrow":
            _arrow(draw, note.box, note.color, note.width)
        elif note.kind == "text":
            font = _font(max(14, note.width * 5))
            x, y = note.box[0], note.box[1]
            draw.rectangle(draw.textbbox((x, y), note.text, font=font), fill=(255, 255, 255, 200))
            draw.text((x, y), note.text, fill=note.color, font=font)
        elif note.kind == "signature":
            base = _paste_signature(base, note.signature, note.position, note.scale)

    return Image.alpha_composite(base, overlay)


def _rgba(color, alpha):
    from PIL import ImageColor

    red, green, blue = ImageColor.getrgb(color)
    return (red, green, blue, alpha)


def _font(size):
    from PIL import ImageFont

    for candidate in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                      "/usr/share/fonts/truetype/inter/Inter-Regular.ttf",
                      "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _paste_signature(base, signature_path, position, scale):
    from PIL import Image

    signature = Image.open(signature_path).convert("RGBA")
    target_width = max(1, int(base.width * scale))
    ratio = target_width / signature.width
    signature = signature.resize((target_width, max(1, int(signature.height * ratio))),
                                 Image.Resampling.LANCZOS)
    margin = max(8, int(base.width * 0.02))
    if position == "top-left":
        x, y = margin, margin
    elif position == "top-right":
        x, y = base.width - signature.width - margin, margin
    elif position == "bottom-left":
        x, y = margin, base.height - signature.height - margin
    elif position == "center":
        x, y = (base.width - signature.width) // 2, (base.height - signature.height) // 2
    elif position == "bottom-right":
        x, y = base.width - signature.width - margin, base.height - signature.height - margin
    else:
        raise ValueError(_("unknown signature position: %s") % position)
    out = base.copy()
    out.alpha_composite(signature, (max(0, x), max(0, y)))
    return out


def can_write(suffix):
    return suffix.lower().lstrip(".") in IMAGE_FORMATS


def target_format(path, requested=None):
    """Which format a save writes, and whether we can write it at all."""
    suffix = (requested or Path(path).suffix).lower().lstrip(".")
    if suffix in IMAGE_FORMATS:
        return IMAGE_FORMATS[suffix]
    if suffix in READ_ONLY_FORMATS:
        raise ValueError(_("this build can read %s but not write it; save as PNG or JPEG instead")
                         % suffix.upper())
    raise ValueError(_("Preview does not write %s files") % suffix)


def export(image, path, requested=None, quality=DEFAULT_QUALITY):
    """Write the image to disk, flattening transparency for formats without it."""
    fmt = target_format(path, requested)
    out = image
    if fmt in ("JPEG", "BMP") and out.mode == "RGBA":
        background = _flatten_background(out)
        out = background
    elif fmt == "GIF":
        out = out.convert("P", palette=1 << 8)
    elif fmt == "JPEG":
        out = out.convert("RGB")

    options = {}
    if fmt in ("JPEG", "WEBP"):
        options["quality"] = int(quality)
    if fmt == "TIFF":
        options["compression"] = "tiff_deflate"
    out.save(path, fmt, **options)
    return path


def _flatten_background(image):
    from PIL import Image

    background = Image.new("RGB", image.size, (255, 255, 255))
    background.paste(image, mask=image.split()[-1])
    return background


# --- PDF -------------------------------------------------------------------

def pdf_page_count(path):
    from pypdf import PdfReader

    return len(PdfReader(str(path)).pages)


def parse_pages(spec, total):
    """Turn '1-3,7' into page numbers, one-based, checked against the document."""
    pages = []
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            first, last = part.split("-", 1)
            start, end = int(first), int(last)
            if start > end:
                raise ValueError(_("the page range %s runs backwards") % part)
            pages.extend(range(start, end + 1))
        else:
            pages.append(int(part))
    if not pages:
        raise ValueError(_("no pages were named"))
    for page in pages:
        if page < 1 or page > total:
            raise ValueError(_("this document has %d pages, and page %d was asked for") % (total, page))
    return pages


def pdf_rotate(source, target, pages, degrees):
    """Rotate pages, keeping the text and the page size."""
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(str(source))
    chosen = parse_pages(pages, len(reader.pages)) if pages else range(1, len(reader.pages) + 1)
    writer = PdfWriter()
    for index, page in enumerate(reader.pages, start=1):
        if index in set(chosen):
            page.rotate(int(degrees) % 360)
        writer.add_page(page)
    with open(target, "wb") as fh:
        writer.write(fh)
    return target


def pdf_extract(source, target, pages):
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(str(source))
    chosen = parse_pages(pages, len(reader.pages))
    writer = PdfWriter()
    for page in chosen:
        writer.add_page(reader.pages[page - 1])
    with open(target, "wb") as fh:
        writer.write(fh)
    return target


def pdf_merge(sources, target):
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for source in sources:
        for page in PdfReader(str(source)).pages:
            writer.add_page(page)
    with open(target, "wb") as fh:
        writer.write(fh)
    return target


def pdf_page_image(source, page, target=None, dpi=150):
    """Render one page to an image with poppler, and optionally save it."""
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as workdir:
        stem = Path(workdir) / "page"
        result = subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-f", str(page), "-l", str(page),
             str(source), str(stem)],
            capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(_("this PDF page could not be drawn: %s") % result.stderr.strip())
        rendered = sorted(Path(workdir).glob("page*.png"))
        if not rendered:
            raise RuntimeError(_("this PDF page could not be drawn"))
        image = open_image(rendered[0])
        if target:
            image.save(target, "PNG")
        return image


# --- menus -----------------------------------------------------------------
# Windows order, on purpose: File, Edit, View, Tools, Help. The shortcuts are
# filled in from the keybinding profile, so the same menu serves both profiles.

MENU_MODEL = [
    {"label": _("File"), "items": [
        {"action": "file.open", "label": _("Open..."), "id": "open"},
        {"action": "file.save-as", "label": _("Save a copy..."), "id": "save-as"},
        {"action": "file.close", "label": _("Close"), "id": "close"},
        {"action": "app.quit", "label": _("Quit"), "id": "quit"},
    ]},
    {"label": _("Edit"), "items": [
        {"action": "edit.undo", "label": _("Undo"), "id": "undo"},
        {"action": "edit.redo", "label": _("Redo"), "id": "redo"},
        {"action": "edit.copy", "label": _("Copy"), "id": "copy"},
        {"action": "edit.paste", "label": _("Paste"), "id": "paste"},
        {"action": "edit.delete", "label": _("Delete the page"), "id": "delete"},
    ]},
    {"label": _("View"), "items": [
        {"action": "view.zoom-in", "label": _("Zoom in"), "id": "zoom-in"},
        {"action": "view.zoom-out", "label": _("Zoom out"), "id": "zoom-out"},
        {"action": "view.zoom-reset", "label": _("Actual size"), "id": "zoom-reset"},
        {"action": "view.fullscreen", "label": _("Full screen"), "id": "fullscreen"},
    ]},
    {"label": _("Tools"), "items": [
        {"action": "tools.rotate-left", "label": _("Rotate left"), "id": "rotate-left"},
        {"action": "tools.rotate-right", "label": _("Rotate right"), "id": "rotate-right"},
        {"action": "tools.crop", "label": _("Crop"), "id": "crop"},
        {"action": "tools.annotate", "label": _("Annotate"), "id": "annotate"},
        {"action": "tools.sign", "label": _("Sign"), "id": "sign"},
        {"action": "tools.convert", "label": _("Convert to..."), "id": "convert"},
    ]},
    {"label": _("Help"), "items": [
        {"action": "help.shortcuts", "label": _("Keyboard shortcuts"), "id": "shortcuts"},
        {"action": "help.about", "label": _("About Preview"), "id": "about"},
    ]},
]


def menus(profile=None):
    """The menu bar with this machine's shortcuts filled in."""
    import sys
    from pathlib import Path as _Path

    keys_dir = _Path(__file__).resolve().parent.parent / "keys"
    if str(keys_dir) not in sys.path:
        sys.path.insert(0, str(keys_dir))
    import zientkeys

    return zientkeys.menu(MENU_MODEL, profile)


def history_line(action, detail=None):
    """One line for the undo list, in the words a person would use."""
    names = {
        "crop": _("Crop"),
        "rotate": _("Rotate"),
        "flip": _("Flip"),
        "resize": _("Resize"),
        "annotate": _("Annotate"),
        "sign": _("Sign"),
        "convert": _("Convert"),
    }
    line = names.get(action, action)
    return "%s: %s" % (line, detail) if detail else line
