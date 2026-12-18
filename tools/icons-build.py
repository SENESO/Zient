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

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import iconplate  # noqa: E402
import phosphor_fill  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
INK_TABLE = pathlib.Path(__file__).resolve().parent / "icon-ink.json"


def frame_clip(parts):
    """Clip a bare object to the frame's silhouette, not to its bounding box.

    docs/icon-spec.md section 1: an icon fills the frame, which is the shape the
    plates draw - a superellipse at exponent 5.0 (tools/iconplate.py) - and not a
    circular-cornered rectangle. The two differ by up to 3 px at 512 between the
    corner and the diagonal, so a clip built from a rounded rectangle lets ink
    outside the shape the audit tests against. This uses the plate's own outline.
    """
    side = int(round(0.875 * iconplate.CANVAS))
    x0 = (iconplate.CANVAS - side) // 2
    path = iconplate.squircle(size=side)
    return ('<defs><clipPath id="frame-clip" clipPathUnits="userSpaceOnUse">'
            '<path d="%s" transform="translate(%d,%d)"/></clipPath></defs>'
            '<g clip-path="url(#frame-clip)">%s</g>' % (path, x0, x0, parts))


def ink_fit(name, parts):
    """Place a bare object's drawing so its ink box fills the frame.

    docs/icon-spec.md section 1: the ink bounding box is 0.875 of the tile on its
    larger axis, centred. The boxes come from tools/icon-ink.json, which
    tools/icon-ink.py measures off a render of the *unfitted* drawing - measured,
    not typed, because a hand-typed box is how the Phone glyph ended up 13% too
    big and 7% off centre.
    """
    import json
    import os
    if os.environ.get("ZIENT_ICON_NO_FIT"):
        return parts
    try:
        table = json.loads(INK_TABLE.read_text())
    except FileNotFoundError:
        return parts
    box = table.get(name)
    if not box:
        return parts
    canvas = 1024.0
    # Both axes, not the larger one: docs/icon-spec.md section 1 asks for
    # 0.875 x 0.875 on every icon, plate or object, because in Apple's set every
    # icon occupies the same rounded rectangle at the same size. A drawing whose
    # own proportions are not square is adjusted in its own geometry (Notes' pad
    # was) rather than left short here.
    fix = box.get("fix", {"sx": 1.0, "sy": 1.0})
    sx = 0.875 / box["w"] * fix["sx"]
    sy = 0.875 / box["h"] * fix["sy"]
    cx, cy = box["cx"] * canvas, box["cy"] * canvas
    return ('<g transform="translate(%.2f,%.2f) scale(%.5f,%.5f) translate(%.2f,%.2f)">%s</g>'
            % (canvas / 2.0, canvas / 2.0, sx, sy, -cx, -cy, parts))
OUT = ROOT / "mkosi.extra/usr/share/icons/Zient"
GRID = 16
# The sizes mask-app-icons.py writes the masked third-party icons at.
MASKED_SIZES = (512, 256, 128, 64, 48, 32)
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
    # The status items are drawn to fill the box and at a heavier weight than
    # the in-window icons: run 178's frame has a caret where a Mac has a wifi
    # fan, because the artwork filled 6.5 of 16 units and the bar drew it at 13.
    # Artwork now spans the box and the weight is 2, so at 16 it reads as the
    # reference's 11.5 to 13 points of drawn shape.
    "network-wireless-symbolic": ("status", '<path d="M1.5 6.2 A8 8 0 0 1 14.5 6.2"/><path d="M4.2 9.1 A4.6 4.6 0 0 1 11.8 9.1"/><circle cx="8" cy="13.2" r="1.7" fill="#000000" stroke="none"/>', 2),
    "audio-volume-high-symbolic": ("status", '<path d="M3 6 H5.5 L9 3 V13 L5.5 10 H3 Z"/><path d="M11 6 A3 3 0 0 1 11 10"/>'),
    "battery-symbolic": ("status", '<rect x="1.5" y="5.5" width="11" height="5" rx="1.5"/><path d="M14 7 V9"/><path d="M3.5 7 V9 H8 V7 Z"/>'),
    "application-x-executable-symbolic": ("mimetypes", '<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 6 L8 8 L5.5 10"/><path d="M9 10.5 H11"/>'),
    "media-playback-start-symbolic": ("actions", '<path d="M5 3 L12.5 8 L5 13 Z"/>'),
    "media-playback-pause-symbolic": ("actions", '<path d="M5.5 3.5 V12.5"/><path d="M10.5 3.5 V12.5"/>'),
}

# The app-icon system. One geometry for every icon, so the set reads as one
# family next to the symbolic set. The numbers are the rules; docs/design-language.md
# states them and tests/test_icons.py enforces them.
# The plate is shared with the catalogue's icons (tools/iconplate.py): a 1024
# canvas, a 26% continuous corner, the glyph at 55% of it. These nine are the
# system's own applications, so their glyphs come from the same Phosphor fill
# set as the store's; only the hue is ours.
APP_LOGO_BACK = 0.50                     # the mark's back plane: white at half strength
APP_LOGO_BOX = (3.0, 3.0, 13.0, 13.0)    # the letter's ink on its 16 grid

