#!/usr/bin/env python3
"""Resolve every catalogue entry to the desktop file that belongs to it.

A real program shows the icon its own package installed, and the store finds it
through the program's desktop file. The catalogue id is not always the desktop
id - vscode is code.desktop, LibreOffice is libreoffice-startcenter.desktop - so
the answer is resolved once, where the packages are installed, and written into
the entry. A build that would show a placeholder then fails instead of shipping
one.

Matching, in order: the entry's own "desktop" field; the display name the
desktop file carries; the executable's basename against the entry's id.

Usage:
    tools/catalog-desktop-ids.py                     # resolve and write
    tools/catalog-desktop-ids.py --check             # report, write nothing
    tools/catalog-desktop-ids.py --accept-missing    # record "no_icon": true
                                                     # for entries that cannot
                                                     # resolve, and pass
"""

import argparse
import collections
import json
import os
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
# The catalogue is in the repository before a build and at its installed path
# in the image. The tool is copied into the image, so its own location says
# nothing about where the catalogue is; the first of these that exists is the
# one to use. The post-install script names the installed path explicitly,
# because a build once stopped here looking for the catalogue in the staging
# tree instead of the one the image ships.
INSTALLED = pathlib.Path("/usr/share/zient/store/catalog.json")
CATALOG_CANDIDATES = (
    ROOT / "mkosi.extra/usr/share/zient/store/catalog.json",
    pathlib.Path(os.environ["ZIENT_ROOT"]) / "usr/share/zient/store/catalog.json"
    if os.environ.get("ZIENT_ROOT") else INSTALLED,
)
CATALOG = next((path for path in CATALOG_CANDIDATES if path.is_file()),
               CATALOG_CANDIDATES[0])
APPLICATIONS = pathlib.Path("/usr/share/applications")

# A program with no desktop file at all: a command-line tool, a library, a
# language runtime. These are the only entries allowed to end up without one,
# and only when --accept-missing says so.
FIELD = re.compile(r"^(Name|Exec)=(.*)$", re.M)


def installed(directory):
    """Every desktop file as (desktop id, display name, executable)."""
    found = []
    for path in sorted(pathlib.Path(directory).glob("*.desktop")):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        fields = dict(FIELD.findall(text))
        executable = (fields.get("Exec") or "").split()
        found.append((path.name, fields.get("Name") or "",
                      executable[0].rsplit("/", 1)[-1] if executable else ""))
    return found


def match(entry, candidates):
    if entry.get("desktop"):
        return entry["desktop"]
    wanted = (entry.get("name") or "").strip().casefold()
    if wanted:
        for desktop_id, display_name, _ in candidates:
            if display_name.strip().casefold() == wanted:
                return desktop_id
    wanted_id = (entry.get("id") or "").strip().casefold()
    for desktop_id, _, executable in candidates:
        if executable.casefold() == wanted_id:
            return desktop_id
    # A desktop file whose name starts with the entry's ("LibreOffice" for
    # libreoffice-startcenter, "VLC media player" for vlc). Shortest wins, so
    # the suite's own launcher beats "LibreOffice Calc".
    if wanted:
        prefixed = [(display_name, desktop_id) for desktop_id, display_name, _ in candidates
                    if display_name.strip().casefold().startswith(wanted)]
        if prefixed:
            return sorted(prefixed, key=lambda pair: len(pair[0]))[0][1]
    return None


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default=str(CATALOG))
    parser.add_argument("--applications", default=str(APPLICATIONS))
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--accept-missing", action="store_true")
    options = parser.parse_args(argv)

    path = pathlib.Path(options.catalog)
    print("reading the catalogue from %s" % path)
    document = json.loads(path.read_text(encoding="utf-8"),
                          object_pairs_hook=collections.OrderedDict)
    candidates = installed(options.applications)
    print("%d desktop files in %s" % (len(candidates), options.applications))
    # An applications directory that reads as empty is never right: the image
    # always has desktop files in it. Zero here means the resolver is looking at
    # the wrong root, or running before the packages land, and every entry would
    # then "resolve" to nothing - a green build with a broken store.
    if not candidates:
        print("ERROR: no desktop files in %s; refusing to resolve against nothing"
              % options.applications)
        return 1

    resolved, missing = 0, []
    for app in document["apps"]:
        desktop_id = match(app, candidates)
        if desktop_id:
            if app.get("desktop") != desktop_id:
                app["desktop"] = desktop_id
                resolved += 1
            app.pop("no_icon", None)
        elif not app.get("no_icon"):
            missing.append(app["id"])

    # A catalogue lists programs the store can install, and most of them are
    # not in the image: their packages arrive when the user asks for one, and
    # the desktop file appears with them. Those entries are not a fault. Only a
    # program that is here and still has no desktop file is one - that is the
    # case that would put a placeholder in the store.
    absent = [app_id for app_id in missing if not shutil.which(app_id)]
    unresolved = [app_id for app_id in missing if shutil.which(app_id)]
    if absent:
        print("%d entries are not installed in the image yet" % len(absent))
    if unresolved:
        print("no desktop file for %d installed programs: %s"
              % (len(unresolved), ", ".join(unresolved)))
        if not options.accept_missing:
            print("run with --accept-missing to record them as having no icon")
            return 1
        for app in document["apps"]:
            if app["id"] in unresolved:
                app["no_icon"] = True

    if options.check:
        print("would resolve %d entries" % resolved)
        return 0

    path.write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("resolved %d entries, %d without a desktop file" % (resolved, len(missing)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
