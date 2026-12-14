"""Tests for the translation layer.

The rule these enforce: every string that goes through gettext has an Arabic
translation, no catalogue carries a string the code no longer uses, and a
missing catalogue falls back to English instead of to empty output.
"""

import ast
import importlib.machinery
import importlib.util
import gettext
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCALE = ROOT / "mkosi.extra/usr/share/locale"
SOURCES = {
    "zient-hwd": [ROOT / "mkosi.extra/usr/lib/zient/hwd/zient-hwd"],
    "zient-firstboot": [ROOT / "mkosi.extra/usr/lib/zient/firstboot/zient-firstboot"],
    "zient-wine": [ROOT / "mkosi.extra/usr/lib/zient/wine/zient-wine"],
    "zient-files": [
        ROOT / "mkosi.extra/usr/lib/zient/files/zientfiles.py",
        ROOT / "mkosi.extra/usr/lib/zient/files/zient-files",
        ROOT / "mkosi.extra/usr/lib/zient/files/zient-files-gui",
    ],
    "zient-firstrun": [
        ROOT / "mkosi.extra/usr/lib/zient/firstrun/zientfirstrun.py",
        ROOT / "mkosi.extra/usr/lib/zient/firstrun/zient-firstrun",
    ],
    "zient-phone": [
        ROOT / "mkosi.extra/usr/lib/zient/phone/zientphone.py",
        ROOT / "mkosi.extra/usr/lib/zient/phone/zient-phone",
    ],
    "zient-shot": [
        ROOT / "mkosi.extra/usr/lib/zient/shot/zientshot.py",
        ROOT / "mkosi.extra/usr/lib/zient/shot/zient-shot",
    ],
    "zient-backup": [
        ROOT / "mkosi.extra/usr/lib/zient/backup/zientbackup.py",
        ROOT / "mkosi.extra/usr/lib/zient/backup/zient-backup",
        ROOT / "mkosi.extra/usr/lib/zient/backup/window.py",
    ],
    "zient-notes": [
        ROOT / "mkosi.extra/usr/lib/zient/notes/zientnotes.py",
        ROOT / "mkosi.extra/usr/lib/zient/notes/zient-notes",
        ROOT / "mkosi.extra/usr/lib/zient/notes/window.py",
    ],
    "zient-launcher": [
        ROOT / "mkosi.extra/usr/lib/zient/launcher/zientlauncher.py",
        ROOT / "mkosi.extra/usr/lib/zient/launcher/zient-launcher",
        ROOT / "mkosi.extra/usr/lib/zient/launcher/window.py",
    ],
    "zient-keys": [
        ROOT / "mkosi.extra/usr/lib/zient/keys/zientkeys.py",
        ROOT / "mkosi.extra/usr/lib/zient/keys/zient-keys",
    ],
    "zient-preview": [
        ROOT / "mkosi.extra/usr/lib/zient/preview/zientpreview.py",
        ROOT / "mkosi.extra/usr/lib/zient/preview/zient-preview",
        ROOT / "mkosi.extra/usr/lib/zient/preview/window.py",
    ],
    "zient-store": [
        ROOT / "mkosi.extra/usr/lib/zient/store/zientstore.py",
        ROOT / "mkosi.extra/usr/lib/zient/store/zientqueue.py",
        ROOT / "mkosi.extra/usr/lib/zient/store/zient-store",
        ROOT / "mkosi.extra/usr/lib/zient/store/storeview.py",
        ROOT / "mkosi.extra/usr/lib/zient/store/storewindow.py",
    ],
    "zient-update": [
        ROOT / "mkosi.extra/usr/lib/zient/update/zientsnapshot.py",
        ROOT / "mkosi.extra/usr/lib/zient/update/zientupdate.py",
        ROOT / "mkosi.extra/usr/lib/zient/update/zient-snapshot",
        ROOT / "mkosi.extra/usr/lib/zient/update/zient-rollback",
        ROOT / "mkosi.extra/usr/lib/zient/update/zient-update",
        ROOT / "mkosi.extra/usr/lib/zient/update/zient-update-gui",
        ROOT / "mkosi.extra/usr/lib/zient/update/zient-repo-enable",
    ],
}
PLACEHOLDER = re.compile(r"%(?:\([a-z_]+\))?[sdr]")
ARABIC = re.compile(r"[\u0600-\u06FF]")

