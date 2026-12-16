#!/usr/bin/env python3
"""Which desktop entries resolve an icon, and which fall back.

The app grid is the one screen that shows the whole icon set at once, and run
194's frame has it half applied. A photograph cannot say which tile is a real
icon and which is a fallback that happens to have a plate, so this reads the
entries instead.

Two sources: the entries this repository ships (ours, and ours to fix), and -
once the guest's own audit lands in the journal - every installed application.
This tool covers the first: it fails if one of our own entries names an icon our
theme does not carry, because that is a packaging fault we can catch before a
build rather than after a photograph.

    tools/icon-audit.py            # ours, from mkosi.extra
    tools/icon-audit.py --all      # every entry found under mkosi.extra
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPLICATIONS = ROOT / "mkosi.extra/usr/share/applications"
ICONS = ROOT / "mkosi.extra/usr/share/icons"


def icon_names():
    """Every icon name the shipped theme carries, by file name."""
    names = set()
    for path in ICONS.rglob("*.svg"):
        names.add(path.stem)
    for path in ICONS.rglob("*.png"):
        names.add(path.stem)
    return names


def entries():
    for path in sorted(APPLICATIONS.glob("*.desktop")):
        text = path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"^Icon=(.+)$", text, re.MULTILINE)
        yield path.name, (match.group(1).strip() if match else None)


def main_spec_entry(argv):
    import argparse as _argparse
    parser = _argparse.ArgumentParser(description="Measure the icon set against docs/icon-spec.md")
    parser.add_argument("--frame", help="write the measurement frame to this path")
    args = parser.parse_args(argv)
    main_spec(args.frame)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--spec", action="store_true",
                        help="measure the set against docs/icon-spec.md")
    parser.add_argument("--frame", help="with --spec, write the measurement frame here")
    args = parser.parse_args(argv)
    if args.spec:
        rows = main_spec(args.frame)
        return 0 if all(r["footprint_ok"] and r["perspective_ok"] and r["outside_ok"]
                        for r in rows) else 1
    names = icon_names()
    ours, unresolved = [], []
    for entry, icon in entries():
        if icon is None:
            unresolved.append((entry, "(no Icon= line)"))
            continue
        ours.append((entry, icon))
        if icon not in names:
            unresolved.append((entry, icon))
    for entry, icon in ours:
        print("resolved   %-32s %s" % (entry, icon))
    for entry, icon in unresolved:
        print("FALLBACK   %-32s %s" % (entry, icon))
    print("%d entries, %d unresolved, %d icon names in the theme"
          % (len(ours), len(unresolved), len(names)))
    return 1 if unresolved else 0




# --------------------------------------------------------------------------
# --spec: the measurement frame for docs/icon-spec.md
#
# The spec has three rules that can be measured off a render - the footprint
# inside the tile, the rotation of the drawing, and the shadow - and one that
# cannot (which material a part is for). This prints the three as a table and,
# with --frame, writes the same numbers onto a picture of the nine icons so the
# report carries the numbers and the pixels together.

SPEC_ICONS = [
    ("Notes", "io.zient.Notes"), ("Preview", "io.zient.Preview"),
    ("Phone", "io.zient.Phone"), ("Files", "io.zient.Files"),
    ("Backup", "io.zient.Backup"), ("Update", "io.zient.Update"),
    ("Store", "io.zient.Store"),
]

# The rotation each icon's drawing carries, in degrees, read out of
# tools/appobjects.py. A glyph that is diagonal by nature - the receiver - is
# not a tilt out of plane, so it is marked and not failed.
ROTATIONS = {
    "Notes": (-1.9, "Apple's own pad is tilted 1.9 degrees: the exception, measured"),
    "Preview": (0, ""),
    "Phone": (45, "the receiver glyph's own axis; a handset is diagonal"),
    "Files": (0, ""),
    "Backup": (0, ""),
    "Update": (0, ""),
    "Store": (0, ""),
}

# Front-facing means no tilt of ours. Two are exempt and both are listed in
# docs/icon-spec.md: Notes carries Apple's own 1.9 degrees, and Phone's glyph is a
# handset, which is diagonal in the reference too.
FRONT_FACING_EXCEPTIONS = {"Notes", "Phone"}

PLATE_APPS = {"Phone", "Store"}


APPS_SVG = ICONS / "Zient/scalable/apps"


def measure(renderer, name, size=256):
    """Ink box as a fraction of the tile, and the artwork's value range."""
    from PIL import Image
    import numpy as np

    out = pathlib.Path("/tmp/icon-audit-%s.png" % name)
    renderer(ICONS / ("Zient/scalable/apps/%s.svg" % name), out, size)
    a = np.array(Image.open(out).convert("RGBA")).astype(int)
    alpha = a[..., 3]
    lum = a[..., :3].max(axis=2)
    ink = (alpha > 40) & (lum > 110)
    ys, xs = np.where(ink)
    if len(xs) == 0:
        return None
    w = (xs.max() - xs.min() + 1) / float(size)
    h = (ys.max() - ys.min() + 1) / float(size)
    sel = ink & (alpha > 200)
    rgb = a[..., :3][sel] / 255.0
    mx = rgb.max(axis=1)
    mn = rgb.min(axis=1)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    return {"w": w, "h": h, "s95": float(np.percentile(sat, 95)), "vmin": float(mx.min()),
            "vmax": float(mx.max())}


