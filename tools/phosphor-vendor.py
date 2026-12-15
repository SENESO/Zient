#!/usr/bin/env python3
"""Vendor the Phosphor fill glyphs the icon sets use into tools/phosphor_fill.py.

Phosphor Icons is MIT, package @phosphor-icons/core. This script is a one-off
development step, not part of the build: it needs the unpacked npm package and
cairosvg (to measure each glyph's ink), and its output is committed.

    curl -sL -o /tmp/phosphor.tgz \\
      https://registry.npmjs.org/@phosphor-icons/core/-/core-2.1.1.tgz
    tar xzf /tmp/phosphor.tgz -C /tmp/ph
    tools/phosphor-vendor.py /tmp/ph/package

The glyph names come from the two build scripts' own tables, so a name that is
used but not vendored is impossible to miss.
"""

import importlib.util
import io
import pathlib
import re
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
TARGET = TOOLS / "phosphor_fill.py"
LICENCE = TOOLS / "phosphor/LICENSE"
PACKAGE = "@phosphor-icons/core"
VERSION = "2.1.1"


def wanted():
    """Every glyph name the two icon generators ask for."""
    stub = types.ModuleType("phosphor_fill")
    stub.GLYPHS = {}
    stub.VIEW = 256
    sys.modules["phosphor_fill"] = stub
    sys.path.insert(0, str(TOOLS))

    def load(filename):
        spec = importlib.util.spec_from_file_location(filename.replace("-", "_"),
                                                      TOOLS / filename)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    appicons = load("appicons-build.py")
    icons = load("icons-build.py")
    names = set(appicons.APP_GLYPHS.values())
    names |= set(icons.APP_PHOSPHOR.values())
    return sorted(names)


def ink(package, name):
    """The glyph's inner SVG and the bounding box of its ink, in viewBox units."""
    import cairosvg
    from PIL import Image

    path = package / "assets/fill" / ("%s-fill.svg" % name)
    text = path.read_text(encoding="utf-8")
    inner = re.sub(r"^.*?<svg[^>]*>", "", text, flags=re.S)
    inner = re.sub(r"</svg>\s*$", "", inner, flags=re.S).strip()
    png = cairosvg.svg2png(bytestring=text.encode("utf-8"),
                           output_width=256, output_height=256)
    box = Image.open(io.BytesIO(png)).convert("RGBA").split()[3].getbbox()
    return tuple(float(v) for v in box), inner


def main(argv):
    package = pathlib.Path(argv[0] if argv else "/tmp/ph/package")
    names = wanted()
    missing = [n for n in names
               if not (package / "assets/fill" / ("%s-fill.svg" % n)).is_file()]
    if missing:
        raise SystemExit("not in %s %s: %s" % (PACKAGE, VERSION, ", ".join(missing)))

    lines = [
        '"""Phosphor Icons, Fill weight, vendored so the build needs no network.',
        "",
        "Source: %s %s, https://github.com/phosphor-icons/core, retrieved" % (PACKAGE, VERSION),
        "15 Dec 2026 from the npm registry tarball",
        "https://registry.npmjs.org/%s/-/core-%s.tgz" % (PACKAGE, VERSION),
        "",
        "Licence: MIT, Copyright (c) 2023 Phosphor Icons. The licence text is in",
        "tools/phosphor/LICENSE and ships with the icons. Commercial use needs no",
        "attribution; the notice is kept because keeping it costs nothing.",
        "",
        "Each entry is (bounding box of the glyph's ink in its 256 viewBox, inner",
        "SVG). The box is measured, not declared: the package states no bounds, and",
        "the fill glyphs fill between 69% and 100% of their grid, so the plate",
        "places each one by its ink to hold one optical size across the set.",
        "",
        "Regenerate with tools/phosphor-vendor.py; this module is its committed",
        'output."""',
        "",
        "SOURCE = %r" % PACKAGE,
        "VERSION = %r" % VERSION,
        "LICENCE = 'MIT'",
        "VIEW = 256",
        "",
        "GLYPHS = {",
    ]
    for name in names:
        box, inner = ink(package, name)
        lines.append("    %r: ((%s), %r)," % (name, ", ".join("%.1f" % v for v in box), inner))
    lines.append("}")
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")

    LICENCE.parent.mkdir(parents=True, exist_ok=True)
    LICENCE.write_text((package / "LICENSE").read_text(encoding="utf-8"), encoding="utf-8")
    print("vendored %d glyphs from %s %s" % (len(names), PACKAGE, VERSION))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
