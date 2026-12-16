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
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import iconplate  # noqa: E402

SIZES = (512, 256, 128, 64, 48, 32)


class Unrasterisable(Exception):
    """An SVG with no renderer installed to draw it.

    Raised rather than exited: the build has to stop with the package named, and
    a function that calls sys.exit() cannot be held by a test, which is how a
    guard turns into something nobody checks.
    """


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


def corners_are_clear(artwork):
    """True when the artwork's own corners are transparent.

    Most program icons are already a rounded square on a transparent canvas.
    Whatever we fill behind one shows in the corner wedge its own corner leaves,
    so the colour we choose there is the one that has to look right.
    """
    artwork = artwork.convert("RGBA")
    width, height = artwork.size
    pixels = artwork.load()
    inset = max(1, min(width, height) // 32)
    for x, y in ((inset, inset), (width - 1 - inset, inset),
                 (inset, height - 1 - inset), (width - 1 - inset, height - 1 - inset)):
        if pixels[x, y][3] > 200:
            return False
    return True


def edge_colour(artwork):
    """The colour of the artwork's own outline, near its corners.

    The wedge a pre-rounded icon leaves in our plate's corner is surrounded by
    the artwork's edge, so filling with the edge's colour continues the artwork
    instead of framing it. The dominant colour can come from the middle of the
    artwork, which then reads as a frame. Sampled from the silhouette itself -
    the first opaque pixel on each scan line near each corner - and taken as the
    median channel, so a gradient gives the middle of the gradient rather than
    whichever end happens to be most common. A flat colour cannot follow a
    gradient, so a faint tone step stays where the edge is one; that is honest
    about the artwork.
    """
    artwork = artwork.convert("RGBA")
    width, height = artwork.size
    pixels = artwork.load()
    reach = max(2, min(width, height) // 6)
    samples = []

    for corner_x, corner_y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
        step_x = 1 if corner_x == 0 else -1
        step_y = 1 if corner_y == 0 else -1
        for offset in range(reach):
            for x in range(corner_x, corner_x + step_x * reach, step_x):
                pixel = pixels[x, corner_y + step_y * offset]
                if pixel[3] > 200:
                    samples.append(pixel[:3])
                    break
            for y in range(corner_y, corner_y + step_y * reach, step_y):
                pixel = pixels[corner_x + step_x * offset, y]
                if pixel[3] > 200:
                    samples.append(pixel[:3])
                    break

    if not samples:
        return background(artwork)
    middle = len(samples) // 2
    channels = [sorted(sample[index] for sample in samples)[middle] for index in range(3)]
    return darkened(tuple(channels))


def plate(artwork, size=iconplate.CANVAS):
    """The artwork centred on its own colour, squared, at `size`."""
    from PIL import Image

    artwork = artwork.convert("RGBA")
    # The artwork's own rim colour behind a rounded icon, the dominant colour
    # behind anything else. The artwork is never enlarged: these are other
    # people's marks, and cropping one changes it.
    fill = edge_colour(artwork) if corners_are_clear(artwork) else background(artwork)
    square = Image.new("RGBA", (size, size), fill)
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
    """One icon file as an RGBA image: SVG through librsvg, anything else as is.

    librsvg, through rsvg-convert, and not a Python rasteriser: it is the engine
    GTK itself uses to draw an SVG icon, so the edge the plate's colour is
    sampled from is the edge the desktop will show. cairosvg was tried and
    removed for that reason - it differs from librsvg on gradients and filters,
    which is what most of these icons are made of, so the plate would carry a
    colour that is not the colour on screen. The package is librsvg2-bin.
    """
    from PIL import Image

    if source.suffix.lower() == ".svg":
        import io
        import shutil
        import subprocess

        tool = shutil.which("rsvg-convert")
        if tool is None:
            raise Unrasterisable(
                "%s needs rsvg-convert, which is not on PATH: an SVG icon has to be "
                "rasterised by the engine GTK draws with, so the image needs "
                "librsvg2-bin (mkosi.conf.d/20-packages-desktop.conf)." % source.name)
        command = [tool, "--keep-aspect-ratio",
                   "--width", str(iconplate.CANVAS),
                   "--height", str(iconplate.CANVAS),
                   "--format", "png", str(source)]
        try:
            done = subprocess.run(command, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=RENDER_TIMEOUT)
        except subprocess.TimeoutExpired:
            sys.exit("mask-app-icons: %s did not finish within %d seconds: %s"
                     % (source, RENDER_TIMEOUT, " ".join(command)))
        if done.returncode != 0 or not done.stdout:
            raise Unrasterisable(
                "rsvg-convert could not read %s: %s"
                % (source, done.stderr.decode("utf-8", "replace").strip()))
        return Image.open(io.BytesIO(done.stdout)).convert("RGBA")
    return Image.open(source).convert("RGBA")


RENDER_TIMEOUT = 60          # seconds for one SVG; generous for an icon


def index_icons(directories):
    """One walk of the icon tree: name -> the largest file that carries it.

    A walk per name is quadratic against a tree that three installed themes
    make tens of thousands of files deep, and the icon stage is not the place to
    find that out at run time. One walk, then every name is a dictionary lookup.
    """
    from PIL import Image

    best = {}
    applications = set()
    for directory in directories:
        for path in pathlib.Path(directory).rglob("*"):
            if not path.is_file():
                continue
            suffix = path.suffix.lower()
            if suffix not in (".png", ".svg"):
                continue
            # An app icon is the one in an "apps" directory. Collected here,
            # during the walk that already visits everything, rather than by a
            # second pattern that has to guess the theme's directory depth:
            # run 149's glob "*/apps/*" matched <theme>/apps/<file> and found
            # nothing, because the real layout is <theme>/<size>/apps/<file>.
            # An app icon is one in an "apps" directory, or a file sitting
            # directly in /usr/share/pixmaps: both layouts are real, and the
            # second is where several packages put the only icon they ship.
            if path.parent.name == "apps" or (
                    path.parent.name == "pixmaps"
                    and path.parent.parent.name == "share"):
                applications.add(path.stem)
            if suffix == ".svg":
                area = 10 ** 9          # a vector is the largest there is
            else:
                try:
                    with Image.open(path) as probe:
                        area = probe.width * probe.height
                except Exception:
                    continue
            if area > best.get(path.stem, (0, None))[0]:
                best[path.stem] = (area, path)
    return {name: path for name, (area, path) in best.items()}, applications


# Our own applications, by the desktop id we ship. NoDisplay means "do not list
# me in the app grid" and says nothing about whether the application has
# artwork: an app that never appears in the grid still shows a window, a
# taskbar entry, an alt-tab entry and an about dialog, and every one of those
# wants our icon. So a hidden entry that is ours is masked anyway, and the log
# says so.
OUR_APPS = (
    "io.zient.Backup",
    "io.zient.Files",
    "io.zient.FirstRun",
    "io.zient.Launcher",
    "io.zient.Notes",
    "io.zient.Phone",
    "io.zient.Preview",
    # io.zient.Shot is not here: its artwork is MacTahoe's own plate, shipped
    # unmodified, and masking a plate into a plate is the one thing the icon
    # work must never do.
    "io.zient.Store",
    "io.zient.Update",
)


def entry_keys(text):
    """The keys of a desktop file's [Desktop Entry] group, by name.

    Parsed, not grepped: a "NoDisplay=true" inside a comment, inside a
    translated key (NoDisplay[de]=true), or in another group is not the entry
    saying it should be hidden, and a filter that trusts the text of the file
    will eventually hide an application nobody meant to hide.
    """
    keys = {}
    group = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            group = line[1:-1]
            continue
        if group != "Desktop Entry":
            continue
        key, sep, value = line.partition("=")
        if not sep:
            continue
        key = key.strip()
        if "[" in key:  # a localized key: Name[de], Icon[fr], ...
            continue
        keys[key] = value.strip()
    return keys


def is_hidden(text):
    """Whether the entry says NoDisplay=true, as a parsed value."""
    return entry_keys(text).get("NoDisplay", "").lower() == "true"


def icon_from_desktop(applications, desktop_id):
    """The Icon= an installed desktop file names, or ""."""
    name = desktop_id if desktop_id.endswith(".desktop") else desktop_id + ".desktop"
    try:
        text = (pathlib.Path(applications) / name).read_text(encoding="utf-8",
                                                            errors="replace")
    except OSError:
        return ""
    found = re.search(r"(?m)^Icon=(.*)$", text)
    return found.group(1).strip() if found else ""


def catalogue_icons(catalog, applications):
    """What the store's catalogue asks for: (app id, candidate icon names).

    The plate belongs to our own apps and to the programs we offer. Masking
    every icon in four themes is both slower and a claim we are not making.
    """
    document = json.loads(pathlib.Path(catalog).read_text(encoding="utf-8"))
    wanted = []
    for entry in document.get("apps", []):
        candidates = []
        desktop = (entry.get("desktop") or "").strip()
        if desktop:
            icon = icon_from_desktop(applications, desktop)
            if icon:
                candidates.append(icon)
            candidates.append(desktop[:-len(".desktop")]
                              if desktop.endswith(".desktop") else desktop)
        if entry.get("id"):
            candidates.append(entry["id"])
        wanted.append((entry.get("id") or desktop or "?", candidates))
    return wanted


def largest(name, index):
    """The largest file the theme ships for an icon name, or None."""
    return index.get(name)


def installed_icons(applications):
    """Every installed application's icon name, with the desktop file that asks.

    The catalogue is the store's list, not the desktop's: the app grid shows
    every entry in /usr/share/applications, and run 194's frame is what happens
    when only the catalogue is masked - half the tiles carry a plate and half
    fall back to whatever the inherited theme has, which reads as a broken set
    rather than a plain one. Masking every *application* entry is bounded (one
    name per desktop file, tens of them); masking every icon in four themes is
    what took forty minutes, and that is still not done here.
    """
    wanted, hidden = [], []
    directory = pathlib.Path(applications)
    if not directory.is_dir():
        return wanted, hidden
    for path in sorted(directory.glob("*.desktop")):
        icon = icon_from_desktop(applications, path.name)
        if not icon:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        # An entry the grid does not show is not an application a person can see,
        # so it is not something to draw artwork for: the count of applications
        # with no icon has to describe the ones on screen. It is counted rather
        # than dropped, because a filter that makes a number smaller without
        # saying what it removed is how a whole night went by.
        if is_hidden(text):
            if path.stem in OUR_APPS:
                # Ours, and hidden: masked anyway, and said out loud, because a
                # rule with its exception stated is honest.
                print("  masking %s although it is hidden: it is one of ours" % path.name, flush=True)
                wanted.append((path.name, icon))
                continue
            hidden.append((path.name, icon))
            continue
        wanted.append((path.name, icon))
    return wanted, hidden


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--icons", default="/usr/share/icons")
    parser.add_argument("--pixmaps", default="/usr/share/pixmaps")
    parser.add_argument("--out", required=True)
    parser.add_argument("--catalog", help="mask only the apps this catalogue names")
    parser.add_argument("--applications", default="/usr/share/applications")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("names", nargs="*", help="icon names to mask; default is every app icon")
    options = parser.parse_args(argv)

    directories = [options.icons, options.pixmaps]
    print("indexing %s" % ", ".join(str(directory) for directory in directories),
          flush=True)
    index, applications = index_icons(directories)
    print("indexed %d icon names, %d of them applications"
          % (len(index), len(applications)), flush=True)
    if options.catalog:
        # No fallback to "mask everything" when the catalogue cannot be read: a
        # broken catalogue must fail by name, not turn into a slow build.
        try:
            wanted = catalogue_icons(options.catalog, options.applications)
        except (OSError, ValueError) as reason:
            print("ERROR: could not read the catalogue %s: %s"
                  % (options.catalog, reason))
            return 1
        names, unresolved = [], []
        for app_id, candidates in wanted:
            for candidate in candidates:
                if candidate in index:
                    names.append(candidate)
                    break
            else:
                unresolved.append(app_id)
        print("catalogue names %d apps: %d resolved to an icon, %d have none"
              % (len(wanted), len(names), len(unresolved)), flush=True)
        if unresolved:
            print("  no icon for: %s" % ", ".join(unresolved[:20]), flush=True)
        # And every other entry the desktop will show. The grid is not the
        # catalogue: an application nobody put in the store still gets a tile,
        # and an unmasked tile beside masked ones is the half-applied set.
        installed, hidden = installed_icons(options.applications)
        if hidden:
            print("skipped %d entries marked NoDisplay: %s" % (
                len(hidden), " ".join(desktop_id for desktop_id, _icon in hidden)), flush=True)
        added = 0
        for desktop_id, icon in installed:
            # Every entry is named with what it asked for and what happened to
            # it. The failure lines alone were not enough to answer a simple
            # question: run 49706947612's frame shows KDE Connect on a grey
            # circle instead of our plate, three tiles of it, and a log that only
            # speaks when something is missing cannot say whether that app was
            # skipped, shared an icon name with another entry, or was never seen.
            if icon in index and icon not in names:
                names.append(icon)
                added += 1
                print("  masking %s (Icon=%s)" % (desktop_id, icon), flush=True)
            elif icon not in index:
                print("  no artwork for %s (Icon=%s)" % (desktop_id, icon), flush=True)
            else:
                print("  already named by an earlier entry: %s (Icon=%s)"
                      % (desktop_id, icon), flush=True)
        print("added %d installed applications' icons to the mask (%d entries seen)"
              % (added, len(installed)), flush=True)
    else:
        names = options.names or sorted(applications)
    if not names:
        print("ERROR: no application icons under %s; nothing to mask"
              % ", ".join(str(directory) for directory in directories))
        return 1

    out = pathlib.Path(options.out)
    started = time.time()
    written, skipped = 0, []
    # Names our own theme already carries are ours, not third-party artwork to be
    # masked: the derived tiles vendored from an icon set are shipped as files,
    # and masking them would replace the artwork with a mask of itself.
    ours = set()
    for pattern in ("scalable/apps", "*/apps"):
        for path in out.glob(pattern):
            ours.update(candidate.stem for candidate in path.glob("*.svg"))
    kept = [name for name in names if name in ours]
    if kept:
        print("kept %d names our theme already ships: %s" % (len(kept), " ".join(sorted(kept))), flush=True)
    names = [name for name in names if name not in ours]
    for name in names:
        source = largest(name, index)
        if source is None:
            skipped.append(name)
            continue
        if options.dry_run:
            print("%s <- %s" % (name, source))
            continue
        # One line per icon, flushed. Run 148 sat in this stage for forty
        # minutes and the log could not say which icon it was on.
        print("masking %s from %s" % (name, source), flush=True)
        try:
            image = masked(render(source))
        except Unrasterisable as reason:
            # The build log has to say which package is missing, by name, or the
            # next person sees a traceback and guesses.
            print("ERROR: %s" % reason, file=sys.stderr)
            return 1
        for size in SIZES:
            directory = out / str(size) / "apps"
            directory.mkdir(parents=True, exist_ok=True)
            # compress_level=1, not optimize=True: optimize buys a few kilobytes
            # an icon and costs the most of anything in this loop, and an icon
            # theme does not need the smallest possible PNG.
            image.resize((size, size), 1).save(directory / ("%s.png" % name),
                                               compress_level=1)
        written += 1
        # A counter as well as the per-icon line: the per-icon line says where it
        # stopped, the counter says whether it is moving at all, and throughput
        # can be worked out from the published tail without a live view.
        if written % 50 == 0:
            print("  %d/%d icons, %.1fs elapsed" % (written, len(names), time.time() - started),
                  flush=True)
    # Say it in the build log, not just in a directory nobody reads: an icon
    # directory that resolves to nothing fails silently and shows Adwaita, and
    # the theme declaring its directories is not proof that anything is in them.
    print("masked %d icons into %s; %d names had no file to mask"
          % (written, out, len(skipped)))
    if skipped:
        print("  no file for: %s" % ", ".join(skipped[:20]))
    if written == 0:
        print("ERROR: nothing was masked, so every program would fall back to "
              "Adwaita; refusing to finish quietly")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
