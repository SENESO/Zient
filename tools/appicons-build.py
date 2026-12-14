#!/usr/bin/env python3
"""Draw one icon per catalogue application, from one table of shapes.

The design language decides the geometry (docs/design-language.md 10): a
512 canvas, a 432 superellipse of exponent 4 in the middle, a vertical gradient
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
EXPONENT = 4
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
    # media and image
    "picture": [("rect", 18, 26, 64, 48, 6), ("circle", 36, 42, 6),
                ("poly", [(26, 68), (44, 50), (56, 60), (66, 52), (74, 68)])],
    "brush": [("poly", [(30, 74), (34, 56), (60, 26), (74, 40), (44, 66)]),
              ("line", 34, 56, 44, 66)],
    "camera": [("rect", 20, 34, 60, 40, 8), ("circle", 50, 54, 12),
               ("line", 36, 34, 40, 26), ("line", 64, 34, 60, 26)],
    "film": [("rect", 20, 28, 60, 44, 6), ("line", 20, 42, 80, 42),
             ("line", 20, 58, 80, 58), ("line", 36, 28, 36, 72), ("line", 64, 28, 64, 72)],
    "play": [("poly", [(36, 26), (76, 50), (36, 74)])],
    "video": [("rect", 18, 32, 44, 36, 6), ("poly", [(64, 44), (82, 34), (82, 66), (64, 56)])],
    "wave": [("line", 32, 34, 32, 66), ("line", 50, 22, 50, 78), ("line", 68, 38, 68, 62)],
    "music": [("circle", 36, 68, 10), ("circle", 66, 60, 10),
              ("line", 46, 68, 46, 28), ("line", 76, 60, 76, 20),
              ("line", 46, 28, 76, 20)],
    "mic": [("rect", 40, 20, 20, 38, 10), ("line", 50, 58, 50, 76),
            ("poly", [(34, 62), (34, 46)]), ("poly", [(66, 62), (66, 46)])],
    "speaker": [("poly", [(26, 40), (40, 40), (58, 24), (58, 76), (40, 60), (26, 60), (26, 40)])],
    # documents
    "page": [("rect", 30, 14, 40, 72, 6), ("line", 38, 38, 62, 38), ("line", 38, 54, 62, 54)],
    "grid": [("rect", 22, 22, 56, 56, 6), ("line", 50, 22, 50, 78), ("line", 22, 50, 78, 50)],
    "chart": [("line", 22, 78, 78, 78), ("line", 32, 78, 32, 52),
              ("line", 50, 78, 50, 34), ("line", 68, 78, 68, 20)],
    "calendar": [("rect", 20, 30, 60, 50, 6), ("line", 20, 46, 80, 46),
                 ("line", 36, 22, 36, 36), ("line", 64, 22, 64, 36)],
    "clock": [("circle", 50, 50, 28), ("line", 50, 34, 50, 52), ("line", 50, 52, 64, 58)],
    "sigma": [("poly", [(32, 26), (70, 26), (48, 50), (70, 74), (32, 74)])],
    # development
    "code": [("poly", [(40, 30), (22, 50), (40, 70)]), ("poly", [(60, 30), (78, 50), (60, 70)])],
    "terminal": [("rect", 18, 26, 64, 48, 6), ("poly", [(32, 42), (42, 50), (32, 58)]),
                 ("line", 50, 60, 62, 60)],
    "branch": [("circle", 32, 30, 8), ("circle", 32, 70, 8), ("circle", 70, 42, 8),
               ("line", 32, 38, 32, 62), ("poly", [(32, 50), (70, 50), (70, 46)])],
    "brackets": [("poly", [(40, 24), (24, 24), (24, 76), (40, 76)]),
                 ("poly", [(60, 24), (76, 24), (76, 76), (60, 76)])],
    "puzzle": [("rect", 26, 26, 22, 22, 4), ("rect", 54, 26, 22, 22, 4),
               ("rect", 26, 54, 22, 22, 4), ("rect", 54, 54, 22, 22, 4)],
    "database": [("poly", [(28, 30), (50, 22), (72, 30), (50, 38), (28, 30)]),
                 ("line", 28, 30, 28, 66), ("line", 72, 30, 72, 66),
                 ("poly", [(28, 66), (50, 74), (72, 66)])],
    "server": [("rect", 20, 26, 60, 20, 4), ("rect", 20, 54, 60, 20, 4),
               ("line", 30, 36, 36, 36), ("line", 30, 64, 36, 64)],
    "cloud": [("poly", [(30, 66), (26, 52), (36, 40), (52, 38), (64, 46), (74, 58), (68, 66)]),
              ("line", 30, 66, 68, 66)],
    "plug": [("line", 50, 20, 50, 40), ("rect", 32, 40, 36, 26, 6),
             ("line", 42, 66, 42, 78), ("line", 58, 66, 58, 78)],
    "shield": [("poly", [(50, 20), (76, 30), (72, 58), (50, 80), (28, 58), (24, 30)])],
    # tools and systems
    "gear": [("circle", 50, 50, 16), ("line", 50, 20, 50, 30), ("line", 50, 70, 50, 80),
             ("line", 20, 50, 30, 50), ("line", 70, 50, 80, 50), ("line", 29, 29, 36, 36),
             ("line", 64, 64, 71, 71), ("line", 71, 29, 64, 36), ("line", 36, 64, 29, 71)],
    "wrench": [("circle", 34, 34, 14), ("line", 44, 44, 74, 74), ("line", 64, 64, 74, 54)],
    "key": [("circle", 34, 38, 12), ("line", 43, 47, 76, 66), ("line", 62, 57, 68, 49)],
    "lock": [("rect", 28, 46, 44, 32, 6), ("poly", [(38, 46), (38, 34), (50, 26), (62, 34), (62, 46)])],
    "cube": [("poly", [(50, 20), (76, 34), (76, 64), (50, 78), (24, 64), (24, 34), (50, 20)]),
             ("line", 50, 50, 50, 78), ("line", 50, 50, 76, 34), ("line", 50, 50, 24, 34)],
    "layers": [("poly", [(50, 22), (78, 38), (50, 54), (22, 38), (50, 22)]),
               ("poly", [(22, 54), (50, 70), (78, 54)])],
    "gamepad": [("rect", 18, 36, 64, 28, 12), ("circle", 36, 50, 5), ("circle", 64, 50, 5),
                ("line", 30, 50, 42, 50), ("line", 58, 44, 70, 44)],
    "dice": [("rect", 24, 24, 52, 52, 8), ("circle", 38, 38, 4), ("circle", 62, 62, 4),
             ("circle", 50, 50, 4)],
    "map": [("poly", [(22, 30), (40, 24), (60, 32), (78, 26), (78, 70), (60, 76), (40, 68), (22, 74), (22, 30)]),
            ("line", 40, 24, 40, 68), ("line", 60, 32, 60, 76)],
    "globe": [("circle", 50, 50, 26), ("line", 24, 50, 76, 50),
              ("poly", [(50, 24), (38, 50), (50, 76), (62, 50), (50, 24)])],
    "flask": [("poly", [(40, 20), (40, 44), (26, 76), (74, 76), (60, 44), (60, 20)]),
              ("line", 36, 20, 64, 20), ("line", 34, 58, 66, 58)],
    "book": [("poly", [(22, 28), (50, 38), (78, 28), (78, 68), (50, 78), (22, 68), (22, 28)])],
    "envelope": [("rect", 20, 28, 60, 44, 6), ("poly", [(22, 34), (50, 56), (78, 34)])],
    "chat": [("poly", [(22, 28), (78, 28), (78, 62), (44, 62), (30, 76), (30, 62), (22, 62), (22, 28)])],
    "phone": [("rect", 34, 18, 32, 64, 8), ("line", 44, 72, 56, 72)],
    "folder": [("poly", [(20, 32), (44, 32), (50, 40), (80, 40), (80, 72), (20, 72), (20, 32)])],
    "search": [("circle", 44, 44, 20), ("line", 58, 58, 76, 76)],
}

# category -> (glyph, palette name). One table, so two applications in the same
# category are the same shape in the same colour and the grid reads as a set.
# category -> (hue, glyphs in the order they are handed out). A category's
# applications keep the family's hue and take a different glyph each, so two
# cards in the same category are never the same picture twice. Grey is kept for
# the system families only: a grey plate reads as a disabled control.
FAMILIES = {
    "Image editor": ("blue", ["picture", "brush", "camera", "layers"]),
    "Photo library and raw developer": ("blue", ["picture", "camera", "layers"]),
    "Graphics": ("blue", ["picture", "brush", "layers"]),
    "Vector illustration": ("indigo", ["brush", "layers", "puzzle"]),
    "Interface design": ("indigo", ["layers", "grid", "brush"]),
    "Design": ("indigo", ["brush", "layers"]),
    "Page layout and publishing": ("indigo", ["page", "grid", "layers"]),
    "Video editor": ("violet", ["film", "play", "video", "speaker"]),
    "Video": ("violet", ["video", "play", "film"]),
    "Media": ("violet", ["play", "film", "video"]),
    "Motion graphics and VFX": ("violet", ["film", "layers", "play"]),
    "2D vector animation": ("violet", ["play", "brush", "film"]),
    "Digital audio workstation": ("magenta", ["wave", "music", "mic", "speaker"]),
    "Audio": ("magenta", ["music", "wave", "speaker"]),
    "Word processing": ("amber", ["page", "sigma", "book"]),
    "Documents": ("amber", ["page", "book", "layers"]),
    "Office": ("amber", ["page", "grid", "chart"]),
    "PDF workbench": ("amber", ["page", "layers", "sigma"]),
    "Books": ("amber", ["book", "page"]),
    "Presentations": ("orange", ["grid", "chart", "layers"]),
    "Spreadsheets": ("orange", ["grid", "chart", "sigma"]),
    "Code editor": ("indigo", ["code", "terminal", "brackets", "branch"]),
    "Development tools": ("indigo", ["code", "terminal", "branch", "brackets", "puzzle",
                                    "database", "server", "cloud", "plug", "shield",
                                    "layers", "cube", "gear", "wrench", "key", "lock",
                                    "chart", "sigma", "search"]),
    "Android apps": ("green", ["cube", "phone", "puzzle"]),
    "Sandbox": ("green", ["cube", "shield", "layers"]),
    "3D": ("green", ["cube", "layers", "puzzle"]),
    "3D texture painting": ("green", ["cube", "brush", "layers"]),
    "Procedural materials": ("green", ["cube", "layers", "wave"]),
    "CAD and drafting": ("green", ["cube", "ruler" if False else "layers", "sigma"]),
    "Network": ("cyan", ["globe", "cloud", "server"]),
    "File sharing": ("cyan", ["folder", "cloud", "globe"]),
    "Mail": ("cyan", ["envelope", "cloud", "chat"]),
    "Messaging": ("cyan", ["chat", "envelope", "phone"]),
    "Science": ("teal", ["flask", "sigma", "chart"]),
    "Education": ("teal", ["book", "flask", "sigma"]),
    "Languages": ("teal", ["book", "chat", "globe"]),
    "Geography": ("teal", ["globe", "map", "layers"]),
    "Gaming": ("red", ["gamepad", "dice", "play"]),
    "Strategy": ("red", ["dice", "gamepad", "map"]),
    "Software exploration": ("stone", ["search", "grid", "layers"]),
    "System": ("stone", ["gear", "wrench", "shield", "lock"]),
    "Utility": ("stone", ["wrench", "gear", "key", "lock", "plug", "clock", "calendar"]),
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


def svg_for(app, assignment=None):
    if assignment is None:
        _, assignment = assign()
    colour, glyph = assignment[app["id"]]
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


def assign():
    """app id -> (hue, glyph), unique as a pair across the whole catalogue.

    Inside a category the hue is fixed and the glyphs are handed out in order,
    so no two applications of the same kind are the same picture. Across
    categories the pair is checked, and a clash moves the later one along.
    """
    document = json.loads(CATALOG.read_text(encoding="utf-8"))
    taken = set()
    assignment = {}
    for app in document["apps"]:
        family = FAMILIES.get(app.get("category"))
        if family is None:
            continue
        hue, glyphs = family
        # The category's own glyphs first, then the rest of the pool, so a big
        # category never runs out and never repeats a picture.
        candidates = list(glyphs) + [g for g in sorted(GLYPHS) if g not in glyphs]
        start = len([a for a in assignment.values() if a[0] == hue])
        for step in range(len(candidates)):
            glyph = candidates[(start + step) % len(candidates)]
            if (hue, glyph) not in taken:
                break
        else:
            raise SystemExit("%s: no free glyph left in the %s family" % (app["id"], hue))
        taken.add((hue, glyph))
        assignment[app["id"]] = (hue, glyph)
    return document, assignment


def apps():
    document, assignment = assign()
    return [app for app in document["apps"] if app["id"] in assignment]


def main(argv):
    check = "--check" in argv
    preview = argv[argv.index("--preview") + 1] if "--preview" in argv else None
    OUT.mkdir(parents=True, exist_ok=True)
    written, stale = 0, []
    document, assignment = assign()
    for app in apps():
        path = OUT / ("%s.svg" % app["id"])
        body = svg_for(app, assignment)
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
    document, assignment = assign()
    for app in apps()[:24]:
        colour, glyph = assignment[app["id"]]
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
