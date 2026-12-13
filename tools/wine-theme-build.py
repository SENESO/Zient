#!/usr/bin/env python3
"""Turn the design tokens into the colours a Wine prefix is given.

Wine themes what it can by reading HKCU\\Control Panel\\Colors when a program
starts: thirty-odd values, three decimal numbers each, plus one flag for
whether programs should use their light or dark chrome. That is the whole
supported surface; anything an app paints itself stays as the app painted it.

The colours come from tokens.json, like every other colour we ship, so a change
to the palette reaches Windows programs too instead of drifting away from them.

    tools/wine-theme-build.py            write wine/theme.json
    tools/wine-theme-build.py --check    fail if the file on disk is out of date
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
OUTPUT = ROOT / "mkosi.extra/usr/share/zient/wine/theme.json"

HEADER = {
    "schema": 1,
    "about": "Generated from /usr/share/zient/theme/tokens.json by tools/wine-theme-build.py. "
             "Do not edit: change the tokens and run the generator. Values are 'R G B' decimal, "
             "which is what HKCU\\Control Panel\\Colors takes.",
}


def parse_colour(value):
    """'#RRGGBB' or 'rgba(r,g,b,a)' to (r, g, b, a), all floats 0-255 / 0-1."""
    value = value.strip()
    match = re.fullmatch(r"#([0-9a-fA-F]{6})", value)
    if match:
        hexed = match.group(1)
        return (int(hexed[0:2], 16), int(hexed[2:4], 16), int(hexed[4:6], 16), 1.0)
    match = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)", value)
    if match:
        alpha = float(match.group(4)) if match.group(4) is not None else 1.0
        return (float(match.group(1)), float(match.group(2)), float(match.group(3)), alpha)
    raise ValueError("not a colour: %r" % value)


def flatten(value, behind):
    """Composite a translucent colour over the colour behind it.

    Windows has no alpha in these values, so a token like rgba(0,0,0,0.14) has
    to become the solid colour it looks like on our own surface. Otherwise the
    value would be dropped or, worse, written as black.
    """
    red, green, blue, alpha = parse_colour(value)
    if alpha >= 1.0:
        return (int(round(red)), int(round(green)), int(round(blue)))
    base_red, base_green, base_blue, _ = parse_colour(behind)
    mix = lambda top, base: int(round(top * alpha + base * (1 - alpha)))
    return (mix(red, base_red), mix(green, base_green), mix(blue, base_blue))


def build(document):
    wine = document["wine"]
    out = dict(HEADER)
    out["source"] = "/usr/share/zient/theme/tokens.json"
    out["modes"] = {}
    for mode in document["modes"]:
        palette = document["modes"][mode]
        surface = palette["surface"]
        colours = {}
        for windows_name, token in sorted(wine["colors"].items()):
            if token not in palette:
                raise SystemExit("tokens.json: wine.%s points at %s, which %s mode does not define"
                                 % (windows_name, token, mode))
            red, green, blue = flatten(palette[token], surface)
            colours[windows_name] = "%d %d %d" % (red, green, blue)
        out["modes"][mode] = {"colors": colours, "apps_use_light": wine["apps_use_light"][mode]}
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the file on disk is out of date")
    args = parser.parse_args(argv)

    document = json.loads(TOKENS.read_text(encoding="utf-8"))
    text = json.dumps(build(document), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != text:
            print("%s is out of date; run tools/wine-theme-build.py" % OUTPUT.relative_to(ROOT), file=sys.stderr)
            return 1
        print("%s is up to date" % OUTPUT.relative_to(ROOT))
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(text, encoding="utf-8")
    print("wrote %s (%d colours per mode)" % (OUTPUT.relative_to(ROOT), len(document["wine"]["colors"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
