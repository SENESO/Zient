#!/usr/bin/env python3
"""Draw Zient's cursor set and pack it as Xcursor files.

Every cursor is drawn on the same 32 grid, in the same ink outline and paper
fill as the symbolic icons, with its hotspot declared in the table. The Xcursor
files are written here rather than by xcursorgen so the build needs no extra
tool, and the format is small enough to state in one function.

Usage: tools/cursors-build.py [--png]   (--png needs cairosvg)
"""
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "mkosi.extra/usr/share/icons/Zient/cursors"

GRID = 32
SIZES = (24, 32, 48, 64)
PAPER = "#FFFFFF"
INK = "#1B1B1B"
STROKE = 1.5          # on the 32 grid
CURSOR_THEME = "Zient"

XCURSOR_MAGIC = 0x72756358      # "Xcur"
XCURSOR_FILE_VERSION = 0x00010000
XCURSOR_IMAGE_TYPE = 0xFFFD0002
XCURSOR_IMAGE_VERSION = 1
FILE_HEADER_LEN = 16
FILE_TOC_LEN = 12
IMAGE_HEADER_LEN = 36


def svg(body, size):
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
        '<g fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round" stroke-linecap="round">%s</g>'
        '</svg>' % (size, size, GRID, GRID, PAPER, INK, STROKE, body)
    )


# The arrow every other cursor in this set is built on. Its tip is the hotspot.
ARROW = '<path d="M4 3 L4 23.5 L9.6 18 L13.2 26 L16.4 24.6 L12.9 16.4 L20 16.4 Z"/>'
# A bare arrow, ink only, for the cursors that sit next to a badge.
THIN = ('<path d="M4 3 L4 23.5 L9.6 18 L13.2 26 L16.4 24.6 L12.9 16.4 L20 16.4 Z" '
        'fill="%s" stroke="%s"/>' % (PAPER, INK))

