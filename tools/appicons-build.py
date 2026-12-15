#!/usr/bin/env python3
"""One icon per catalogue application: a Phosphor fill glyph on our own plate.

The plate is tools/iconplate.py: 1024 canvas, 26% continuous corner, a soft
gradient, a white hairline rim, and the glyph at 55% of the canvas. Every
number there carries its source.

The glyphs are Phosphor Icons, MIT, package @phosphor-icons/core 2.1.1, Fill
weight, vendored into tools/phosphor_fill.py with the licence beside it in
tools/phosphor/LICENSE. Fill rather than stroke: a thin stroke blown up onto a
coloured plate reads as a hairline and disappears at dock size.

Only our own applications are drawn here. A real program shows its own icon,
taken from the package that installs it into the icon theme under its own name;
the store asks for that name and the theme answers with the program's file. A
plate drawn by us for VLC would be our artwork presented as VLC's logo, which is
both wrong and the owner's call.

Known gap: the set is drawn for 32 px and up. At 16 px the dense glyphs fill
in - Steam's spokes and the Store's awning merge into a white block - and the
fix is a separate, simpler drawing per icon at that size, the way Apple ships
small variants. No Zient surface is 16 px today, so this is noted rather than
done; if one appears, that is the work.

What must not appear: a letter inside an application icon. The store's cards
carried the application's initial in a rounded square for one run, which is the
cheapest thing a card can show and is not an icon.

Usage: tools/appicons-build.py [--check] [--preview DIR]
"""

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import iconplate  # noqa: E402
import phosphor_fill  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
OUT = ROOT / "mkosi.extra/usr/share/icons/Zient/scalable/apps"

# One hue per family. Every pair has to clear 3:1 against white, because the
# glyph is white and a washed-out plate turns it to mud at dock size; the test
# computes that ratio rather than trusting the eye.
PALETTE = {
    "blue": ("#3B82F6", "#1D4ED8"),
    "indigo": ("#6366F1", "#3730A3"),
    "violet": ("#A855F7", "#6B21A8"),
    "magenta": ("#EC4899", "#9D174D"),
    "red": ("#EF4444", "#991B1B"),
    "orange": ("#EA580C", "#9A3412"),
    "amber": ("#D97706", "#78350F"),
    "green": ("#16A34A", "#15803D"),
    "teal": ("#0D9488", "#0F766E"),
    "cyan": ("#0891B2", "#0E7490"),
    "slate": ("#64748B", "#334155"),
    "stone": ("#78716C", "#44403C"),
}

# The applications whose icons are ours to draw. Everything else in the
# catalogue is a real program with its own icon, and we do not shadow it.
OURS = {
    "photocraft", "vectorcraft", "filmcraft", "lightcraft", "pdfcraft",
    "effectcraft", "anicraft", "designcraft", "figcraft", "texturecraft",
    "materialcraft", "soundcraft", "wordcraft", "deckcraft", "cadcraft",
    "gridcraft", "craft-anything",
}

# category -> hue. A category keeps one hue, so a grid sorted by kind reads as
# colour-coded without a legend. Grey is kept for the system families only: a
# grey plate reads as a disabled control.
HUES = {
    "Image editor": "blue",
    "Photo library and raw developer": "blue",
    "Graphics": "blue",
    "Vector illustration": "indigo",
    "Interface design": "indigo",
    "Design": "indigo",
    "Page layout and publishing": "indigo",
    "Video editor": "violet",
    "Video": "violet",
    "Media": "violet",
    "Motion graphics and VFX": "violet",
    "2D vector animation": "violet",
    "Digital audio workstation": "magenta",
    "Audio": "magenta",
    "Word processing": "amber",
    "Documents": "amber",
    "Office": "amber",
    "PDF workbench": "amber",
    "Books": "amber",
    "Presentations": "orange",
    "Spreadsheets": "orange",
    "Code editor": "indigo",
    "Development tools": "indigo",
    "Android apps": "green",
    "Sandbox": "green",
    "3D": "green",
    "3D texture painting": "green",
    "Procedural materials": "green",
    "CAD and drafting": "green",
    "Network": "cyan",
    "File sharing": "cyan",
    "Mail": "cyan",
    "Messaging": "cyan",
    "Science": "teal",
    "Education": "teal",
    "Languages": "teal",
    "Geography": "teal",
    "Gaming": "red",
    "Strategy": "red",
    "Software exploration": "stone",
    "System": "stone",
    "Utility": "stone",
}

