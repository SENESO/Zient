"""No Linux in the user's face.

The bar is a feeling: polished like macOS, familiar like Windows. A feeling is
hard to test, but the things that break it are not. This scans every string a
person can read against the words that give the base away, and fails on a hit,
so the rule cannot rot quietly.

Scoped to what a person reads: the message catalogues, the desktop entries, and
the store's own text. A command's help output is for someone who asked for a
terminal, and is not in scope.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCALE = ROOT / "locale/ar/LC_MESSAGES"
DESKTOP = ROOT / "mkosi.extra/usr/share/applications"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"

# Words that make a person feel they are using a system that is not theirs.
FORBIDDEN = [
    "sudo", "root", "permission denied", "dconf", "gsettings", "traceback",
    "exit code", "errno", "/etc/", "/usr/lib", "systemd", "polkit",
    "apt install", "flatpak run", "gnome-shell", "gnome extension", "gnome-shell extension",
    "command not found", "no such file",
]

# Our own command names are the one exception: someone who opens a terminal is
# being pointed at our tools on purpose, not at the plumbing underneath.
ALLOWED = ["zient-store", "zient-backup", "zient-shot", "zient-phone", "zient-update",
           "zient-preview", "zient-notes", "zient-launcher", "zient-keys", "zient-hwd",
           "zient-wine", "zient-files", "zient-print", "zient-wallpaper", "zient-persona"]


def msgids():
    import importlib.util
    spec = importlib.util.spec_from_file_location("po2mo", ROOT / "tools/po2mo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    found = []
    for path in sorted(LOCALE.glob("*.po")):
        for msgid in module.parse_po(path.read_text(encoding="utf-8")):
            if msgid:
                found.append((path.stem, msgid))
    return found


# Another company's product names, in a product that is ours. Zient is not a
# Mac and does not run macOS, so the words must not appear where a person reads
# them - and "Mac" is Apple's trademark, which makes it a legal problem on top of
# a wrong one. Comments and design notes are not in scope: they compare against
# the reference on purpose, and nobody reads them on screen.
BRANDS = [r"\bMac\b", r"\bmacOS\b", r"\bMacOS\b", r"\bApple\b", r"\bSpotlight\b"]

THEMES = ROOT / "mkosi.extra/usr/share/themes"
EXTENSIONS = ROOT / "mkosi.extra/usr/share/gnome-shell/extensions"


def readable_strings():
    """Every string a person can read on this system, with where it came from."""
    found = []
    for path in sorted(DESKTOP.glob("*.desktop")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("Name=", "Comment=", "Keywords=", "GenericName=")):
                found.append((path.name, line.split("=", 1)[1]))
    for path in sorted(THEMES.glob("*/index.theme")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(("Name=", "Comment=")):
                found.append((str(path.relative_to(ROOT)), line.split("=", 1)[1]))
    for path in sorted(EXTENSIONS.glob("*/metadata.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for field in ("name", "description"):
            if isinstance(data.get(field), str):
                found.append((str(path.relative_to(ROOT)), data[field]))
    import importlib.util
    spec = importlib.util.spec_from_file_location("po2mo", ROOT / "tools/po2mo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for path in sorted(LOCALE.glob("*.po")):
        for msgid, msgstr in module.parse_po(path.read_text(encoding="utf-8")).items():
            if msgid:
                found.append((path.stem, msgid))
            if msgstr:
                found.append((path.stem, msgstr))
    return found


class OtherPeoplesNames(unittest.TestCase):
    def test_nothing_a_person_reads_names_another_companys_product(self):
        for where, text in readable_strings():
            for brand in BRANDS:
                self.assertIsNone(
                    re.search(brand, text, re.IGNORECASE),
                    "%s says %r: %r" % (where, brand, text))

    def test_the_scan_reaches_the_strings_that_were_wrong(self):
        # The four that a sweep found, so the scan cannot quietly stop looking at
        # the files they live in.
        seen = [where for where, _text in readable_strings()]
        self.assertIn("mkosi.extra/usr/share/themes/MacTahoe-Dark/index.theme", seen)
        self.assertIn(
            "mkosi.extra/usr/share/gnome-shell/extensions/zient-dock@zient/metadata.json", seen)


class Words(unittest.TestCase):
    def check(self, where, text):
        cleaned = text.lower()
        for name in ALLOWED:
            cleaned = cleaned.replace(name, "")
        for word in FORBIDDEN:
            self.assertNotIn(word, cleaned, "%s says %r: %r" % (where, word, text))

    def test_no_catalogue_string_says_it(self):
        for domain, msgid in msgids():
            self.check(domain, msgid)

    def test_no_desktop_entry_says_it(self):
        for path in sorted(DESKTOP.glob("*.desktop")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith(("Name=", "Comment=", "Keywords=", "GenericName=")):
                    self.check(path.name, line.split("=", 1)[1])

    def test_no_store_entry_says_it(self):
        catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
        for app in catalog["apps"]:
            for field in ("name", "summary"):
                self.check(app["id"], app.get(field, ""))
            for gap in app.get("compat", {}).get("gaps", []):
                self.check(app["id"], gap)

    def test_the_rule_list_exists_and_is_kept(self):
        doc = (ROOT / "docs/no-linux.md").read_text(encoding="utf-8")
        for word in ("sudo", "root", "dconf", "gsettings", "terminal"):
            self.assertIn(word, doc)


if __name__ == "__main__":
    unittest.main()