# name -> (hotspot, body, aliases). The hotspot is on the 32 grid.
CURSORS = {
    "default": ((4, 3), ARROW, ("left_ptr", "top_left_arrow", "arrow")),
    "text": ((16, 16),
             '<path d="M11 5.5 H21 M16 5.5 V26.5 M11 26.5 H21" fill="none"/>'
             '<path d="M11 4 H21 M11 28 H21"/>',
             ("xterm", "ibeam")),
    "vertical-text": ((16, 16),
                      '<path d="M5.5 11 V21 M5.5 16 H26.5 M26.5 11 V21" fill="none"/>'
                      '<path d="M4 11 V21 M28 11 V21"/>',
                      ("vtext",)),
    "pointer": ((11, 4),
                '<path d="M11 4 V15 A2.4 2.4 0 0 0 16 15 V9.5 A2.2 2.2 0 0 1 20.4 9.5 V15.5 '
                'A6 6 0 0 1 26 21.5 V24 A6 6 0 0 1 20 30 H15 A8 8 0 0 1 7 22 V12.5 '
                'A2.2 2.2 0 0 1 11 12.5 Z"/>',
                ("hand2", "hand", "pointing_hand", "9d800788f1b08800ae810202380a0822")),
    "grab": ((16, 15),
             '<rect x="9.5" y="15" width="14" height="11.5" rx="4"/>'
             '<rect x="9.8" y="8" width="3" height="9" rx="1.5"/>'
             '<rect x="13.6" y="6.5" width="3" height="10.5" rx="1.5"/>'
             '<rect x="17.4" y="7.5" width="3" height="9.5" rx="1.5"/>'
             '<rect x="21.2" y="10" width="3" height="7" rx="1.5"/>',
             ("openhand",)),
    "grabbing": ((16, 15),
                 '<rect x="9" y="15" width="14.5" height="11" rx="4.5"/>'
                 '<rect x="9.8" y="11.5" width="3" height="6" rx="1.5"/>'
                 '<rect x="13.6" y="11" width="3" height="6" rx="1.5"/>'
                 '<rect x="17.4" y="11.5" width="3" height="6" rx="1.5"/>'
                 '<rect x="21.2" y="13" width="3" height="5" rx="1.5"/>',
                 ("closedhand", "9d800788f1b08800ae810202380a0822b")),
    "wait": ((16, 16),
             '<path d="M10 4 H22 V7 L17 13 L17 19 L22 25 V28 H10 V25 L15 19 V13 L10 7 Z"/>',
             ("watch",)),
    "progress": ((4, 3), THIN + '<path d="M18.5 20.5 A5 5 0 1 0 23.5 25.5" fill="none" '
             'stroke-width="1.8"/>',
                 ("left_ptr_watch", "half-busy")),
    "crosshair": ((16, 16),
                  '<path d="M16 4 V11 M16 21 V28 M4 16 H11 M21 16 H28" fill="none"/>'
                  '<circle cx="16" cy="16" r="1.6" stroke="none"/>',
                  ("cross", "tcross", "diamond_cross")),
    "move": ((16, 16),
             '<path d="M16 4 L12.4 8.4 M16 4 L19.6 8.4 M16 4 V28 M16 28 L12.4 23.6 '
             'M16 28 L19.6 23.6 M4 16 L8.4 12.4 M4 16 L8.4 19.6 M4 16 H28 M28 16 L23.6 12.4 '
             'M28 16 L23.6 19.6" fill="none"/>',
             ("fleur", "all-scroll", "size_all")),
    "ew-resize": ((16, 16),
                  '<path d="M6 16 H26 M6 16 L11 11 M6 16 L11 21 M26 16 L21 11 M26 16 L21 21" fill="none"/>',
                  ("col-resize", "sb_h_double_arrow", "size_hor", "ew-resize")),
    "ns-resize": ((16, 16),
                  '<path d="M16 6 V26 M16 6 L11 11 M16 6 L21 11 M16 26 L11 21 M16 26 L21 21" fill="none"/>',
                  ("row-resize", "sb_v_double_arrow", "size_ver", "ns-resize")),
    "nwse-resize": ((16, 16),
                    '<path d="M7 7 L25 25 M7 7 V13 M7 7 H13 M25 25 V19 M25 25 H19" fill="none"/>',
                    ("size_fdiag", "bd_double_arrow", "top_left_corner")),
    "nesw-resize": ((16, 16),
                    '<path d="M25 7 L7 25 M25 7 V13 M25 7 H19 M7 25 V19 M7 25 H13" fill="none"/>',
                    ("size_bdiag", "fd_double_arrow", "top_right_corner")),
    "not-allowed": ((16, 16),
                    '<circle cx="16" cy="16" r="10" fill="none"/>'
                    '<path d="M9 9 L23 23" fill="none"/>',
                    ("forbidden", "no-drop", "crossed_circle", "03b6e0fcb3499374a867c041f52298f0")),
    "help": ((4, 3), THIN + '<path d="M19.5 24 A4.2 4.2 0 1 1 24.5 28.4 V29.6" fill="none" '
             'stroke-width="2"/>'
             '<circle cx="24.5" cy="31.4" r="1.5" stroke="none"/>',
             ("question_arrow", "whats_this")),
    "context-menu": ((4, 3), THIN + '<path d="M21 24 H30 M21 27.5 H30 M21 31 H27" fill="none"/>',
                     ("menu",)),
    "up-arrow": ((16, 6), '<path d="M16 5 V27 M16 5 L8 15 M16 5 L24 15" fill="none"/>',
                 ("center_ptr", "up_arrow")),
    "zoom-in": ((13, 13),
                '<circle cx="13" cy="13" r="8" fill="none"/>'
                '<path d="M18.7 18.7 L26 26" fill="none"/>'
                '<path d="M9.5 13 H16.5 M13 9.5 V16.5" fill="none"/>',
                ("zoom_in",)),
    "zoom-out": ((13, 13),
                 '<circle cx="13" cy="13" r="8" fill="none"/>'
                 '<path d="M18.7 18.7 L26 26" fill="none"/>'
                 '<path d="M9.5 13 H16.5" fill="none"/>',
                 ("zoom_out",)),
    "cell": ((16, 16),
             '<path d="M6 6 H26 V26 H6 Z" fill="none"/>'
             '<path d="M16 4 V10 M16 22 V28 M4 16 H10 M22 16 H28" fill="none"/>',
             ("plus", "cell_cursor")),
    "dnd-copy": ((4, 3), THIN + '<path d="M19 23 H26 M22.5 19.5 V26.5" fill="none" stroke-width="1.8"/>',
                 ("copy",)),
}


