#!/usr/bin/env python3
"""Draw Zient's own icon set from one table of paths.

Every icon is on the same 16-unit grid, with the same 1.5-unit stroke, round
caps and round joins, drawn in black so GTK can recolour it as a symbolic
icon. A shape that does not fit those rules is a bug, and tests/test_icons.py
says so.

Usage: tools/icons-build.py [--check]
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "mkosi.extra/usr/share/icons/Zient"
GRID = 16
STROKE = 1.5

# name -> (category, body). Coordinates are on a 16x16 grid with 0.5 offsets so
# a 1.5-wide stroke lands on whole pixels.
ICONS = {
    "edit-find-symbolic": ("actions", '<circle cx="6.8" cy="6.8" r="4.3"/><path d="M10.9 10.9 L14 14"/>'),
    "system-search-symbolic": ("actions", '<circle cx="6.8" cy="6.8" r="4.3"/><path d="M10.9 10.9 L14 14"/>'),
    "list-add-symbolic": ("actions", '<path d="M8 3 V13"/><path d="M3 8 H13"/>'),
    "list-remove-symbolic": ("actions", '<path d="M3 8 H13"/>'),
    "view-refresh-symbolic": ("actions", '<path d="M13 8 A5 5 0 1 1 11 3.6"/><path d="M13 1.5 V4.5 H10"/>'),
    "edit-delete-symbolic": ("actions", '<path d="M3 4.5 H13"/><path d="M6 4.5 V2.5 H10 V4.5"/><path d="M4.5 4.5 L5.2 13.5 H10.8 L11.5 4.5"/>'),
    "user-trash-symbolic": ("actions", '<path d="M3 4.5 H13"/><path d="M6 4.5 V2.5 H10 V4.5"/><path d="M4.5 4.5 L5.2 13.5 H10.8 L11.5 4.5"/>'),
    "edit-copy-symbolic": ("actions", '<rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 5.5 V3.5 A1.5 1.5 0 0 0 9 2 H4 A1.5 1.5 0 0 0 2.5 3.5 V9 A1.5 1.5 0 0 0 4 10.5 H5.5"/>'),
    "document-save-symbolic": ("actions", '<path d="M3 3.5 A1 1 0 0 1 4 2.5 H10.5 L13.5 5.5 V12.5 A1 1 0 0 1 12.5 13.5 H4 A1 1 0 0 1 3 12.5 Z"/><path d="M5.5 2.5 V6 H10 V2.5"/><path d="M5.5 9 H10.5"/>'),
    "go-next-symbolic": ("actions", '<path d="M6 3.5 L10.5 8 L6 12.5"/>'),
    "go-previous-symbolic": ("actions", '<path d="M10 3.5 L5.5 8 L10 12.5"/>'),
    "pan-down-symbolic": ("actions", '<path d="M3.5 6 L8 10.5 L12.5 6"/>'),
    "pan-up-symbolic": ("actions", '<path d="M3.5 10 L8 5.5 L12.5 10"/>'),
    "go-up-symbolic": ("actions", '<path d="M8 13 V3.5"/><path d="M3.5 8 L8 3.5 L12.5 8"/>'),
    "go-down-symbolic": ("actions", '<path d="M8 3 V12.5"/><path d="M3.5 8 L8 12.5 L12.5 8"/>'),
    "emblem-ok-symbolic": ("actions", '<path d="M3 8.5 L6.5 12 L13 4.5"/>'),
    "window-close-symbolic": ("actions", '<path d="M4 4 L12 12"/><path d="M12 4 L4 12"/>'),
    "window-minimize-symbolic": ("actions", '<path d="M4 8 H12"/>'),
    "window-maximize-symbolic": ("actions", '<rect x="3.5" y="3.5" width="9" height="9" rx="1"/>'),
    "preferences-system-symbolic": ("categories", '<path d="M2.5 4.5 H13.5"/><path d="M2.5 8 H13.5"/><path d="M2.5 11.5 H13.5"/><circle cx="5.5" cy="4.5" r="1.15"/><circle cx="10.5" cy="8" r="1.15"/><circle cx="6.5" cy="11.5" r="1.15"/>'),
    "view-grid-symbolic": ("actions", '<rect x="2.5" y="2.5" width="4.5" height="4.5" rx="1"/><rect x="9" y="2.5" width="4.5" height="4.5" rx="1"/><rect x="2.5" y="9" width="4.5" height="4.5" rx="1"/><rect x="9" y="9" width="4.5" height="4.5" rx="1"/>'),
    "view-list-symbolic": ("actions", '<path d="M5.5 4 H13.5"/><path d="M5.5 8 H13.5"/><path d="M5.5 12 H13.5"/><path d="M2.5 4 H3.5"/><path d="M2.5 8 H3.5"/><path d="M2.5 12 H3.5"/>'),
    "folder-symbolic": ("places", '<path d="M2 4.5 A1 1 0 0 1 3 3.5 H6.5 L8 5.5 H13 A1 1 0 0 1 14 6.5 V11.5 A1 1 0 0 1 13 12.5 H3 A1 1 0 0 1 2 11.5 Z"/>'),
    "folder-download-symbolic": ("places", '<path d="M2 4.5 A1 1 0 0 1 3 3.5 H6.5 L8 5.5 H13 A1 1 0 0 1 14 6.5 V11.5 A1 1 0 0 1 13 12.5 H3 A1 1 0 0 1 2 11.5 Z"/><path d="M8 7.5 V11"/><path d="M6.2 9.3 L8 11.1 L9.8 9.3"/>'),
    "user-home-symbolic": ("places", '<path d="M2.5 8 L8 3 L13.5 8"/><path d="M4 7.2 V13 H12 V7.2"/><path d="M6.5 13 V9.5 H9.5 V13"/>'),
    "emblem-system-symbolic": ("categories", '<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/><path d="M5 6.5 H8"/><path d="M5 9.5 H11"/>'),
    "dialog-warning-symbolic": ("status", '<path d="M8 2.5 L14.5 13.5 H1.5 Z"/><path d="M8 6.5 V9.5"/><path d="M8 11.5 H8.01"/>'),
    "dialog-information-symbolic": ("status", '<circle cx="8" cy="8" r="6"/><path d="M8 7 V11.5"/><path d="M8 4.8 H8.01"/>'),
    "network-wireless-symbolic": ("status", '<path d="M2 6 A9 9 0 0 1 14 6"/><path d="M4.5 8.6 A5.5 5.5 0 0 1 11.5 8.6"/><path d="M8 12.5 H8.01"/>'),
    "audio-volume-high-symbolic": ("status", '<path d="M3 6 H5.5 L9 3 V13 L5.5 10 H3 Z"/><path d="M11 6 A3 3 0 0 1 11 10"/>'),
    "battery-symbolic": ("status", '<rect x="1.5" y="5.5" width="11" height="5" rx="1.5"/><path d="M14 7 V9"/><path d="M3.5 7 V9 H8 V7 Z"/>'),
    "application-x-executable-symbolic": ("mimetypes", '<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 6 L8 8 L5.5 10"/><path d="M9 10.5 H11"/>'),
    "media-playback-start-symbolic": ("actions", '<path d="M5 3 L12.5 8 L5 13 Z"/>'),
    "media-playback-pause-symbolic": ("actions", '<path d="M5.5 3.5 V12.5"/><path d="M10.5 3.5 V12.5"/>'),
}

# The app-icon system. One geometry for every icon, so the set reads as one
# family next to the symbolic set. The numbers are the rules; docs/design-language.md
# states them and tests/test_icons.py enforces them.
APP_CANVAS = 512          # the SVG canvas, transparent around the mark
APP_MARK = 432            # the mark itself, centred: room for the dock's shadow
APP_MARGIN = (APP_CANVAS - APP_MARK) / 2
APP_EXPONENT = 5.0        # superellipse; a circular-corner rectangle reads cheaper
APP_GLYPH = 0.60          # glyph box as a fraction of the mark
APP_GLYPH_SCALE = (APP_MARK * APP_GLYPH) / GRID
APP_RIM = 2.0             # inner light rim, in canvas units
APP_LOGO_BACK = 0.50      # the mark's back plane: white at half strength
APP_GLOBAL_LIGHT = "0.10"  # top of the gradient is 10% lighter than the base

# name -> (glyph body on the 16 grid, light hue, dark hue). Every hue is dark
# enough that a white glyph stays above 3:1 contrast at every size; the test
# measures it rather than trusting the choice.
APPS = {
    "io.zient.Notes": ("notes", "#B98230", "#AD681C"),
    "io.zient.Files": ("files", "#4A90D9", "#2F6DB5"),
    "io.zient.Launcher": ("launcher", "#5A6068", "#3C4147"),
    "io.zient.Store": ("store", "#6C63C7", "#4B43A0"),
    "io.zient.Preview": ("preview", "#319C92", "#1D776E"),
    "io.zient.Shot": ("shot", "#E0688A", "#BE4A6C"),
    "io.zient.Phone": ("phone", "#45A168", "#2B7E4D"),
    "io.zient.Backup": ("backup", "#6E7F95", "#4C5B6E"),
    "io.zient.Update": ("update", "#D47346", "#B6542B"),
}

# Glyphs that only the app icons use. Same grid and stroke as the symbolic set.
APP_GLYPHS = {
    "notes": '<path d="M4 2.5 H9.5 L12 5 V13.5 H4 Z"/><path d="M9.5 2.5 V5 H12"/><path d="M6 7 H10"/><path d="M6 9.5 H10"/><path d="M6 12 H8.5"/>',
    "files": ICONS["folder-symbolic"][1],
    "launcher": ICONS["view-grid-symbolic"][1],
    "store": '<path d="M3.5 5.5 H12.5 L13.5 13.5 H2.5 Z"/><path d="M6 5.5 V4 A2 2 0 0 1 10 4 V5.5"/>',
    "preview": '<rect x="2.5" y="3.5" width="11" height="9" rx="1.5"/><circle cx="6.6" cy="6.4" r="1.0"/><path d="M5.5 9.4 L8 6.9 L10.5 9.4"/>',
    "shot": '<rect x="2" y="5" width="12" height="8" rx="2"/><circle cx="8" cy="9" r="2.4"/><path d="M6 5 L6.8 3 H9.2 L10 5"/>',
    "phone": '<path d="M4 3.5 H6 L7 6 L5.6 7 A6 6 0 0 0 9 10.4 L10 9 L12.5 10 V12 A1 1 0 0 1 11.5 13 A9.5 9.5 0 0 1 3 4.5 A1 1 0 0 1 4 3.5 Z"/>',
    "backup": '<path d="M8 12.5 V4"/><path d="M5 7 L8 4 L11 7"/><path d="M2.5 13.5 H13.5"/>',
    "update": '<path d="M8 3 V11.5"/><path d="M5 8.5 L8 11.5 L11 8.5"/><path d="M2.5 13.5 H13.5"/>',
}


def squircle(size, exponent=APP_EXPONENT, steps=128):
    """A superellipse path. Continuous corners, no straight run into the curve."""
    import math
    half = size / 2
    points = []
    for step in range(steps):
        angle = 2 * math.pi * step / steps
        cos, sin = math.cos(angle), math.sin(angle)
        x = half + half * (abs(cos) ** (2.0 / exponent)) * (1 if cos >= 0 else -1)
        y = half + half * (abs(sin) ** (2.0 / exponent)) * (1 if sin >= 0 else -1)
        points.append("%.2f,%.2f" % (x, y))
    return "M" + " L".join(points) + " Z"


def render_app(name, glyph, light, dark):
    import hashlib
    gradient = "g" + hashlib.sha1(name.encode()).hexdigest()[:8]
    offset = APP_MARGIN
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">'
        '<defs><linearGradient id="%s" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>'
        '</linearGradient></defs>'
        '<g transform="translate(%s,%s)">'
        '<path d="%s" fill="url(#%s)"/>'
        '<path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="0.18" stroke-width="%s"/>'
        '<g transform="translate(%s,%s) scale(%s)" fill="none" stroke="#FFFFFF" '
        'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">%s</g>'
        '</g></svg>\n'
    ) % (gradient, light, dark,
         offset, offset,
         squircle(APP_MARK), gradient,
         squircle(APP_MARK), APP_RIM,
         (APP_MARK - APP_MARK * APP_GLYPH) / 2, (APP_MARK - APP_MARK * APP_GLYPH) / 2,
         APP_GLYPH_SCALE, APP_GLYPHS[glyph])


def build_apps():
    written = []
    for name, (glyph, light, dark) in sorted(APPS.items()):
        target = OUT / "scalable" / "apps" / (name + ".svg")
        target.parent.mkdir(parents=True, exist_ok=True)
        text = render_app(name, glyph, light, dark)
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(str(target.relative_to(ROOT)))
    return written


# The distro mark. A filled letter Z on the same tile as the app icons: the top
# and bottom bars are the front plane, the letter's own diagonal is the back
# plane at half strength. Two values, one silhouette, so the fold survives at
# 32 pixels where a stroke drawing turns to mush.
#   M3 3 H13 V6 H3 Z            top bar, front plane
#   M13 6 L9.5 6 L3 10 L6.5 10  the diagonal, back plane
#   M3 10 H13 V13 H3 Z          bottom bar, front plane
LOGO = ('<path d="M3 3 H13 V6 H3 Z" fill="#FFFFFF" stroke="none"/>'
        '<path d="M13 6 L9.5 6 L3 10 L6.5 10 Z" fill="#FFFFFF" fill-opacity="%s" stroke="none"/>'
        '<path d="M3 10 H13 V13 H3 Z" fill="#FFFFFF" stroke="none"/>') % APP_LOGO_BACK
APP_GLYPHS["logo"] = LOGO


def build_logo():
    """The distro mark is the letter, filled, on the app icons' own tile."""
    written = []
    text = render_app("zient", "logo", "#2B3A67", "#141C33")
    for name in ("distributor-logo.svg", "distributor-logo-zient.svg", "zient-logo.svg"):
        target = ROOT / "mkosi.extra/usr/share/icons/hicolor/scalable/apps" / name
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(str(target.relative_to(ROOT)))
    return written


