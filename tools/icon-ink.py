#!/usr/bin/env python3
"""Measure each icon's ink box, and fit it to the frame.

docs/icon-spec.md section 1 says an icon fills the frame: its ink bounding box is
0.875 of the tile on its larger axis. This measures that box off a render and
writes tools/icon-ink.json, which tools/icons-build.py reads to place the
drawing. Measured, not assumed: the box moves whenever an icon is redrawn, and a
number typed into the generator by hand is how the Phone glyph ended up 13% too
big and 7% off centre.

    tools/icon-ink.py --measure   # render, measure, write tools/icon-ink.json
    tools/icon-ink.py --check     # measure and compare, non-zero if out of range
"""
import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPS = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps"
TABLE = ROOT / "tools/icon-ink.json"
TARGET = 0.875
TOLERANCE = 0.01
RENDER = "/opt/instinct/media/bin/convert"


def measure(name, size=512):
    import numpy as np
    from PIL import Image

    out = pathlib.Path("/tmp/icon-ink-%s.png" % name)
    subprocess.run([RENDER, "-background", "none", "-density", "288",
                    str(APPS / ("%s.svg" % name)), "-resize", "%dx%d" % (size, size), str(out)],
                   capture_output=True, check=True)
    a = np.array(Image.open(out).convert("RGBA")).astype(int)
    alpha = a[..., 3]
    lum = a[..., :3].max(axis=2)
    ink = (alpha > 40) & (lum > 110)          # the artwork, not its shadow
    ys, xs = np.where(ink)
    if len(xs) == 0:
        return None
    return {"w": (xs.max() - xs.min() + 1) / float(size),
            "h": (ys.max() - ys.min() + 1) / float(size),
            "cx": ((xs.min() + xs.max()) / 2.0) / float(size),
            "cy": ((ys.min() + ys.max()) / 2.0) / float(size)}


def names():
    import appobjects
    return sorted(appobjects.OBJECTS)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--measure", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "tools"))
    import os
    import subprocess as sp

    if args.measure:
        # Measure the drawing *before* the fit: the table holds the drawing's own
        # ink box, and the fit is computed from it. Measuring the fitted output
        # would write the target into the table and the fit would then do nothing.
        sp.run([sys.executable, str(ROOT / "tools/icons-build.py")],
               env=dict(os.environ, ZIENT_ICON_NO_FIT="1"), check=True, capture_output=True)
    got = {}
    for name in names():
        box = measure(name)
        if box is None:
            print("%-24s no ink" % name)
            continue
        got[name] = box
        big = max(box["w"], box["h"])
        flag = "ok" if abs(big - TARGET) <= TOLERANCE else "OFF"
        print("%-24s %.3f x %.3f centre %.3f,%.3f  larger axis %s" % (
            name, box["w"], box["h"], box["cx"], box["cy"], flag))
    if args.measure:
        TABLE.write_text(json.dumps(got, indent=2, sort_keys=True) + "\n")
        print("wrote", TABLE)
        # and put the tree back with the fit applied
        sp.run([sys.executable, str(ROOT / "tools/icons-build.py")], check=True, capture_output=True)
        print("rebuilt with the fit")
        return 0
    if args.check:
        bad = [n for n, b in got.items() if abs(max(b["w"], b["h"]) - TARGET) > TOLERANCE]
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
