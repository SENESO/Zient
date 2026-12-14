#!/usr/bin/env python3
"""Draw one icon per catalogue application, from one table of shapes.

The design language decides the geometry (docs/design-language.md 10): a
512 canvas, a 432 superellipse of exponent 5 in the middle, a vertical gradient
that is 10% lighter at the top, a 2px white rim at 18%, and one white glyph at
60% of the mark. What it also decides is what must not appear: a letter inside
an application icon. The store's cards carried the application's initial in a
rounded square for one run, which is the cheapest thing a card can show and is
not an icon.

The glyphs are drawn from primitives rather than path strings so the same table
can be rendered to a PNG for review (`--preview`), which is how a shape gets
looked at without a browser.

Usage: tools/appicons-build.py [--check] [--preview DIR]
"""
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
OUT = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps"

CANVAS = 512
MARK = 432
MARGIN = (CANVAS - MARK) / 2
EXPONENT = 5
RIM_WIDTH = 2
RIM_ALPHA = 0.18
GLYPH = MARK * 0.60          # the glyph's own box
STROKE = 1.5 / 16 * GLYPH    # the symbolic family's ratio, at this size

# One hue per family. Every pair has to clear 3:1 against white, because the
# glyph is white and a washed-out plate turns it to mud at dock size; the test
# computes that ratio rather than trusting the eye.
PALETTE = {
    "blue": ("#3B82F6", "#1D4ED8"),
    "indigo": ("#6366F1", "#3730A3"),
    "violet": ("#A855F7", "#6B21A8"),
    "magenta": ("#EC4899", "#9D174D"),
    "red": ("#EF4444", "#991B1B"),
    "orange": ("#EA580C", "#9A3412"),
    "amber": ("#D97706", "#78350F"),
    "green": ("#16A34A", "#15803D"),
    "teal": ("#0D9488", "#0F766E"),
    "cyan": ("#0891B2", "#0E7490"),
    "slate": ("#64748B", "#334155"),
    "stone": ("#78716C", "#44403C"),
}

# glyph -> primitives on a 100x100 grid. "line", "circle", "rect", "poly".
GLYPHS = {
    "picture": [
        ("rect", 18, 26, 64, 48, 6),
        ("circle", 36, 42, 6),
        ("poly", [(26, 68), (44, 50), (56, 60), (66, 52), (74, 68)]),
    ],
    "play": [("poly", [(36, 26), (76, 50), (36, 74)])],
    "wave": [
        ("line", 32, 34, 32, 66), ("line", 50, 22, 50, 78), ("line", 68, 38, 68, 62),
    ],
    "page": [
        ("rect", 30, 14, 40, 72, 6),
        ("line", 38, 38, 62, 38), ("line", 38, 54, 62, 54),
    ],
    "grid": [
        ("rect", 22, 22, 56, 56, 6),
        ("line", 50, 22, 50, 78), ("line", 22, 50, 78, 50),
    ],
    "code": [
        ("poly", [(40, 30), (22, 50), (40, 70)]),
        ("poly", [(60, 30), (78, 50), (60, 70)]),
    ],
    "globe": [
        ("circle", 50, 50, 26),
        ("line", 24, 50, 76, 50),
        ("poly", [(50, 24), (38, 50), (50, 76), (62, 50), (50, 24)]),
    ],
    "flask": [
        ("poly", [(40, 20), (40, 44), (26, 76), (74, 76), (60, 44), (60, 20)]),
        ("line", 36, 20, 64, 20), ("line", 34, 58, 66, 58),
    ],
    "gear": [
        ("circle", 50, 50, 16),
        ("line", 50, 20, 50, 30), ("line", 50, 70, 50, 80),
        ("line", 20, 50, 30, 50), ("line", 70, 50, 80, 50),
        ("line", 29, 29, 36, 36), ("line", 64, 64, 71, 71),
        ("line", 71, 29, 64, 36), ("line", 36, 64, 29, 71),
    ],
    "pen": [
        ("poly", [(28, 72), (33, 54), (62, 24), (76, 38), (46, 68)]),
        ("line", 33, 54, 46, 68),
    ],
    "cube": [
        ("poly", [(50, 20), (76, 34), (76, 64), (50, 78), (24, 64), (24, 34), (50, 20)]),
        ("line", 50, 50, 50, 78), ("line", 50, 50, 76, 34), ("line", 50, 50, 24, 34),
    ],
    "gamepad": [
        ("rect", 18, 36, 64, 28, 12),
        ("circle", 36, 50, 5), ("circle", 64, 50, 5),
        ("line", 30, 50, 42, 50), ("line", 58, 44, 70, 44),
    ],
    "book": [
        ("poly", [(22, 28), (50, 38), (78, 28), (78, 68), (50, 78), (22, 68), (22, 28)]),
    ],
    "envelope": [
        ("rect", 20, 28, 60, 44, 6),
        ("poly", [(22, 34), (50, 56), (78, 34)]),
    ],
    "folder": [
        ("poly", [(20, 32), (44, 32), (50, 40), (80, 40), (80, 72), (20, 72), (20, 32)]),
    ],
    "search": [("circle", 44, 44, 20), ("line", 58, 58, 76, 76)],
}

