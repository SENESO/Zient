#!/usr/bin/env python3
"""The image on Zient's boot splash, drawn here.

One mark: the Z that zient/branding/zient-mark.svg defines, as the one picture
plymouth puts on the screen at boot. The ground and the progress bar are set in
zient/splash/zient.plymouth; this draws the mark itself.

    zient/splash.py --out DIR        # writes header-image.png

The geometry is the SVG's, at four times its size and reduced, so the square
caps and the diagonal stay clean at 200x250.
"""
import argparse
import pathlib

from PIL import Image, ImageDraw

GOLD = (216, 166, 87, 255)
WIDTH, HEIGHT = 200, 250
SUPERSAMPLE = 4


def mark(width, height):
    image = Image.new("RGBA", (width * SUPERSAMPLE, height * SUPERSAMPLE), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    # The SVG's own numbers: a 64-unit box, stroke 8, square caps.
    side = min(width, height) * 0.74
    unit = side / 64.0
    stroke = 8 * unit * SUPERSAMPLE
    left = (width * SUPERSAMPLE - side * SUPERSAMPLE) / 2
    top = (height * SUPERSAMPLE - side * SUPERSAMPLE) / 2
    x0 = left + 14 * unit * SUPERSAMPLE
    x1 = left + 50 * unit * SUPERSAMPLE
    y0 = top + 16 * unit * SUPERSAMPLE
    y1 = top + 48 * unit * SUPERSAMPLE
    pen.line([(x0, y0), (x1, y0)], fill=GOLD, width=int(stroke))
    pen.line([(x1, y0), (x0, y1)], fill=GOLD, width=int(stroke))
    pen.line([(x0, y1), (x1, y1)], fill=GOLD, width=int(stroke))
    # Square caps: PIL draws round ends, so the three strokes get their ends
    # squared by hand, at the six points the SVG's paths start and end on.
    half = stroke / 2
    for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
        pen.rectangle([x - half, y - half, x + half, y + half], fill=GOLD)
    return image.resize((width, height), Image.LANCZOS)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="zient/splash-out")
    arguments = parser.parse_args()
    folder = pathlib.Path(arguments.out)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "header-image.png"
    mark(WIDTH, HEIGHT).save(path)
    print("wrote", path)


if __name__ == "__main__":
    main()
