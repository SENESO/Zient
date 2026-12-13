#!/usr/bin/env python3
"""Keep the vendored shell extensions honest against the versions we pinned.

We ship other people's JavaScript inside the image, so two things have to stay
true: the bytes are the bytes we pinned, and anything we changed is visible
rather than folklore. `check` answers the first from the manifest in the repo
(no network). `verify-pin` answers both by downloading the pinned release again
and diffing it against the tree we ship.

  tools/extension-vendor.py check              # installed tree vs manifest
  tools/extension-vendor.py verify-pin UUID    # download the pin, hash it, diff

Exit status is 0 when clean, 1 when something drifted.
"""

import hashlib
import io
import json
import pathlib
import sys
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
EXT_ROOT = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions"
PIN_DIR = ROOT / "extensions"


def pins():
    out = {}
    for path in sorted(PIN_DIR.glob("*.pin.json")):
        pin = json.loads(path.read_text(encoding="utf-8"))
        out[pin["uuid"]] = pin
    return out


def installed(uuid):
    return EXT_ROOT / uuid


def digest_tree(base):
    out = {}
    for path in sorted(base.rglob("*")):
        if path.is_file():
            out[path.relative_to(base).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def read_manifest(pin):
    text = (ROOT / pin["manifest"]).read_text(encoding="utf-8")
    out = {}
    for line in text.splitlines():
        if line.strip():
            sha, rel = line.split("  ", 1)
            out[rel] = sha
    return out


def diff(expected, actual):
    added = sorted(set(actual) - set(expected))
    removed = sorted(set(expected) - set(actual))
    changed = sorted(k for k in set(expected) & set(actual) if expected[k] != actual[k])
    return added, removed, changed


def report(uuid, expected, actual, label):
    added, removed, changed = diff(expected, actual)
    if not (added or removed or changed):
        print(f"{uuid}: {label} matches ({len(actual)} files)")
        return 0
    print(f"{uuid}: {label} drifted")
    for kind, items in (("added", added), ("removed", removed), ("changed", changed)):
        for item in items:
            print(f"  {kind}: {item}")
    return 1


def cmd_check():
    status = 0
    for uuid, pin in pins().items():
        tree = installed(uuid)
        if not tree.is_dir():
            print(f"{uuid}: not installed at {tree.relative_to(ROOT)}")
            status = 1
            continue
        status |= report(uuid, read_manifest(pin), digest_tree(tree), f"manifest {pin['version']}")
    return status


def cmd_verify_pin(uuid):
    pin = pins()[uuid]
    print(f"downloading {pin['url']}")
    with urllib.request.urlopen(pin["url"], timeout=120) as response:
        blob = response.read()
    got = hashlib.sha256(blob).hexdigest()
    if got != pin["sha256"] or len(blob) != pin["bytes"]:
        print(f"{uuid}: upstream bytes changed\n  pinned {pin['sha256']} ({pin['bytes']} bytes)\n  got    {got} ({len(blob)} bytes)")
        return 1
    print(f"{uuid}: {pin['version']} sha256 {got} matches the pin")
    upstream = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as zf:
        for info in zf.infolist():
            if not info.is_dir():
                upstream[info.filename] = hashlib.sha256(zf.read(info)).hexdigest()
    return report(uuid, upstream, digest_tree(installed(uuid)), "installed tree")


def main(argv):
    if len(argv) < 2 or argv[1] not in ("check", "verify-pin"):
        print(__doc__)
        return 2
    if argv[1] == "check":
        return cmd_check()
    if len(argv) != 3:
        print("verify-pin takes one uuid", file=sys.stderr)
        return 2
    return cmd_verify_pin(argv[2])


if __name__ == "__main__":
    sys.exit(main(sys.argv))
