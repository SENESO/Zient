#!/usr/bin/env python3
"""Is this frame a desktop, or is it still booting?

    zient/ci/frame_is_desktop.py work/frame-std-600s.ppm   -> prints desktop|not-yet

The rule is measured, not guessed. A splash screen and a console log are both
almost entirely one colour - a logo on a ground, or white text on black - and a
desktop is not: it carries a wallpaper, a panel, a dock and their edges. So the
count of distinct colours separates them without knowing what any of them are.
"""
import sys

from PIL import Image

DISTINCT_AT_LEAST = 200


def main():
    if len(sys.argv) != 2:
        print("usage: frame_is_desktop.py FRAME")
        return 2
    with Image.open(sys.argv[1]) as image:
        picture = image.convert("RGB")
        colours = picture.getcolors(maxcolors=1 << 20) or []
        distinct = len(colours)
        top = max(colours)[0] / float(picture.size[0] * picture.size[1]) if colours else 1.0
    verdict = "desktop" if distinct >= DISTINCT_AT_LEAST and top < 0.90 else "not-yet"
    print("%s (distinct colours %d, largest colour %.2f of the frame)" % (verdict, distinct, top))
    return 0


if __name__ == "__main__":
    sys.exit(main())