# The bare mark: the same letter with no tile, for surfaces that are already
# dark (boot splash, installer header, login screen). One letter, one source.
MARK = ('<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 16 16">'
        + LOGO + "</svg>\n")

# Where the mark appears at small size, and which form that surface needs: a
# light surface gets the tile, a dark one gets the bare letter. A surface that
# needs a new size is a row here, not a new file drawn by hand.
SURFACES = {
    "mkosi.extra/usr/share/plymouth/themes/zient/logo.png": ("mark", 256),
    "installer/calamares/usr/share/calamares/branding/zient/productLogo.png": ("mark", 256),
    "installer/calamares/usr/share/calamares/branding/zient/productIcon.png": ("tile", 128),
    "mkosi.extra/usr/share/pixmaps/distributor-logo.png": ("tile", 128),
    "mkosi.extra/usr/share/pixmaps/zient-logo.png": ("mark", 128),
}


def tiled_mark():
    return render_app("zient", "logo", "#2B3A67", "#141C33")


def build_branding():
    """The mark's masters. Both are generated; neither is drawn by hand."""
    written = []
    for path, text in (
        ("branding/logo/zient-logo.svg", tiled_mark()),
        ("branding/logo/zient-mark.svg", MARK),
        ("mkosi.extra/usr/share/pixmaps/zient-logo.svg", tiled_mark()),
        ("mkosi.extra/usr/share/pixmaps/zient-mark.svg", MARK),
    ):
        target = ROOT / path
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(path)
    return written


