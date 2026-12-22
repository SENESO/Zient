#!/usr/bin/env python3
"""Zient's wallpaper, drawn here.

The design: a deep near-black ground with a slow vertical rhythm of thin gold
lines that fade as they rise, and one soft light falling from the upper left.
The centre stays quiet so a window sits on it, and nothing in it is a picture
of anything else.

    zient/wallpaper.py --out DIR        # writes zient.png and zient-2x.png

Written for this tree. Same numbers in, same pixels out.
"""
import argparse
import math
import pathlib

from PIL import Image, ImageDraw, ImageFilter

GROUND = (11, 12, 16)
GOLD = (216, 166, 87)
LIGHT = (255, 236, 206)


def draw(width, height):
    image = Image.new("RGB", (width, height), GROUND)
    light = Image.new("L", (width, height), 0)
    pen = ImageDraw.Draw(light)
    # The fall of light: an ellipse off the upper-left corner, blurred until it
    # is a gradient rather than a shape.
    pen.ellipse((-width * 0.45, -height * 0.55, width * 0.95, height * 1.05), fill=110)
    light = light.filter(ImageFilter.GaussianBlur(width / 7))
    warm = Image.new("RGB", (width, height), LIGHT)
    image = Image.composite(warm, image, light.point(lambda v: int(v * 0.22)))

    lines = Image.new("RGB", (width, height), GROUND)
    pen = ImageDraw.Draw(lines)
    count = 9
    for index in range(count):
        x = int(width * (0.06 + 0.88 * index / (count - 1)))
        # A hairline, brighter at the bottom and gone by two-thirds height, so
        # the rhythm is felt at the desk edge and never reads behind a window.
        steps = 220
        for step in range(steps):
            t = step / (steps - 1)
            alpha = max(0.0, (1.0 - t) ** 2) * 0.55
            if alpha <= 0.004:
                continue
            y = int(height * (0.18 + 0.82 * t))
            shade = tuple(int(GROUND[c] + (GOLD[c] - GROUND[c]) * alpha) for c in range(3))
            pen.line([(x, y), (x, y + max(1, height // steps) + 1)], fill=shade)
    image = Image.blend(image, lines, 0.85)

    # Grain: a still image on a screen should not look like vector art.
    noise = Image.effect_noise((width, height), 6).convert("L")
    image = Image.composite(image, Image.new("RGB", (width, height), GROUND), noise.point(lambda v: 255))
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="zient/wallpaper-out")
    parser.add_argument("--name", default="zient")
    arguments = parser.parse_args()
    folder = pathlib.Path(arguments.out)
    folder.mkdir(parents=True, exist_ok=True)
    for scale, suffix in ((1, ""), (2, "-2x")):
        path = folder / ("%s%s.png" % (arguments.name, suffix))
        draw(1280 * scale, 800 * scale).save(path, optimize=True)
        print("wrote", path)


if __name__ == "__main__":
    main()