# name -> (Phosphor fill glyph, light hue, dark hue). Every hue is dark enough
# that a white glyph stays above 3:1 contrast at every size; the test measures
# it rather than trusting the choice.
APPS = {
    "io.zient.Notes": ("notebook", "#B98230", "#AD681C"),
    # A package, not a directory: this application opens a .deb, .exe, .apk,
    # .flatpakref or .appimage and says whether it will run. A folder glyph
    # read as the file manager, which is Nautilus. Cardboard brown, the way
    # macOS draws a .pkg box, and the archive glyph is that box.
    "io.zient.Files": ("archive", "#8A6A4A", "#6B4F35"),
    "io.zient.Store": ("storefront", "#6C63C7", "#4B43A0"),
    "io.zient.Preview": ("file-image", "#319C92", "#1D776E"),
    # io.zient.Shot is not generated: MacTahoe draws Screenshot, and its artwork
    # is shipped unmodified as io.zient.Shot.svg (vendor/mactahoe/README.md).
    "io.zient.Phone": ("phone", "#45A168", "#2B7E4D"),
    "io.zient.Backup": ("cloud-arrow-up", "#6E7F95", "#4C5B6E"),
    "io.zient.Update": ("arrows-clockwise", "#D47346", "#B6542B"),
}

# The pinned Zient session apps get the same squircle and the same optical
# weight at 40px. These names point at original silhouettes drawn below,
# not the older object artwork or any vendor app icon. Files
# is the system file door; its new folder artwork replaces our old theme
# override while leaving Nautilus's desktop identity and actions intact.
SESSION_TILES = {
    "io.zient.Tile.Apps": ("squares-four", "#556178", "#303949"),
    "org.gnome.Nautilus": ("folder", "#246DB1", "#1A4579"),
    "io.zient.Tile.Store": ("storefront", "#6552AC", "#423578"),
    "io.zient.Tile.Notes": ("notebook", "#AC6A13", "#704407"),
    "io.zient.Tile.Preview": ("file-image", "#1C817A", "#16534F"),
    "io.zient.Tile.Phone": ("phone", "#347B4C", "#215333"),
    "io.zient.Tile.Shot": ("camera", "#AA4F6B", "#73374C"),
}
# Incised details are actual cutouts rather than a second ink colour. Keep them
# wide enough to survive a 40px raster, especially the ruled book and lens.
SESSION_INK = {
    "io.zient.Tile.Apps": '<path d="M0 8Q0 0 8 0H32Q40 0 40 8V32Q40 40 32 40H8Q0 40 0 32Z '
                          'M60 8Q60 0 68 0H92Q100 0 100 8V32Q100 40 92 40H68Q60 40 60 32Z '
                          'M0 68Q0 60 8 60H32Q40 60 40 68V92Q40 100 32 100H8Q0 100 0 92Z '
                          'M60 68Q60 60 68 60H92Q100 60 100 68V92Q100 100 92 100H68Q60 100 60 92Z"/>',
    "org.gnome.Nautilus": '<path d="M0 22Q0 14 9 14H34L46 27H91Q100 27 100 36V83Q100 92 91 92H9 '
                             'Q0 92 0 83Z M14 44H85V51H14Z" fill-rule="evenodd"/>',
    "io.zient.Tile.Store": '<path d="M6 44H94L86 89Q85 94 79 94H21Q15 94 14 89Z '
                            'M35 38H26V30Q26 7 50 7T74 30V38H65V30Q65 16 50 16T35 30Z '
                            'M34 62V70H66V62Z" fill-rule="evenodd"/>',
    "io.zient.Tile.Notes": '<path d="M13 0H79Q88 0 88 9V91Q88 100 79 100H13Z '
                            'M22 0H29V100H22Z M41 24H76V31H41Z M41 46H76V53H41Z '
                            'M41 68H66V75H41Z" fill-rule="evenodd"/>',
    "io.zient.Tile.Preview": '<path d="M5 12H95Q100 12 100 18V82Q100 88 95 88H5Q0 88 0 82V18Q0 12 5 12Z '
                              'M8 75L31 48L50 66L68 45L92 75V79H8Z '
                              'M32 24A9 9 0 1 0 32.1 24Z" fill-rule="evenodd"/>',
    "io.zient.Tile.Phone": '<path d="M12 3Q21 0 27 8L39 28Q43 36 35 42L30 45Q36 61 54 70L61 62 '
                             'Q66 57 73 60L93 72Q101 77 98 86Q94 99 81 99 '
                             'C41 97 3 58 2 20Q1 8 12 3Z"/>',
    "io.zient.Tile.Shot": '<path d="M9 23H27L35 13H65L73 23H91Q100 23 100 32V78Q100 87 91 87H9 '
                            'Q0 87 0 78V32Q0 23 9 23Z M50 36A19 19 0 1 0 50.1 36Z" fill-rule="evenodd"/>',
}

