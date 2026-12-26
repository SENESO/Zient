#!/usr/bin/env python3
"""Is this frame a desktop or a login screen, or is it still booting?

    zient/ci/frame_is_desktop.py work/frame-std-600s.ppm   -> prints a verdict

The old rule counted distinct colours and called anything varied a desktop.
Run 99 showed why that is wrong: a detailed wallpaper has 8,393 colours and no
desktop on it, and the frames it reported were the wallpaper alone. Colour
variety measures the picture, not the interface.

What an interface has that a wallpaper does not is structure at the edges:

  panel  a horizontal band near the top or the bottom edge that is one colour
         across almost the whole width - the panel or the dock;
  clock  a compact block of high-contrast ink centred in the top quarter -
         the time and the date, which our login screen puts there.

A wallpaper can have ink anywhere, but it does not have a uniform bar across
an edge, and it does not have one centred block with clean space either side.
Either is enough to say an interface is on the screen; neither means not-yet.
"""
import sys

from PIL import Image

EDGE = 0.10  # how much of the height counts as an edge band


def band_is_panel(picture, y0, y1):
    width, _ = picture.size
    for y in range(y0, y1):
        row = [picture.getpixel((x, y)) for x in range(0, width, 4)]
        counts = {}
        for pixel in row:
            counts[pixel] = counts.get(pixel, 0) + 1
        if not counts:
            continue
        common = max(counts.values()) / float(len(row))
        if common >= 0.80:
            return True
    return False


def has_centred_clock(picture):
    width, height = picture.size
    left, right = int(width * 0.30), int(width * 0.70)
    top, bottom = int(height * 0.02), int(height * 0.22)
    inner = [picture.getpixel((x, y)) for y in range(top, bottom, 3) for x in range(left, right, 3)]
    outer_left = [picture.getpixel((x, y)) for y in range(top, bottom, 3) for x in range(0, int(width * 0.15), 3)]
    outer_right = [picture.getpixel((x, y)) for y in range(top, bottom, 3) for x in range(int(width * 0.85), width, 3)]
    if not inner or not outer_left or not outer_right:
        return False

    def spread(pixels):
        reds = [p[0] for p in pixels]
        greens = [p[1] for p in pixels]
        blues = [p[2] for p in pixels]
        return (max(reds) - min(reds)) + (max(greens) - min(greens)) + (max(blues) - min(blues))

    inner_spread = spread(inner)
    edge_spread = max(spread(outer_left), spread(outer_right))
    # The clock carries bright ink against the wallpaper; the edges beside it
    # carry the wallpaper alone. That difference is the signature.
    return inner_spread > 240 and inner_spread > edge_spread * 1.6


def main():
    if len(sys.argv) != 2:
        print("usage: frame_is_desktop.py FRAME")
        return 2
    with Image.open(sys.argv[1]) as image:
        picture = image.convert("RGB")
        width, height = picture.size
        panel = band_is_panel(picture, 0, max(1, int(height * EDGE))) or band_is_panel(
            picture, int(height * (1 - EDGE)), height
        )
        clock = has_centred_clock(picture)
    if panel and clock:
        verdict = "desktop (panel and clock)"
    elif panel:
        verdict = "desktop (panel)"
    elif clock:
        verdict = "desktop (clock)"
    else:
        verdict = "not-yet (no panel and no clock)"
    print(verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
