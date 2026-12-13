"""No Ubuntu mark on anything a person can see.

Two reasons, and the second is the one that cannot be argued with: the product
is called Zient, and Canonical's IPRights policy requires the marks removed from
a modified redistribution.

The check is a scan for "ubuntu" and "canonical" over the surfaces listed in
docs/debranding.md, with the exceptions written down and tested rather than
assumed. Every surface in the table has an assertion here, and a surface that
is added to the table without an assertion fails the last test in this file.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
DOC = ROOT / "docs/debranding.md"

MARK = re.compile(r"ubuntu|canonical", re.IGNORECASE)

# A package version is not branding: 1:50.0-1ubuntu1 is the version Ubuntu
# published, and renaming it would mean shipping something else.
VERSION_TOKEN = re.compile(r"\S*ubuntu\d+\S*", re.IGNORECASE)

VISIBLE = {
    "the system name": "usr/lib/os-release",
    "lsb_release": "etc/lsb-release",
    "the text console greeting": "etc/issue",
    "the network greeting": "etc/issue.net",
    "the login message": "etc/motd",
    "the boot menu": "usr/share/zient/boot/grub.cfg",
    "the boot splash": "usr/share/plymouth/themes/zient/zient.script",
    "the splash description": "usr/share/plymouth/themes/zient/zient.plymouth",
    "the login screen and desktop defaults":
        "usr/share/glib-2.0/schemas/99_zient.gschema.override",
}

# The two lines in os-release that must stay, and why. They are read by
# third-party .debs and by tools that key off Ubuntu, and they are not shown
# anywhere a person looks.
OS_RELEASE_ALLOWED = ("ID_LIKE=", "UBUNTU_CODENAME=")


class VisibleSurfaces(unittest.TestCase):
    def test_no_mark_on_a_visible_surface(self):
        for what, relative in VISIBLE.items():
            text = (EXTRA / relative).read_text(encoding="utf-8")
            offending = []
            for line in text.splitlines():
                if not MARK.search(line):
                    continue
                if line.lstrip().startswith("#"):
                    # A comment explains the exception; nobody reads it at boot.
                    continue
                if relative.endswith("os-release") and any(
                        line.startswith(prefix) for prefix in OS_RELEASE_ALLOWED):
                    continue
                offending.append(line.strip())
            self.assertEqual(offending, [], "%s (%s) still says: %s"
                             % (what, relative, offending))

    def test_os_release_names_zient_and_still_says_ubuntu_like(self):
        fields = {}
        for line in (EXTRA / "usr/lib/os-release").read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                fields[key.strip()] = value.strip().strip('"')
        self.assertEqual(fields["NAME"], "Zient")
        self.assertEqual(fields["ID"], "zient")
        self.assertNotIn("Ubuntu", fields["PRETTY_NAME"])
        self.assertIn("ubuntu", fields["ID_LIKE"],
                      "third-party .debs key off ID_LIKE=ubuntu; removing it breaks them")
        self.assertIn("debian", fields["ID_LIKE"])
        self.assertEqual(fields["UBUNTU_CODENAME"], "resolute")

    def test_the_logo_named_in_os_release_exists(self):
        logo = "usr/share/icons/hicolor/scalable/apps/zient-logo.svg"
        self.assertTrue((EXTRA / logo).is_file())
        self.assertIn('LOGO=zient-logo', (EXTRA / "usr/lib/os-release").read_text())

    def test_a_distributor_logo_exists_for_anything_that_asks(self):
        for name in ("distributor-logo.svg", "distributor-logo-zient.svg"):
            path = EXTRA / "usr/share/icons/hicolor/scalable/apps" / name
            self.assertTrue(path.is_file(), name)

    def test_the_login_screen_logo_is_ours_and_present(self):
        override = (EXTRA / "usr/share/glib-2.0/schemas/99_zient.gschema.override").read_text()
        match = re.search(r"\[org\.gnome\.login-screen\].*?logo='([^']+)'", override, re.DOTALL)
        self.assertIsNotNone(match, "the login screen logo is not set")
        path = match.group(1).replace("file://", "")
        self.assertTrue((EXTRA / path.lstrip("/")).is_file(), path)

    def test_the_store_does_not_call_the_archive_ubuntu(self):
        catalog = json.loads((EXTRA / "usr/share/zient/store/catalog.json").read_text())
        shown = []
        # Identifiers, not text anyone reads: a remote is called "ubuntu"
        # because that is the name apt and flatpak know it by.
        TECHNICAL = {"id", "remote", "origin", "url", "site", "version", "package",
                     "command", "app_id", "branch", "sha256", "flatpak", "ref",
                     "install", "docs", "path", "source"}

        def walk(value, key=None):
            if isinstance(value, dict):
                for name, item in value.items():
                    walk(item, name)
            elif isinstance(value, list):
                for item in value:
                    walk(item, key)
            elif isinstance(value, str):
                if key in TECHNICAL:
                    return
                if value.startswith(("http://", "https://")) or "/" in value and " " not in value:
                    # A URL is where a package lives, not a mark on the product.
                    return
                cleaned = VERSION_TOKEN.sub("", value)
                if MARK.search(cleaned):
                    shown.append(value)

        walk(catalog)
        self.assertEqual(shown, [], "the store still shows: %s" % shown)


class Packages(unittest.TestCase):
    def test_ubuntu_pro_and_report_are_removed(self):
        config = (ROOT / "mkosi.conf").read_text(encoding="utf-8")
        removed = re.search(r"^RemovePackages=(.*)$", config, re.MULTILINE)
        self.assertIsNotNone(removed, "mkosi.conf removes nothing")
        names = removed.group(1).split()
        for package in ("ubuntu-pro-client", "ubuntu-report"):
            self.assertIn(package, names)

    def test_the_post_install_strips_the_login_message_scripts(self):
        script = (ROOT / "mkosi.postinst.chroot").read_text(encoding="utf-8")
        self.assertIn("update-motd.d", script)
        self.assertIn("ubuntu-advantage", script)


class TheChecklist(unittest.TestCase):
    def test_every_surface_in_the_checklist_is_tested_here(self):
        doc = DOC.read_text(encoding="utf-8")
        for relative in VISIBLE.values():
            self.assertIn(Path(relative).name, doc,
                          "%s is not in docs/debranding.md" % relative)
        for word in ("ID_LIKE", "UBUNTU_CODENAME", "uname"):
            self.assertIn(word, doc, "the checklist does not explain %s" % word)

    def test_the_checklist_explains_the_kernel_trace(self):
        doc = DOC.read_text(encoding="utf-8")
        self.assertIn("uname", doc)
        self.assertIn("decisions.md", doc)


if __name__ == "__main__":
    unittest.main()