# category -> (glyph, palette name). One table, so two applications in the same
# category are the same shape in the same colour and the grid reads as a set.
FAMILIES = {
    "Image editor": ("picture", "blue"),
    "Photo library and raw developer": ("picture", "blue"),
    "Graphics": ("picture", "blue"),
    "Vector illustration": ("pen", "indigo"),
    "Interface design": ("pen", "indigo"),
    "Design": ("pen", "indigo"),
    "Page layout and publishing": ("page", "indigo"),
    "Video editor": ("play", "violet"),
    "Video": ("play", "violet"),
    "Media": ("play", "violet"),
    "Motion graphics and VFX": ("play", "violet"),
    "2D vector animation": ("play", "violet"),
    "Digital audio workstation": ("wave", "magenta"),
    "Audio": ("wave", "magenta"),
    "Word processing": ("page", "amber"),
    "Documents": ("page", "amber"),
    "Office": ("page", "amber"),
    "PDF workbench": ("page", "amber"),
    "Books": ("book", "amber"),
    "Presentations": ("grid", "orange"),
    "Spreadsheets": ("grid", "orange"),
    "Code editor": ("code", "slate"),
    "Development tools": ("code", "slate"),
    "Android apps": ("cube", "green"),
    "Sandbox": ("cube", "green"),
    "3D": ("cube", "green"),
    "3D texture painting": ("cube", "green"),
    "Procedural materials": ("cube", "green"),
    "CAD and drafting": ("cube", "green"),
    "Network": ("globe", "cyan"),
    "File sharing": ("folder", "cyan"),
    "Mail": ("envelope", "cyan"),
    "Messaging": ("envelope", "cyan"),
    "Science": ("flask", "teal"),
    "Education": ("book", "teal"),
    "Languages": ("book", "teal"),
    "Geography": ("globe", "teal"),
    "Gaming": ("gamepad", "red"),
    "Strategy": ("gamepad", "red"),
    "Software exploration": ("search", "stone"),
    "System": ("gear", "stone"),
    "Utility": ("gear", "stone"),
}


def superellipse(canvas, mark, exponent, steps=96):
    """The mark's outline: |2x/m|^n + |2y/m|^n = 1, sampled into a polygon."""
    a = mark / 2.0
    c = canvas / 2.0
    points = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        ct, st = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(ct) ** (2.0 / exponent), ct)
        y = a * math.copysign(abs(st) ** (2.0 / exponent), st)
        points.append((c + x, c + y))
    return points


def path_of(points):
    return "M%.2f,%.2f " % points[0] + " ".join("L%.2f,%.2f" % p for p in points[1:]) + " Z"


def glyph_paths(primitives):
    """The glyph as SVG elements, scaled from its 100 grid into the mark."""
    scale = GLYPH / 100.0
    offset = (CANVAS - GLYPH) / 2.0
    def p(x, y):
        return offset + x * scale, offset + y * scale
    out = []
    for primitive in primitives:
        kind = primitive[0]
        if kind == "line":
            x1, y1 = p(primitive[1], primitive[2])
            x2, y2 = p(primitive[3], primitive[4])
            out.append('<path d="M%.2f,%.2f L%.2f,%.2f"/>' % (x1, y1, x2, y2))
        elif kind == "circle":
            cx, cy = p(primitive[1], primitive[2])
            out.append('<circle cx="%.2f" cy="%.2f" r="%.2f"/>' % (cx, cy, primitive[3] * scale))
        elif kind == "rect":
            x, y = p(primitive[1], primitive[2])
            out.append('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f"/>' % (
                x, y, primitive[3] * scale, primitive[4] * scale, primitive[5] * scale))
        elif kind == "poly":
            pts = [p(x, y) for x, y in primitive[1]]
            out.append('<path d="%s"/>' % path_of(pts))
    return out