def build_pngs():
    """Render the raster surfaces. Needs cairosvg; the PNGs are committed."""
    import cairosvg
    written = []
    for path, (form, size) in sorted(SURFACES.items()):
        target = ROOT / path
        svg = (tiled_mark() if form == "tile" else MARK).encode("utf-8")
        png = cairosvg.svg2png(bytestring=svg, output_width=size, output_height=size)
        if not target.exists() or target.read_bytes() != png:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(png)
            written.append(path)
    return written


# The dark surfaces that carry the bare mark as a watermark: the GRUB menu, the
# installer's wallpaper and the desktop's. One composite, three files.
BACKGROUNDS = (
    "mkosi.extra/usr/share/grub/themes/zient/background.png",
    "installer/calamares/usr/share/calamares/branding/zient/wallpaper.png",
    "mkosi.extra/usr/share/backgrounds/zient/default.png",
)
BACKGROUND_SIZE = (1920, 1080)
BACKGROUND_INK = ((0x0B, 0x0E, 0x17), (0x16, 0x1C, 0x2B))  # top, bottom
BACKGROUND_MARK = 520
BACKGROUND_ALPHA = 0.10


def build_backgrounds():
    """The watermark background. Needs PIL and cairosvg; the PNGs are committed."""
    import io
    import cairosvg
    from PIL import Image, ImageDraw
    width, height = BACKGROUND_SIZE
    top, bottom = BACKGROUND_INK
    image = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / (height - 1)
        draw.line([(0, y), (width, y)],
                  fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    png = cairosvg.svg2png(bytestring=MARK.encode("utf-8"),
                           output_width=BACKGROUND_MARK, output_height=BACKGROUND_MARK)
    mark = Image.open(io.BytesIO(png)).convert("RGBA")
    mark.putalpha(mark.split()[3].point(lambda value: int(value * BACKGROUND_ALPHA)))
    image.paste(mark, ((width - BACKGROUND_MARK) // 2, (height - BACKGROUND_MARK) // 2), mark)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    data = buffer.getvalue()
    written = []
    for path in BACKGROUNDS:
        target = ROOT / path
        if not target.exists() or target.read_bytes() != data:
            target.write_bytes(data)
            written.append(path)
    return written


HEADER = ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16" '
          'fill="none" stroke="#000000" stroke-width="1.5" stroke-linecap="round" '
          'stroke-linejoin="round">')


def render(body):
    return HEADER + body + "</svg>\n"


def build():
    written = []
    for name, (category, body) in sorted(ICONS.items()):
        target = OUT / "scalable" / category / (name + ".svg")
        target.parent.mkdir(parents=True, exist_ok=True)
        text = render(body)
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(str(target.relative_to(ROOT)))
    index = OUT / "index.theme"
    index.parent.mkdir(parents=True, exist_ok=True)
    categories = sorted({category for category, _ in ICONS.values()})
    index_text = (
        "[Icon Theme]\n"
        "Name=Zient\n"
        "Comment=Zient's own icons\n"
        # Our icons win, WhiteSur fills the gaps: the theme this one inherits
        # carries the application and folder icons we do not draw.
        "Inherits=WhiteSur-dark,Adwaita,hicolor\n"
        "Directories=%s\n\n" % ",".join("scalable/" + c for c in categories)
    ) + "".join(
        "[scalable/%s]\nSize=16\nMinSize=16\nMaxSize=512\nType=Scalable\nContext=%s\n\n"
        % (c, c.capitalize()) for c in categories
    )
    if not index.exists() or index.read_text(encoding="utf-8") != index_text:
        index.write_text(index_text, encoding="utf-8")
        written.append(str(index.relative_to(ROOT)))
    return written


if __name__ == "__main__":
    changed = build() + build_apps() + build_logo() + build_branding()
    if "--png" in sys.argv[1:]:
        changed += build_pngs() + build_backgrounds()
    for path in changed:
        print("wrote", path)
    if not changed:
        print("already current")
    sys.exit(0)