def render_png(body, size):
    import cairosvg
    return cairosvg.svg2png(bytestring=svg(body, size).encode("utf-8"),
                            output_width=size, output_height=size)


def argb_rows(png_bytes, size):
    """PNG to the cursor's pixel order: one 0xAARRGGBB word per pixel, row first."""
    import io
    from PIL import Image
    image = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    if image.size != (size, size):
        raise SystemExit("render came back %r, wanted %d" % (image.size, size))
    data = image.tobytes()
    words = bytearray()
    for index in range(0, len(data), 4):
        red, green, blue, alpha = data[index:index + 4]
        # XRender reads premultiplied ARGB; straight alpha haloes on the edges.
        red = (red * alpha + 127) // 255
        green = (green * alpha + 127) // 255
        blue = (blue * alpha + 127) // 255
        words += struct.pack("<I", (alpha << 24) | (red << 16) | (green << 8) | blue)
    return bytes(words)


def xcursor(images):
    """Pack (size, hotspot, pixels) into one Xcursor file."""
    count = len(images)
    offset = FILE_HEADER_LEN + FILE_TOC_LEN * count
    toc = b""
    chunks = b""
    for size, (hot_x, hot_y), pixels in images:
        toc += struct.pack("<III", XCURSOR_IMAGE_TYPE, size, offset + len(chunks))
        chunks += struct.pack(
            "<IIIIIIIII",
            IMAGE_HEADER_LEN, XCURSOR_IMAGE_TYPE, size, XCURSOR_IMAGE_VERSION,
            size, size, hot_x, hot_y, 0,
        ) + pixels
    header = struct.pack("<IIII", XCURSOR_MAGIC, FILE_HEADER_LEN, XCURSOR_FILE_VERSION, count)
    return header + toc + chunks


def build(with_png=False):
    written = []
    for name, (hotspot, body, aliases) in sorted(CURSORS.items()):
        images = []
        for size in SIZES:
            if not with_png:
                images = []
                break
            hot_x = max(0, min(size - 1, round(hotspot[0] * size / GRID)))
            hot_y = max(0, min(size - 1, round(hotspot[1] * size / GRID)))
            images.append((size, (hot_x, hot_y), argb_rows(render_png(body, size), size)))
        if not images:
            continue
        data = xcursor(images)
        for target_name in (name,) + aliases:
            target = OUT / target_name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists() or target.read_bytes() != data:
                target.write_bytes(data)
                written.append(str(target.relative_to(ROOT)))
    index = OUT / "index.theme"
    index.parent.mkdir(parents=True, exist_ok=True)
    text = ("[Icon Theme]\nName=%s\nComment=Zient cursors\nInherits=WhiteSur-cursors,Adwaita\n" % CURSOR_THEME)
    if not index.exists() or index.read_text(encoding="utf-8") != text:
        index.write_text(text, encoding="utf-8")
        written.append(str(index.relative_to(ROOT)))
    return written


if __name__ == "__main__":
    changed = build(with_png="--png" in sys.argv[1:])
    for path in changed:
        print("wrote", path)
    if not changed:
        print("already current")
    if "--png" not in sys.argv[1:]:
        print("pass --png to write the cursor files (needs cairosvg and Pillow)")
