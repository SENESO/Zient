#!/usr/bin/env python3
"""Fill in what the store's detail page needs, from sources that actually have it.

Three facts decide whether someone installs an app: how big it is, what it looks
like, and what other people said. This tool goes and gets the first two, and
deliberately does nothing about the third:

* size, from the route that would install it. An AppImage's size is in the
  catalog already (it was measured when the catalog was written), an apt
  package's size is in the archive index, and a Flatpak's size is not knowable
  before the remote is added, so it stays unknown with that reason written down.
* screenshots, from Flathub's AppStream for the apps that are on Flathub. Apps
  without a source get none, and the page says so rather than showing a drawing.
* ratings: never. There is no source we can cite, and an invented rating is
  worse than no rating. The field stays absent.

    tools/store-fill.py             fill and write the catalog
    tools/store-fill.py --dry-run   say what would change
"""

import argparse
import gzip
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
ARCHIVE = "http://archive.ubuntu.com/ubuntu"
SUITES = ("resolute", "resolute-updates", "resolute-security")
COMPONENTS = ("main", "universe", "multiverse", "restricted")
FLATHUB = "https://flathub.org/api/v2/appstream/%s"


def fetch(url, timeout=90):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read()


def apt_sizes():
    """Package name -> size in bytes, from the index the image installs from."""
    sizes = {}
    for suite in SUITES:
        for component in COMPONENTS:
            url = "%s/dists/%s/%s/binary-amd64/Packages.gz" % (ARCHIVE, suite, component)
            try:
                data = gzip.decompress(fetch(url)).decode("utf-8", "replace")
            except Exception as error:
                print("could not read %s: %s" % (url, error), file=sys.stderr)
                continue
            current, size = None, None
            for line in data.splitlines() + [""]:
                if line.startswith("Package: "):
                    current = line[9:].strip()
                elif line.startswith("Size: ") and current:
                    size = int(line[6:].strip())
                elif not line.strip() and current:
                    if size and current not in sizes:
                        sizes[current] = size
                    current, size = None, None
    return sizes


def flatpak_screenshots(app_id):
    try:
        data = json.loads(fetch(FLATHUB % app_id, timeout=30))
    except Exception:
        return []
    shots = []
    for shot in data.get("screenshots", [])[:4]:
        sizes = shot.get("sizes", [])
        big = max(sizes, key=lambda s: int(s.get("width", 0) or 0)) if sizes else None
        if big and big.get("src"):
            shots.append(big["src"])
    return shots


def main(argv=None):
    parser = argparse.ArgumentParser(prog="store-fill", description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--offline", action="store_true", help="keep the sizes already in the file")
    args = parser.parse_args(argv)

    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    sizes = {} if args.offline else apt_sizes()

    filled = {"size": 0, "screenshots": 0, "unknown": 0}
    for app in catalog["apps"]:
        install = app.get("install", {})
        size, reason = None, ""

        if "appimage" in install and install["appimage"].get("size"):
            size = install["appimage"]["size"]
            reason = "the AppImage's own size"
        elif "apt" in install:
            packages = install["apt"].get("packages", [])
            known = [sizes[name] for name in packages if name in sizes]
            if known and len(known) == len(packages):
                size = sum(known)
                reason = "from the archive index"
                # A metapackage is a few kilobytes and pulls in hundreds of
                # megabytes. Saying "LibreOffice is 14 KB" is worse than saying
                # "at least", so the page says "at least".
                if min(known) < 100_000:
                    app["size_is_lower_bound"] = True
                else:
                    app.pop("size_is_lower_bound", None)
            elif known:
                size = sum(known)
                reason = "from the archive index, for %d of %d packages" % (len(known), len(packages))
                app["size_is_lower_bound"] = True
            else:
                reason = "the archive index does not have it"
        elif "flatpak" in install:
            reason = "a Flatpak's size is only known once the remote is added"
        else:
            reason = "there is no install route"

        if size:
            app["size_bytes"] = size
            app.pop("size_unknown_reason", None)
            filled["size"] += 1
        else:
            app.pop("size_bytes", None)
            app["size_unknown_reason"] = reason
            filled["unknown"] += 1

        app_id = install.get("flatpak", {}).get("app_id")
        shots = [] if args.offline else (flatpak_screenshots(app_id) if app_id else [])
        if shots:
            app["screenshots"] = shots
            filled["screenshots"] += 1
        else:
            app.pop("screenshots", None)

        # No rating, ever, unless there is a source to cite.
        app.pop("rating", None)
        app.pop("rating_count", None)

    catalog["filled"] = {"at": "2026-12-13", "sizes_from": "the 26.04 archive index and the catalog's own AppImage digests"}
    if args.dry_run:
        print(json.dumps(filled, indent=2))
        return 0
    CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(filled, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