APPS.update(SESSION_TILES)
# This is our artwork for the compatibility layer, not a Windows logo or the
# Wine project's own mark. Keep the desktop ID and its existing Icon= binding.
APPS["winetricks"] = ("stack", "#803D79", "#52254F")
ORIGINAL_INK = {
    **SESSION_INK,
    "winetricks": '<path d="M50 6L98 30L50 54L2 30Z '
                  'M13 43L50 62L87 43L98 49L50 73L2 49Z '
                  'M13 63L50 82L87 63L98 69L50 93L2 69Z"/>',
}

# The glyph names, for tools/phosphor-vendor.py, which vendors every name the
# two generators ask for. The mark is not Phosphor: it is our own letter.
APP_PHOSPHOR = {name: glyph for name, (glyph, _, _) in APPS.items()}


def render_app(name, glyph, light, dark):
    # The six that are objects rather than glyphs on a plate: the composition is
    # in tools/appobjects.py, with the macOS parent for each job named there.
    import appobjects
    if name in appobjects.PLATE_OBJECTS:
        # A plate app we draw ourselves: the plate stays, the composition sits
        # inside its safe area.
        appobjects.check_fit(name, plate=True)
        plate_light, plate_dark = appobjects.PLATES[name]
        return iconplate.render_object(plate_light, plate_dark,
                                       appobjects.PLATE_OBJECTS[name](), name,
                                       "plate-%s" % name.replace(".", "-"),
                                       appobjects.DEFS)
    if name in appobjects.OBJECTS:
        # An object is the icon: no plate, drawn on the canvas at its macOS
        # parent's own extent, and check_fit() fails the build if the silhouette
        # reaches the canvas edge and would be clipped.
        appobjects.check_fit(name)
        return iconplate.render_bare(frame_clip(ink_fit(name, appobjects.OBJECTS[name]())),
                                     name, appobjects.DEFS)
    if glyph == "logo":
        return iconplate.render(light, dark, LOGO, APP_LOGO_BOX, name,
                                "plate-%s" % name.replace(".", "-"))
    if name in ORIGINAL_INK:
        bbox, body = (0, 0, 100, 100), ORIGINAL_INK[name]
    else:
        bbox, body = phosphor_fill.GLYPHS[glyph]
    return iconplate.render(light, dark, body, bbox, name,
                            "plate-%s" % name.replace(".", "-"))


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
APP_GLYPHS = {"logo": LOGO}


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


def render(body, stroke=STROKE):
    """One header, with the icon's own stroke weight in it.

    The weight is a property of the icon, not of the file: an icon inside a
    window is drawn at 1.5 on a 16 grid, and a status item on the bar is drawn
    at 2 because the bar is read at a glance and a hairline at that size is a
    hairline nobody sees. Declared here, so the set still has one place where a
    weight is decided and the test can check the file against the table.
    """
    header = HEADER if stroke == STROKE else HEADER.replace(
        'stroke-width="%s"' % STROKE, 'stroke-width="%s"' % stroke)
    return header + body + "</svg>\n"


def build():
    written = []
    for name, entry in sorted(ICONS.items()):
        category, body = entry[0], entry[1]
        stroke = entry[2] if len(entry) > 2 else STROKE
        target = OUT / "scalable" / category / (name + ".svg")
        target.parent.mkdir(parents=True, exist_ok=True)
        text = render(body, stroke)
        if not target.exists() or target.read_text(encoding="utf-8") != text:
            target.write_text(text, encoding="utf-8")
            written.append(str(target.relative_to(ROOT)))
    index = OUT / "index.theme"
    index.parent.mkdir(parents=True, exist_ok=True)
    # scalable/apps holds the plate icons. They are not generated from the table
    # above, but the directory still has to be declared: an undeclared directory
    # is invisible to icon lookup and the fallback is silent, which is why run
    # 101's dock showed Adwaita for every one of our own applications. The size
    # directories are where mask-app-icons.py writes the masked third-party
    # icons, so they are declared for the same reason.
    categories = sorted({entry[0] for entry in ICONS.values()} | {"apps"})
    index_text = (
        "[Icon Theme]\n"
        "Name=Zient\n"
        "Comment=Zient's own icons\n"
        # Our icons win, Colloid fills the gaps: the theme this one inherits
        # carries the folders, mime types and generic symbols we do not draw.
        # Colloid is GPL-3.0 and vendored in tools/colloid; Papirus is GPL-3.0
        # and comes from the archive, so the chain ends in a complete set rather
        # than a blank box. WhiteSur's icon theme is deliberately not used,
        # because it redraws Apple's icons and the GPL covers the author's work,
        # not Apple's trade dress.
        "Inherits=Colloid-Dark,Papirus-Dark,Adwaita,hicolor\n"
        "Directories=%s\n\n" % ",".join(
            ["scalable/" + c for c in categories]
            + ["%d/apps" % size for size in MASKED_SIZES])
    ) + "".join(
        "[scalable/%s]\nSize=16\nMinSize=16\nMaxSize=512\nType=Scalable\nContext=%s\n\n"
        % (c, c.capitalize()) for c in categories
    ) + "".join(
        "[%d/apps]\nSize=%d\nMinSize=%d\nMaxSize=%d\nType=Fixed\nContext=Applications\n\n"
        % (size, size, size, size) for size in MASKED_SIZES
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
