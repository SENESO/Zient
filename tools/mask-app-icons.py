#!/usr/bin/env python3
"""Mask a real program's own icon to our squircle, keeping its artwork.

macOS masks every icon it is given: the artwork is untouched, the shape is the
system's. A store of mixed real and our own icons only looks like one system if
they share that shape, so this takes the largest icon a package ships, centres
it on a background when it is not square, and clips it to the same plate
geometry as our own icons (tools/iconplate.py: 1024 canvas, 26% corner).

What it does not do: recolour, redraw, add a gradient, or upscale from a small
source. A 48 px icon stays a 48 px icon; it is masked, not enlarged.

Runs where the packages are installed, at build time, into the Zient theme's
apps directories, so every surface - the store, the dock, the shell - sees the
masked file.

Usage:
    tools/mask-app-icons.py --icons /usr/share/icons --pixmaps /usr/share/pixmaps \\
        --out <root>/usr/share/icons/Zient/apps [--size 512] [--dry-run]
"""

import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import iconplate  # noqa: E402

SIZES = (512, 256, 128, 64, 48, 32)


def mask(size, samples=720):
    """The plate's alpha, as an L image: white inside the shape, black outside."""
    from PIL import Image, ImageDraw

    image = Image.new("L", (size, size), 0)
    points = iconplate._samples(size, iconplate.EXPONENT, samples // 4)
    ImageDraw.Draw(image).polygon([(round(x, 2), round(y, 2)) for x, y in points], fill=255)
    return image


def background(artwork):
    """The colour a non-square icon is centred on.

    The artwork's own dominant colour, so the band around it belongs to the icon
    rather than to our palette. Our choice: Apple derives one the same way, and
    a fixed grey behind a green logo looks like a mistake.
    """
    small = artwork.convert("RGBA").resize((16, 16))
    counts = {}
    for pixel in small.getdata():
        if pixel[3] < 200:
            continue
        key = (pixel[0] // 16, pixel[1] // 16, pixel[2] // 16)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return (0x1E, 0x1E, 0x1E, 255)
    key = max(counts, key=counts.get)
    return darkened((key[0] * 16 + 8, key[1] * 16 + 8, key[2] * 16 + 8))


# The guard. A logo whose dominant colour is near-white - a white envelope, a
# white page - would otherwise become a white plate on a dark desktop, with a
# white glyph lost inside it. A colour that cannot hold a white mark is scaled
# towards black until it can: 3:1 against white, the same rule our own plates
# are tested against.
CONTRAST_FLOOR = 0.30


def _luminance(colour):
    def channel(value):
        value = value / 255.0
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(colour[0]) + 0.7152 * channel(colour[1]) + 0.0722 * channel(colour[2])


def darkened(colour, floor=CONTRAST_FLOOR):
    """Scale a colour towards black until white stays readable on it."""
    red, green, blue = colour
    while _luminance((red, green, blue)) > floor and max(red, green, blue) > 0:
        red, green, blue = int(red * 0.85), int(green * 0.85), int(blue * 0.85)
    return (red, green, blue, 255)


def plate(artwork, size=iconplate.CANVAS):
    """The artwork centred on its own colour, squared, at `size`."""
    from PIL import Image

    artwork = artwork.convert("RGBA")
    square = Image.new("RGBA", (size, size), background(artwork))
    ratio = min(size / artwork.width, size / artwork.height)
    scaled = artwork.resize((max(1, round(artwork.width * ratio)),
                             max(1, round(artwork.height * ratio))), Image.LANCZOS)
    square.alpha_composite(scaled, ((size - scaled.width) // 2, (size - scaled.height) // 2))
    return square


def masked(artwork, size=iconplate.CANVAS):
    """The squared artwork with the plate's shape applied to its alpha."""
    from PIL import Image

    square = plate(artwork, size)
    alpha = square.split()[3]
    alpha = Image.composite(alpha, Image.new("L", square.size, 0), mask(size))
    square.putalpha(alpha)
    return square


def render(source):
    """One icon file as an RGBA image: SVG through cairosvg, anything else as is."""
    from PIL import Image

    if source.suffix.lower() == ".svg":
        import cairosvg
        import io

        png = cairosvg.svg2png(bytestring=source.read_bytes(),
                               output_width=iconplate.CANVAS,
                               output_height=iconplate.CANVAS)
        return Image.open(io.BytesIO(png)).convert("RGBA")
    return Image.open(source).convert("RGBA")


def largest(name, directories):
    """The largest file the theme ships for an icon name, or None."""
    best, best_area = None, 0
    for directory in directories:
        for path in pathlib.Path(directory).rglob("%s.*" % name):
            if path.suffix.lower() not in (".png", ".svg", ".xpm"):
                continue
            if path.suffix.lower() == ".svg":
                area = 10 ** 9          # a vector is the largest there is
            else:
                try:
                    from PIL import Image
                    with Image.open(path) as probe:
                        area = probe.width * probe.height
                except Exception:
                    continue
            if area > best_area:
                best, best_area = path, area
    return best


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--icons", default="/usr/share/icons")
    parser.add_argument("--pixmaps", default="/usr/share/pixmaps")
    parser.add_argument("--out", required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("names", nargs="*", help="icon names to mask; default is every app icon")
    options = parser.parse_args(argv)

    directories = [options.icons, options.pixmaps]
    names = options.names or sorted({
        path.stem for directory in directories
        for path in pathlib.Path(directory).rglob("*")
        if path.is_file() and path.parent.name.startswith("apps")
        and path.suffix.lower() in (".svg", ".png")
    })

    out = pathlib.Path(options.out)
    written, skipped = 0, []
    for name in names:
        source = largest(name, directories)
        if source is None:
            skipped.append(name)
            continue
        if options.dry_run:
            print("%s <- %s" % (name, source))
            continue
        image = masked(render(source))
        for size in SIZES:
            directory = out / str(size) / "apps"
            directory.mkdir(parents=True, exist_ok=True)
            image.resize((size, size), 1).save(directory / ("%s.png" % name), optimize=True)
        written += 1
    print("masked %d icons, %d names with no file" % (written, len(skipped)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
