"""The wallpapers, and the two settings that make one the desktop's.

GNOME keeps the light and the dark choice in two keys, and a wallpaper that is
only set in one of them comes back wrong at sunset. Both are set here, always,
and both point at the same file: a Zient wallpaper does not change with the
theme unless someone makes a pair.
"""

import gettext
import os
import subprocess
from pathlib import Path

DOMAIN = "zient-wallpaper"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

SCHEMA = "org.gnome.desktop.background"


def directory():
    override = os.environ.get("ZIENT_BACKGROUNDS")
    if override:
        return Path(override)
    installed = Path("/usr/share/backgrounds/zient")
    if installed.is_dir():
        return installed
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "mkosi.extra/usr/share/backgrounds/zient"
        if candidate.is_dir():
            return candidate
    return installed


def catalogue(folder=None):
    """The wallpapers we ship, by the name a person would call them."""
    folder = directory() if folder is None else Path(folder)
    found = []
    seen = set()
    for path in sorted(list(folder.glob("*.jpg")) + list(folder.glob("*.png"))):
        if path.name == "default.png" or path.stem.endswith(("-1440p", "-2x")):
            continue
        if path.stem in seen:
            continue
        seen.add(path.stem)
        found.append({"name": path.stem, "path": path,
                      "title": {"midnight": _("Midnight"), "dawn": _("Dawn"),
                                "dune": _("Dune")}.get(path.stem, path.stem.title())})
    return found


def find(name, folder=None):
    for entry in catalogue(folder):
        if entry["name"] == name:
            return entry
    raise KeyError(_("there is no wallpaper called %s") % name)


def set_commands(path):
    """The gsettings calls that make one file the wallpaper, light and dark."""
    uri = "file://%s" % path
    return [["gsettings", "set", SCHEMA, "picture-uri", uri],
            ["gsettings", "set", SCHEMA, "picture-uri-dark", uri]]


def next_name(current, folder=None):
    names = [entry["name"] for entry in catalogue(folder)]
    if not names:
        raise KeyError(_("no wallpapers are installed"))
    if current in names:
        return names[(names.index(current) + 1) % len(names)]
    return names[0]


def current(run=subprocess.run):
    result = run(["gsettings", "get", SCHEMA, "picture-uri"], capture_output=True, text=True)
    return (result.stdout or "").strip().strip("'")
