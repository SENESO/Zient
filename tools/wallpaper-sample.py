#!/usr/bin/env python3
"""Sample the shipped wallpapers so the contrast test can run without an image library.

The material is translucent: text on a glass surface is text over whatever the
wallpaper puts behind it. That means a contrast number measured against a flat
colour is a guess, and the only honest measurement is against the real
wallpapers. The repository's tests run on the standard library alone, so this
tool does the decoding once with Pillow and commits a small sample with each
wallpaper's hash, which the test verifies before it trusts the numbers.

    tools/wallpaper-sample.py
"""
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
BACKGROUNDS = ROOT / "mkosi.extra/usr/share/backgrounds/zient"
OUT = ROOT / "mkosi.extra/usr/share/zient/theme/wallpaper-samples.json"
GRID = 24


def main():
    from PIL import Image
    samples = []
    for path in sorted(BACKGROUNDS.iterdir()):
        if path.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        image = Image.open(path).convert("RGB")
        width, height = image.size
        colours = []
        for row in range(GRID):
            for column in range(GRID):
                x = min(width - 1, int((column + 0.5) * width / GRID))
                y = min(height - 1, int((row + 0.5) * height / GRID))
                colours.append(list(image.getpixel((x, y))))
        samples.append({
            "file": path.name,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size": [width, height],
            "colours": colours,
        })
    OUT.write_text(json.dumps({"grid": GRID, "wallpapers": samples}, indent=1) + "\n", encoding="utf-8")
    print("sampled %d wallpapers into %s" % (len(samples), OUT.relative_to(ROOT)))


if __name__ == "__main__":
    main()