# Files where Arabic is data rather than text a person reads. Each one needs a
# reason, because the reason is the thing that stops the next Arabic string
# from being written straight into the code with no English original.
ARABIC_IS_DATA = {
    "usr/lib/zient/text/zienttext.py": "the folding table that makes Arabic search work",
    "usr/lib/zient/launcher/zientlauncher.py": "the words a calculator accepts as 'in'",
    "usr/lib/zient/firstrun/zientfirstrun.py": "the name of Arabic, written in Arabic",
    "usr/lib/zient/store/zientstore.py": "a docstring example of a search term",
}


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


po2mo = load_module("po2mo", ROOT / "tools/po2mo.py")


def msgids(domain):
    """Extracted with ast, not a regex: a msgid split over two string literals
    is one string at runtime, and a regex misses exactly those."""
    import ast

    found = set()
    for path in SOURCES[domain]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and (
                    (isinstance(node.func, ast.Name) and node.func.id == "_")
                    or (isinstance(node.func, ast.Attribute) and node.func.attr == "_")
                )
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                found.add(node.args[0].value)
    return found


class EnglishFirst(unittest.TestCase):
    """The other direction of the same bug.

    English is the source language: every string a person reads starts as
    English, goes through gettext, and has an Arabic translation beside it. An
    Arabic string written straight into the code has no English original, so an
    English session would show Arabic, and no catalogue would ever tell anyone.
    """

    def test_no_msgid_contains_arabic(self):
        for domain, paths in SOURCES.items():
            for path in paths:
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call) or not node.args:
                        continue
                    called = (isinstance(node.func, ast.Name) and node.func.id == "_") or (
                        isinstance(node.func, ast.Attribute) and node.func.attr == "_")
                    argument = node.args[0]
                    if not called or not isinstance(argument, ast.Constant):
                        continue
                    if isinstance(argument.value, str) and ARABIC.search(argument.value):
                        self.fail("%s: %r is an Arabic msgid; the English original is missing"
                                  % (path.name, argument.value))

    def test_arabic_in_the_code_is_data_not_text(self):
        base = ROOT / "mkosi.extra"
        found = {}
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix not in ("", ".py"):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            if ARABIC.search(text):
                found[str(path.relative_to(base))] = True
        unexplained = sorted(set(found) - set(ARABIC_IS_DATA))
        self.assertEqual(unexplained, [],
                         "Arabic appears in code with no English original and no reason: %s"
                         % unexplained)
        stale = sorted(set(ARABIC_IS_DATA) - set(found))
        self.assertEqual(stale, [], "these files no longer carry Arabic: %s" % stale)


