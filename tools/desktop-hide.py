#!/usr/bin/env python3
"""Hide desktop entries that are not applications, by appending NoDisplay=true.

The app grid shows every entry in /usr/share/applications. A command-line tool
whose package ships a desktop entry gets a tile, and a tile is a claim that there
is an application behind it. This hides the ones that are not applications
without rewriting the package's file: the entry keeps its Name, Exec and
Categories, and only gains the line that keeps it out of the grid.

Idempotent: an entry that already says NoDisplay=true is left alone and said so.

Arguments: none are needed inside the image. The tool works on absolute paths -
/usr/share/applications/<id>.desktop - exactly as the masker does, because that
is where the entries are when the build runs it. --root exists only so a test can
point it at a directory tree instead of the machine's own root, and it defaults
to / ; passing --root "$R" inside the image would look for
"$R/usr/share/applications" under a root that is already the image's own.

    tools/desktop-hide.py                 # in the image, absolute paths
    tools/desktop-hide.py --dry-run       # say what it would do
    tools/desktop-hide.py --root /tmp/tree  # a test's tree, not a build
"""
import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
LIST = HERE / "hide-desktop-entries.txt"
LINE = re.compile(r"(?m)^NoDisplay\s*=\s*(\S*)")


def wanted(path):
    """The entries to hide, in file order, with the reason beside each."""
    entries = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        name, _, reason = raw.partition("\t")
        entries.append((name.strip(), reason.strip()))
    return entries


def hide(entry_path, dry_run=False):
    """Append NoDisplay=true. Returns 'hidden', 'already' or 'no-such-entry'."""
    if not entry_path.is_file():
        return "no-such-entry"
    text = entry_path.read_text(encoding="utf-8", errors="replace")
    if LINE.search(text):
        # An entry that already says NoDisplay=true is done. One that says
        # NoDisplay=false is a package saying "show me", and this list is a
        # decision that it should not be shown: the line is rewritten rather than
        # appended, because two NoDisplay lines in one file is a file whose
        # meaning depends on which parser reads it. The old value is named in the
        # log, so the override is visible rather than silent.
        value = LINE.search(text).group(1)
        if value == "true":
            return "already"
        if not dry_run:
            entry_path.write_text(LINE.sub("NoDisplay=true", text, count=1), encoding="utf-8")
        return "overridden:" + (value or "empty")
    if not dry_run:
        if not text.endswith("\n"):
            text += "\n"
        entry_path.write_text(text + "NoDisplay=true\n", encoding="utf-8")
    return "hidden"


def main(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="/", help="the image root to work in")
    parser.add_argument("--applications", default="usr/share/applications")
    parser.add_argument("--list", default=str(LIST))
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args(argv)
    directory = pathlib.Path(options.root) / options.applications
    if not directory.is_dir():
        print("ERROR: no applications directory at %s" % directory)
        return 1
    results = {}
    for name, reason in wanted(pathlib.Path(options.list)):
        # A name with a glob in it is expanded against the image, so a rule like
        # "*-panel.desktop" covers every Settings panel the packages ship, present
        # and future, without a list that goes stale the moment one is added.
        if any(character in name for character in "*?["):
            matches = sorted(path.stem for path in directory.glob(name))
            if not matches:
                results.setdefault("no-match", []).append(name)
                print("%-16s %s%s" % ("no-match", name, ("  (%s)" % reason) if reason else ""))
            for stem in matches:
                result = hide(directory / (stem + ".desktop"), options.dry_run)
                results.setdefault(result, []).append(stem)
                print("%-16s %s%s" % (result, stem, ("  (%s)" % reason) if reason else ""))
            continue
        result = hide(directory / (name + ".desktop"), options.dry_run)
        results.setdefault(result, []).append(name)
        print("%-16s %s%s" % (result, name, ("  (%s)" % reason) if reason else ""))
    # The summary names the entries, not only the counts: whoever reads the build
    # log has to be able to see which entries changed without scrolling the list.
    for result in sorted(results):
        print("%s (%d): %s" % (result, len(results[result]), " ".join(results[result])))
    print("%d entries in the list, %d changed" % (
        sum(len(names) for names in results.values()),
        len(results.get("hidden", [])) + len(results.get("overridden:false", []))
        + sum(len(names) for result, names in results.items()
              if result.startswith("overridden") and result != "overridden:false")))
    # A name in the list that is not on the image is not a failure - packages
    # come and go - but it is a line, so a stale list is visible rather than
    # silently doing nothing.
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
