#!/usr/bin/env python3
"""Our own wallpapers: layered, soft, and quiet under windows.

Apple's artwork is not shippable, so this is drawn rather than copied. What is
matched is the register: a ground, two soft ridges behind it and a light fall
across them, so the desktop has depth without putting anything busy behind a
window's edge (docs/wallpaper-spec.md, rows 2 and 3).

Every number that shapes a wallpaper is in VARIANTS, so re-tuning one is editing
a few values rather than redrawing anything, and the three shipped files come
out of one function.

    tools/wallpaper-build.py            # write all three at both sizes
    tools/wallpaper-build.py dawn       # one variant

The output is deterministic: same seeds, same pixels, so the sample file's
hashes stay meaningful and a diff means somebody changed the design.
"""
import argparse
import math
import pathlib
import random

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "mkosi.extra/usr/share/backgrounds/zient"
# The screen's own size, and 2x for a HiDPI screen. PNG rather than JPEG: a
# JPEG's compression noise sits on a smooth ramp, and a lossless file at the
# size it is drawn at leaves the falloff to the compositor and nothing else.
SIZES = {"": (1280, 800), "-2x": (2560, 1600)}

# Each variant: the ground's stops (top, middle, bottom), the two ridges' tones
# and heights, the light's tone and where it falls, and the grain.
VARIANTS = {
    "dawn": {
        "ground": ["#101A33", "#2C3F63", "#7C8DA8", "#E7CDB4"],
        "bands": [("#FFD9BC", 0.30, 14, 0.55, 0.22),
                  ("#BBD2FF", 0.46, 20, 0.40, 0.16),
                  ("#FFF0DC", 0.22, 26, 0.70, 0.26)],
        "light": ("#FFD3A6", 0.30, (0.74, 0.28), 0.62),
        "grain": 2,
        "seed": 7,
    },
    "dune": {
        "ground": ["#1B1409", "#4E3720", "#A9805A", "#F2DCB8"],
        "bands": [("#FFD9A0", 0.28, 20, 0.52, 0.11),
                  ("#FFEBCB", 0.40, 30, 0.44, 0.08),
                  ("#C98F4E", 0.20, 40, 0.66, 0.09)],
        "light": ("#FFC98A", 0.24, (0.34, 0.30), 0.58),
        "grain": 2,
        "seed": 11,
    },
    "midnight": {
        "ground": ["#05070E", "#0D1526", "#1B2A47", "#33456B"],
        "bands": [("#9FC2FF", 0.24, 22, 0.48, 0.09),
                  ("#6E8CC4", 0.36, 30, 0.56, 0.07),
                  ("#C9DBFF", 0.18, 42, 0.62, 0.10)],
        "light": ("#7FA6E8", 0.14, (0.60, 0.34), 0.66),
        "grain": 1,
        "seed": 3,
    },
}


def gradient(size, stops):
    """A vertical ramp through the stops, in even steps."""
    from PIL import Image
    width, height = size
    column = Image.new("RGB", (1, height))
    pixels = column.load()
    count = len(stops) - 1
    for y in range(height):
        position = y / max(height - 1, 1) * count
        index = min(int(position), count - 1)
        fraction = position - index
        low = stops[index]
        high = stops[index + 1]
        pixels[0, y] = tuple(int(round(low[channel] + (high[channel] - low[channel]) * fraction))
                             for channel in range(3))
    return column.resize(size)


def band(image, tone, angle_degrees, thickness, centre, strength):
    """One soft band of light across the frame, added rather than painted.

    This is the whole vocabulary of the design: a ramp, a few broad bands of
    light at low opacity, and a glow. Bands rather than shapes because a band
    has no edge to notice behind a window, and at these opacities three of them
    read as depth rather than as stripes.
    """
    from PIL import Image, ImageDraw, ImageFilter
    width, height = image.size
    mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(mask)
    angle = math.radians(angle_degrees)
    cx, cy = centre[0] * width, centre[1] * height
    length = math.hypot(width, height) * 1.4
    dx, dy = math.cos(angle) * length, math.sin(angle) * length
    nx, ny = -math.sin(angle) * thickness * height, math.cos(angle) * thickness * height
    draw.polygon([(cx - dx + nx, cy - dy + ny), (cx + dx + nx, cy + dy + ny),
                  (cx + dx - nx, cy + dy - ny), (cx - dx - nx, cy - dy - ny)],
                 fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=max(width, height) * 0.09))
    tint = Image.new("RGB", image.size, tone)
    return Image.blend(image, Image.composite(tint, image, mask), strength)


def light(image, tone, strength, centre, spread):
    """The light fall: a broad radial glow, added rather than painted over."""
    from PIL import Image, ImageFilter
    width, height = image.size
    glow = Image.new("L", image.size, 0)
    pixels = glow.load()
    cx, cy = centre[0] * width, centre[1] * height
    radius = max(width, height) * spread
    step = 4
    for y in range(0, height, step):
        for x in range(0, width, step):
            distance = math.hypot(x - cx, y - cy) / radius
            value = max(0.0, 1.0 - distance) ** 2
            pixels[x, y] = int(255 * value)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=max(width, height) * 0.05))
    glow = glow.resize(image.size)
    tint = Image.new("RGB", image.size, tone)
    return Image.composite(Image.blend(image, tint, strength), image, glow)


# A 4x4 ordered dither, one level either way. Banding is the fault the frames
# show: a ramp that steps visibly at 1280x800. One level on a fixed pattern
# breaks the step and is invisible at any zoom a person uses, where random noise
# strong enough to break it is texture nobody designed.
DITHER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def grain(image, amount, seed):
    """One level of ordered dither, on a fixed pattern, so a ramp has no bands."""
    if amount <= 0:
        return image
    pixels = image.load()
    width, height = image.size
    for y in range(height):
        row = DITHER[y % 4]
        for x in range(width):
            step = 1 if row[x % 4] >= 8 else -1
            r, g, b = pixels[x, y]
            pixels[x, y] = (max(0, min(255, r + step)),
                            max(0, min(255, g + step)),
                            max(0, min(255, b + step)))
    return image


def render(name, size):
    from PIL import Image
    spec = VARIANTS[name]
    ground = [tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) for colour in spec["ground"]]
    image = gradient(size, ground)
    for tone, angle, thickness, centre, strength in spec["bands"]:
        colour = tuple(int(tone[i:i + 2], 16) for i in (1, 3, 5))
        image = band(image, colour, angle, thickness, (centre, 0.5), strength)
    tone, strength, centre, spread = spec["light"]
    image = light(image, tuple(int(tone[i:i + 2], 16) for i in (1, 3, 5)),
                  strength, centre, spread)
    image = grain(image, spec["grain"], spec["seed"])
    return image


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="*", default=None)
    parser.add_argument("--out", default=str(OUT))
    args = parser.parse_args(argv)
    names = args.variants or sorted(VARIANTS)
    target = pathlib.Path(args.out)
    target.mkdir(parents=True, exist_ok=True)
    for name in names:
        for suffix, size in SIZES.items():
            path = target / ("%s%s.png" % (name, suffix))
            render(name, size).save(path, optimize=True)
            print("wrote %s (%dx%d)" % (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path,
                                        size[0], size[1]))


if __name__ == "__main__":
    main()