class Catalogues(unittest.TestCase):
    def test_every_source_string_has_a_translation(self):
        for domain in SOURCES:
            po = ROOT / "locale/ar/LC_MESSAGES" / f"{domain}.po"
            self.assertTrue(po.exists(), f"missing {po}")
            entries = po2mo.parse_po(po.read_text(encoding="utf-8"))
            missing = sorted(msgids(domain) - set(entries))
            self.assertEqual(missing, [], f"{domain}: untranslated {missing}")

    def test_no_stale_entries(self):
        for domain in SOURCES:
            entries = po2mo.parse_po(
                (ROOT / "locale/ar/LC_MESSAGES" / f"{domain}.po").read_text(encoding="utf-8")
            )
            stale = sorted(set(entries) - msgids(domain) - {""})
            self.assertEqual(stale, [], f"{domain}: catalogue has strings the code dropped: {stale}")

    def test_no_empty_translations(self):
        for domain in SOURCES:
            entries = po2mo.parse_po(
                (ROOT / "locale/ar/LC_MESSAGES" / f"{domain}.po").read_text(encoding="utf-8")
            )
            for msgid, msgstr in entries.items():
                if msgid == "":
                    continue
                self.assertTrue(msgstr.strip(), f"{domain}: empty translation for {msgid!r}")

    def test_placeholders_match(self):
        """A translation that drops %s breaks the program at runtime."""
        for domain in SOURCES:
            entries = po2mo.parse_po(
                (ROOT / "locale/ar/LC_MESSAGES" / f"{domain}.po").read_text(encoding="utf-8")
            )
            for msgid, msgstr in entries.items():
                if msgid == "":
                    continue
                self.assertEqual(
                    sorted(PLACEHOLDER.findall(msgid)),
                    sorted(PLACEHOLDER.findall(msgstr)),
                    f"{domain}: placeholder mismatch in {msgid!r}",
                )

    def _sample(self, domain):
        """A msgid and its translation, from this domain's own catalogue.

        Picked as the first entry whose translation actually differs, because
        some msgids are legitimately identical in both languages (a bare
        placeholder, a technical term kept as it is).
        """
        entries = po2mo.parse_po(
            (ROOT / "locale/ar/LC_MESSAGES" / f"{domain}.po").read_text(encoding="utf-8")
        )
        for msgid, msgstr in entries.items():
            if msgid and msgstr != msgid:
                return msgid, msgstr
        return None, None

    def test_mo_files_exist_and_load(self):
        for domain in SOURCES:
            mo = LOCALE / "ar/LC_MESSAGES" / f"{domain}.mo"
            self.assertTrue(mo.exists(), f"missing {mo}; run `make messages`")
            translation = gettext.translation(domain, localedir=str(LOCALE), languages=["ar"])
            msgid, msgstr = self._sample(domain)
            self.assertIsNotNone(msgid, f"{domain}: every translation is identical to its source")
            self.assertEqual(translation.gettext(msgid), msgstr)

    def test_unknown_language_falls_back_to_english(self):
        for domain in SOURCES:
            translation = gettext.translation(domain, localedir=str(LOCALE), languages=["xx"], fallback=True)
            msgid, _msgstr = self._sample(domain)
            self.assertEqual(translation.gettext(msgid), msgid)

    def test_technical_strings_are_not_translated(self):
        """Commands and paths must survive translation untouched."""
        entries = po2mo.parse_po(
            (ROOT / "locale/ar/LC_MESSAGES/zient-wine.po").read_text(encoding="utf-8")
        )
        for msgid in ("--allow-unverified", "--installer", "--wine"):
            for key, value in entries.items():
                if msgid in key:
                    self.assertIn(msgid, value, f"{msgid} disappeared in translation of {key!r}")

    def test_calamares_translation_is_valid_xml(self):
        import xml.dom.minidom

        path = ROOT / "installer/calamares/usr/share/calamares/branding/zient/lang/ar.ts"
        xml.dom.minidom.parse(str(path))


class FirefoxPackage(unittest.TestCase):
    def test_repo_key_and_pin_exist_in_both_trees(self):
        for base in ("mkosi.extra", "mkosi.sandbox"):
            root = ROOT / base / "etc/apt"
            self.assertTrue((root / "sources.list.d/mozilla.list").exists(), base)
            self.assertTrue((root / "preferences.d/mozilla.pref").exists(), base)
            key = root / "keyrings/packages.mozilla.org.asc"
            self.assertTrue(key.exists(), base)
            self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", key.read_text())

    def test_pin_blocks_the_snap_transitional(self):
        text = (ROOT / "mkosi.extra/etc/apt/preferences.d/mozilla.pref").read_text()
        self.assertIn('Pin: origin "packages.mozilla.org"', text)
        self.assertIn("Pin-Priority: 1000", text)
        self.assertIn("Pin-Priority: -1", text)
        self.assertIn("firefox", text)

    def test_firefox_is_requested_and_snapd_is_not(self):
        desktop = (ROOT / "mkosi.conf.d/20-packages-desktop.conf").read_text()
        self.assertIn("\n    firefox\n", desktop)
        for path in (ROOT / "mkosi.conf.d").glob("*.conf"):
            names = [line.strip() for line in path.read_text().splitlines() if line.startswith("    ")]
            self.assertNotIn("snapd", names, f"snapd crept into {path.name}")


if __name__ == "__main__":
    unittest.main()
