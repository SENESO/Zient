#!/usr/bin/env python3
"""Which desktop entries resolve an icon, and which fall back.

The app grid is the one screen that shows the whole icon set at once, and run
194's frame has it half applied. A photograph cannot say which tile is a real
icon and which is a fallback that happens to have a plate, so this reads the
entries instead.

Two sources: the entries this repository ships (ours, and ours to fix), and -
once the guest's own audit lands in the journal - every installed application.
This tool covers the first: it fails if one of our own entries names an icon our
theme does not carry, because that is a packaging fault we can catch before a
build rather than after a photograph.

    tools/icon-audit.py            # ours, from mkosi.extra
    tools/icon-audit.py --all      # every entry found under mkosi.extra
"""
import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APPLICATIONS = ROOT / "mkosi.extra/usr/share/applications"
ICONS = ROOT / "mkosi.extra/usr/share/icons"


def icon_names():
    """Every icon name the shipped theme carries, by file name."""
    names = set()
    for path in ICONS.rglob("*.svg"):
        names.add(path.stem)
    for path in ICONS.rglob("*.png"):
        names.add(path.stem)
    return names


def entries():
    for path in sorted(APPLICATIONS.glob("*.desktop")):
        text = path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"^Icon=(.+)$", text, re.MULTILINE)
        yield path.name, (match.group(1).strip() if match else None)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    names = icon_names()
    ours, unresolved = [], []
    for entry, icon in entries():
        if icon is None:
            unresolved.append((entry, "(no Icon= line)"))
            continue
        ours.append((entry, icon))
        if icon not in names:
            unresolved.append((entry, icon))
    for entry, icon in ours:
        print("resolved   %-32s %s" % (entry, icon))
    for entry, icon in unresolved:
        print("FALLBACK   %-32s %s" % (entry, icon))
    print("%d entries, %d unresolved, %d icon names in the theme"
          % (len(ours), len(unresolved), len(names)))
    return 1 if unresolved else 0


if __name__ == "__main__":
    sys.exit(main())