# app id -> Phosphor Fill glyph. Chosen per application, not per category: two
# applications of one kind are never the same picture, and a glyph says what
# the program is for rather than which shelf it sits on.
APP_GLYPHS = {
    # the in-house creative suite
    "photocraft": "image",
    "vectorcraft": "pen-nib",
    "filmcraft": "film-strip",
    "lightcraft": "aperture",
    "pdfcraft": "file-pdf",
    "effectcraft": "sparkle",
    "anicraft": "play-circle",
    "designcraft": "article",
    "figcraft": "frame-corners",
    "texturecraft": "paint-brush",
    "materialcraft": "swatches",
    "soundcraft": "faders",
    "wordcraft": "file-text",
    "deckcraft": "presentation-chart",
    "cadcraft": "ruler",
    "gridcraft": "table",
    "craft-anything": "compass",
    # system utilities
    "gnome-calculator": "calculator",
    "gnome-disk-utility": "hard-drives",
    "gnome-system-monitor": "chart-line",
    "gnome-sushi": "eye",
    "file-roller": "archive",
    "gnome-tweaks": "sliders",
    "gnome-shell-extension-manager": "squares-four",
    "seahorse": "key",
    "gnome-text-editor": "note-pencil",
    # third-party applications the store carries
    "steam": "steam-logo",
    "libreoffice": "files",
    "gimp": "paint-bucket",
    "inkscape": "bezier-curve",
    "krita": "palette",
    "blender": "cube-focus",
    "obs-studio": "broadcast",
    "vlc": "monitor-play",
    "thunderbird": "envelope",
    "waydroid": "device-mobile",
    # development
    "dotnet-sdk": "brackets-curly",
    "python-tools": "terminal",
    "nodejs": "hexagon",
    "rust-toolchain": "gear",
    "go-toolchain": "flag",
    "openjdk": "coffee",
    "vscode": "code",
    "zed": "cursor",
    "gnome-builder": "hammer",
    "neovim": "keyboard",
    "tilix": "terminal-window",
    "git": "git-branch",
    "meld": "git-diff",
    "git-cola": "git-commit",
    "podman": "shipping-container",
    "docker": "cube",
    "postgresql": "database",
    "sqlitebrowser": "stack",
    "jupyter": "notebook",
    "dbeaver": "tree-structure",
    "bruno": "paper-plane-tilt",
    "insomnia": "moon-stars",
    "gamemode": "lightning",
    "mangohud": "gauge",
    "lutris": "game-controller",
    "openssh-server": "lock-key",
    "remmina": "desktop",
    "wireshark": "pulse",
    "nmap": "crosshair",
    "virt-manager": "monitor",
    "tmux": "columns",
    "btop": "gauge",
    # documents, media and communication
    "font-manager": "text-aa",
    "calibre": "book-open",
    "okular": "book-bookmark",
    "kdenlive": "film-slate",
    "ardour": "wave-sine",
    "evince": "file-magnifying-glass",
    "telegram": "paper-plane-right",
    "signal": "chat-circle-dots",
    "element": "chat-teardrop",
    "qbittorrent": "magnet",
    # games and learning
    "openttd": "train",
    "wesnoth": "shield",
    "zeroad": "sword",
    "luanti": "stack",
    "gcompris": "student",
    "stellarium": "planet",
    "kstars": "star",
    "kalzium": "atom",
    "kgeography": "globe",
    "anki": "cards",
    "klettres": "translate",
}


def assign():
    """app id -> (hue, glyph). Fails loudly on a gap or a repeat."""
    document = json.loads(CATALOG.read_text(encoding="utf-8"))
    assignment = {}
    taken = {}
    for app in document["apps"]:
        if app["id"] not in OURS:
            continue
        glyph = APP_GLYPHS.get(app["id"])
        if glyph is None:
            raise SystemExit("%s: no glyph chosen" % app["id"])
        if glyph not in phosphor_fill.GLYPHS:
            raise SystemExit("%s: %s is not vendored in tools/phosphor_fill.py"
                             % (app["id"], glyph))
        hue = HUES.get(app.get("category"), "stone")
        key = (hue, glyph)
        if key in taken:
            raise SystemExit("%s and %s are the same picture (%s, %s)"
                             % (taken[key], app["id"], hue, glyph))
        taken[key] = app["id"]
        assignment[app["id"]] = (hue, glyph)
    return document, assignment


def svg_for(app, assignment=None):
    if assignment is None:
        _, assignment = assign()
    hue, glyph = assignment[app["id"]]
    light, dark = PALETTE[hue]
    bbox, body = phosphor_fill.GLYPHS[glyph]
    return iconplate.render(light, dark, body, bbox, app["name"],
                            "plate-%s" % app["id"].replace(".", "-"))


def apps():
    document, assignment = assign()
    return [app for app in document["apps"] if app["id"] in assignment]


def prune(document, check=False):
    """Remove a plate drawn for a program that is not ours.

    A file in the theme named after a real program's icon name shadows the icon
    that program installed, so a stale plate is worse than no plate at all.
    """
    found = []
    for app in document["apps"]:
        if app["id"] in OURS:
            continue
        path = OUT / ("%s.svg" % app["id"])
        if path.is_file():
            found.append(path.name)
            if not check:
                path.unlink()
    return found


def main(argv):
    check = "--check" in argv
    preview = argv[argv.index("--preview") + 1] if "--preview" in argv else None
    OUT.mkdir(parents=True, exist_ok=True)
    written, stale = 0, []
    document, assignment = assign()
    for app in apps():
        path = OUT / ("%s.svg" % app["id"])
        body = svg_for(app, assignment)
        if check:
            if not path.is_file() or path.read_text(encoding="utf-8") != body:
                stale.append(path.name)
            continue
        path.write_text(body, encoding="utf-8")
        written += 1
    shadowing = prune(document, check)
    if check:
        for name in stale:
            print("stale: %s" % name)
        for name in shadowing:
            print("shadows a real program's icon: %s" % name)
        return 1 if stale or shadowing else 0
    print("wrote %d application icons" % written)
    if preview:
        render_preview(preview)
    return 0


def render_preview(directory):
    """The set as PNGs, so a plate can be looked at without a browser."""
    import cairosvg

    target = pathlib.Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    document, assignment = assign()
    for app in apps():
        png = cairosvg.svg2png(bytestring=svg_for(app, assignment).encode("utf-8"),
                               output_width=256, output_height=256)
        (target / ("%s.png" % app["id"])).write_bytes(png)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