def svg_for(app):
    glyph, colour = FAMILIES[app["category"]]
    light, dark = PALETTE[colour]
    outline = path_of(superellipse(CANVAS, MARK, EXPONENT))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (CANVAS, CANVAS, CANVAS, CANVAS),
        "<title>%s</title>" % app["name"],
        '<defs><linearGradient id="plate" x1="0" y1="0" x2="0" y2="1">',
        '<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>' % (light, dark),
        "</linearGradient></defs>",
        '<path d="%s" fill="url(#plate)"/>' % outline,
        '<path d="%s" fill="none" stroke="#FFFFFF" stroke-opacity="%s" stroke-width="%d"/>'
        % (outline, RIM_ALPHA, RIM_WIDTH),
        '<g fill="none" stroke="#FFFFFF" stroke-width="%.2f" stroke-linecap="round" stroke-linejoin="round">'
        % STROKE,
    ]
    parts += glyph_paths(GLYPHS[glyph])
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


def apps():
    document = json.loads(CATALOG.read_text(encoding="utf-8"))
    return [app for app in document["apps"] if app.get("category") in FAMILIES]


def main(argv):
    check = "--check" in argv
    preview = argv[argv.index("--preview") + 1] if "--preview" in argv else None
    OUT.mkdir(parents=True, exist_ok=True)
    written, stale = 0, []
    for app in apps():
        path = OUT / ("%s.svg" % app["id"])
        body = svg_for(app)
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != body:
                stale.append(path.name)
            continue
        path.write_text(body, encoding="utf-8")
        written += 1
    if check:
        for name in stale:
            print("stale: %s" % name)
        return 1 if stale else 0
    print("wrote %d application icons" % written)
    if preview:
        render_preview(preview)
    return 0


def render_preview(directory):
    """The same geometry drawn with Cairo, so a shape can be looked at."""
    from PIL import Image, ImageDraw

    target = pathlib.Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    outline = superellipse(CANVAS, MARK, EXPONENT)
    for app in apps()[:24]:
        glyph, colour = FAMILIES[app["category"]]
        light, dark = PALETTE[colour]
        image = Image.new("RGB", (CANVAS, CANVAS), (11, 14, 23))
        plate = Image.new("RGB", (CANVAS, CANVAS))
        draw = ImageDraw.Draw(plate)
        top = tuple(int(light[i:i + 2], 16) for i in (1, 3, 5))
        bottom = tuple(int(dark[i:i + 2], 16) for i in (1, 3, 5))
        for y in range(CANVAS):
            f = y / (CANVAS - 1)
            draw.line([(0, y), (CANVAS, y)],
                      fill=tuple(int(top[i] + (bottom[i] - top[i]) * f) for i in range(3)))
        mask = Image.new("L", (CANVAS, CANVAS), 0)
        ImageDraw.Draw(mask).polygon(outline, fill=255)
        image.paste(plate, (0, 0), mask)
        pen = ImageDraw.Draw(image)
        pen.line(outline + [outline[0]], fill=(255, 255, 255), width=RIM_WIDTH)
        scale = GLYPH / 100.0
        offset = (CANVAS - GLYPH) / 2.0
        def p(x, y):
            return offset + x * scale, offset + y * scale
        for primitive in GLYPHS[glyph]:
            kind = primitive[0]
            if kind == "line":
                pen.line([p(primitive[1], primitive[2]), p(primitive[3], primitive[4])],
                         fill="white", width=int(STROKE))
            elif kind == "circle":
                cx, cy = p(primitive[1], primitive[2])
                r = primitive[3] * scale
                pen.ellipse([cx - r, cy - r, cx + r, cy + r], outline="white", width=int(STROKE))
            elif kind == "rect":
                x, y = p(primitive[1], primitive[2])
                pen.rounded_rectangle([x, y, x + primitive[3] * scale, y + primitive[4] * scale],
                                      radius=primitive[5] * scale, outline="white", width=int(STROKE))
            elif kind == "poly":
                pen.line([p(x, y) for x, y in primitive[1]] + [p(*primitive[1][0])],
                         fill="white", width=int(STROKE), joint="curve")
        image.save(target / ("%s.png" % app["id"]))
    print("preview in %s" % target)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