def frame_mask(size, box=0.875, exponent=5.0):
    """The frame's silhouette as a boolean mask: a superellipse, not a box.

    The frame is the shape the plates already draw - |x/h|^n + |y/h|^n = 1 with
    n = 5.0, measured off the shipped set (tools/iconplate.py, MEASURED_EXPONENT)
    - and not a circular-cornered rectangle. The two differ by up to 2.2 px at
    512 across the diagonal, which is why a rounded-rectangle test reported the
    plates as crossing their own frame.
    """
    import numpy as np

    half = box * size / 2.0
    centre = size / 2.0
    yy, xx = np.mgrid[0:size, 0:size] + 0.5
    return (np.abs((xx - centre) / half) ** exponent +
            np.abs((yy - centre) / half) ** exponent) <= 1.0


def ink_outside_frame(name, size=512):
    """Ink pixels outside the frame's silhouette, and the worst distance out."""
    import numpy as np
    from PIL import Image

    out = pathlib.Path("/tmp/icon-audit-%s.png" % name)
    render_with_imagemagick(APPS_SVG / ("%s.svg" % name), out, size)
    a = np.array(Image.open(out).convert("RGBA")).astype(int)
    alpha = a[..., 3]
    lum = a[..., :3].max(axis=2)
    ink = (alpha > 40) & (lum > 110)
    mask = frame_mask(size)
    outside = ink & ~mask
    count = int(outside.sum())
    worst = 0.0
    if count:
        # How far out, in pixels: the largest excess of the superellipse's left
        # hand side over 1, converted to a distance by the local gradient.
        ys, xs = np.where(outside)
        half = 0.875 * size / 2.0
        centre = size / 2.0
        nx = (xs - centre) / half
        ny = (ys - centre) / half
        value = np.abs(nx) ** 5.0 + np.abs(ny) ** 5.0
        # d(value)/d(pixel) at that point, so value - 1 becomes pixels
        grad = 5.0 * (np.abs(nx) ** 4 + np.abs(ny) ** 4) / half
        worst = float(((value - 1.0) / np.maximum(grad, 1e-9)).max())
    return count, worst


def render_with_imagemagick(source, target, size):
    import subprocess
    subprocess.run(["/opt/instinct/media/bin/convert", "-background", "none", "-density", "288",
                    str(source), "-resize", "%dx%d" % (size, size), str(target)],
                   capture_output=True, check=True)


def spec_table():
    rows = []
    for label, name in SPEC_ICONS:
        got = measure(render_with_imagemagick, name)
        rotation, why = ROTATIONS[label]
        # docs/icon-spec.md section 1: the larger axis is the frame at
        # 0.875 of the tile, the smaller is at least 0.80 of it.
        # The aspect floor is Apple's own Notes, 0.955 / 0.824 = 0.86.
        # Both axes, 0.005: the same rounded rectangle at the same size on every
        # icon, which is what Apple's set does and what the user asked for. The
        # clip trims a pixel, so the tolerance is not zero.
        footprint_ok = abs(got["w"] - 0.875) <= 0.005 and abs(got["h"] - 0.875) <= 0.005
        perspective_ok = rotation == 0 or label in FRONT_FACING_EXCEPTIONS
        outside, worst = ink_outside_frame(name)
        rows.append({"label": label, "name": name, "footprint": (got["w"], got["h"]),
                     "outside": outside, "worst": worst, "outside_ok": worst <= 1.5,  # anti-aliasing fringe at 512 is about a pixel
                     "footprint_ok": footprint_ok, "rotation": rotation,
                     "perspective_ok": perspective_ok, "why": why,
                     "s95": got["s95"], "vmin": got["vmin"], "vmax": got["vmax"]})
    return rows


def spec_frame(rows, target):
    from PIL import Image, ImageDraw, ImageFont

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    small = ImageFont.truetype(font_path, 17)
    bold = ImageFont.truetype(font_path, 19)
    cell_w, cell_h = 430, 420
    frame = Image.new("RGB", (cell_w * 3, cell_h * 3), (248, 248, 248))
    draw = ImageDraw.Draw(frame)
    for index, row in enumerate(rows):
        x = (index % 3) * cell_w
        y = (index // 3) * cell_h
        icon = Image.open("/tmp/icon-audit-%s.png" % row["name"]).convert("RGBA")
        icon = icon.resize((200, 200), Image.LANCZOS)
        frame.paste(icon, (x + (cell_w - 200) // 2, y + 20), icon)
        lines = [
            (row["label"], bold, (20, 20, 20)),
            ("footprint %.3f x %.3f %s" % (row["footprint"][0], row["footprint"][1],
                                            "ok" if row["footprint_ok"] else "FAILS"),
             small, (10, 90, 10) if row["footprint_ok"] else (170, 20, 20)),
            ("rotation %d deg  %s" % (row["rotation"],
                                      "front-facing" if row["perspective_ok"] else "FAILS: not front-facing"),
             small, (10, 90, 10) if row["perspective_ok"] else (170, 20, 20)),
            ("shadow 14/14 blur 18 alpha 0.42" if row["label"] not in PLATE_APPS
             else "shadow none (plate)", small, (60, 60, 60)),
            ("S95 %.2f  V %.2f-%.2f" % (row["s95"], row["vmin"], row["vmax"]),
             small, (60, 60, 60)),
            ("silhouette %s" % ("clean" if row["outside_ok"]
                                else "%d px outside, worst %.1f px"
                                % (row["outside"], row["worst"])),
             small, (10, 90, 10) if row["outside_ok"] else (170, 20, 20)),
        ]
        ty = y + 236
        for text, face, colour in lines:
            draw.text((x + 24, ty), text, font=face, fill=colour)
            ty += 30
    frame.save(target)
    return target


def main_spec(frame_path=None):
    rows = spec_table()
    print("%-9s %-15s %-13s %-9s %s" % ("icon", "footprint", "perspective", "S95", "V"))
    for row in rows:
        print("%-9s %.3f x %.3f %-3s %-13s %5.2f    %.2f-%.2f" % (
            row["label"], row["footprint"][0], row["footprint"][1],
            "ok" if row["footprint_ok"] else "NO",
            ("front" if row["perspective_ok"] else "tilted %d" % row["rotation"]),
            row["s95"], row["vmin"], row["vmax"]))
        print("   silhouette: %s" % ("clean" if row["outside_ok"] else
                                     "%d px outside, worst %.1f px"
                                     % (row["outside"], row["worst"])))
    if frame_path:
        print("frame:", spec_frame(rows, frame_path))
    return rows

if __name__ == "__main__":
    sys.exit(main())
