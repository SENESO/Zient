"""Tests for the app store: the catalog, the route choice, the handlers.

The catalog is data, so most of these tests are about the data being true to
itself and about the decisions that read it. The last group runs the real
AppImage and ELF checks from the file handler over the store's own downloads.
"""

import importlib.machinery
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE_DIR = ROOT / "mkosi.extra/usr/lib/zient/store"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
SCHEMA = ROOT / "mkosi.extra/usr/share/zient/store/schema/catalog-1.json"
CLI = STORE_DIR / "zient-store"
FILES_MODULE = ROOT / "mkosi.extra/usr/lib/zient/files/zientfiles.py"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


store = load("zientstore", STORE_DIR / "zientstore.py")
zf = load("zientfiles", FILES_MODULE)


def elf_header(marker=None, machine=62):
    """A real ELF64 header, with an AppImage marker at offset 8 if asked."""
    ident = bytearray(b"\x7fELF\x02\x01\x01\x00" + b"\x00" * 8)
    if marker:
        ident[8:11] = marker
    return bytes(ident) + struct.pack("<HHI", 2, machine, 1) + b"\x00" * 200


class Catalog(unittest.TestCase):
    def setUp(self):
        self.catalog = store.load(CATALOG)
        self.apps = self.catalog["apps"]

    def test_matches_its_schema(self):
        import jsonschema

        jsonschema.Draft202012Validator.check_schema(json.loads(SCHEMA.read_text()))
        jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text())).validate(self.catalog)

    def test_every_app_has_a_unique_id(self):
        ids = [a["id"] for a in self.apps]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 30)

    def test_the_artcraft_lineup_is_complete(self):
        artcraft = [a for a in self.apps if a["origin"] == "artcraft"]
        self.assertEqual(len(artcraft), 17)

    def test_the_apps_moved_out_of_the_image_are_in_the_store(self):
        """The image ships GNOME, Firefox, Wine and the store. The rest is here."""
        ids = {a["id"] for a in self.apps}
        for app_id in ("gnome-calculator", "file-roller", "gnome-tweaks",
                       "gnome-shell-extension-manager", "seahorse", "gnome-text-editor",
                       "gnome-disk-utility", "gnome-system-monitor", "gnome-sushi",
                       "steam", "waydroid"):
            self.assertIn(app_id, ids)

    def test_steam_carries_its_own_gaming_stack(self):
        steam = store.find(self.catalog, "steam")
        self.assertEqual(steam["install"]["flatpak"]["app_id"], "com.valvesoftware.Steam")
        self.assertEqual(steam["install"]["flatpak"]["remote"], "flathub")
        self.assertEqual(sorted(steam["install"]["apt"]["packages"]),
                         ["gamemode", "mangohud", "steam-installer"])

    def test_a_blocked_app_says_why_and_offers_nothing(self):
        waydroid = store.find(self.catalog, "waydroid")
        self.assertEqual(waydroid["install"], {})
        self.assertIn("releases newer than this one", waydroid["blocked"])

    def test_every_app_is_installable_or_blocked_with_a_reason(self):
        for app in self.apps:
            if app.get("blocked"):
                self.assertEqual(app["install"], {}, app["id"])
            else:
                self.assertTrue(app["install"], app["id"])

    def test_every_app_says_what_it_is_and_what_it_is_not(self):
        for app in self.apps:
            self.assertTrue(app["summary"].strip(), app["id"])
            self.assertTrue(app["compat"]["usable_for"].strip(), app["id"])
            self.assertTrue(app["compat"]["verified"], app["id"])
            self.assertTrue(app["compat"]["not_tested"], app["id"])
            self.assertIn(app["status"], ("early alpha", "in development", "pre-alpha", "stable"))

    def test_no_artcraft_app_is_advertised_as_stable(self):
        """All seventeen are alpha or in development upstream. Say so."""
        artcraft = [a for a in self.apps if a["origin"] == "artcraft"]
        for app in artcraft:
            self.assertNotEqual(app["status"], "stable", app["id"])
        early = [a["id"] for a in artcraft if a["status"] == "early alpha"]
        self.assertEqual(len(early), 5, early)

    def test_versions_and_assets_agree(self):
        for app in [a for a in self.apps if "appimage" in a["install"]]:
            version = app["version"]
            image = app["install"]["appimage"]
            self.assertEqual(image["filename"], f"{app['id']}-{version}-linux-x86_64.AppImage")
            self.assertIn(f"/v{version}/", image["url"])
            self.assertRegex(image["sha256"], r"^[0-9a-f]{64}$")
            self.assertGreater(image["size"], 10_000_000, app["id"])
            deb = app["install"]["deb"]
            self.assertEqual(deb["filename"], f"{app['id']}-{version}-linux-x86_64.deb")

    def test_flatpak_ids_follow_the_upstream_scheme(self):
        for app in [a for a in self.apps if a["origin"] == "artcraft"]:
            flatpak = app["install"]["flatpak"]
            self.assertEqual(flatpak["app_id"], "ai.storyteller." + app["id"])
            self.assertEqual(flatpak["remote"], "artcraft-oci")
            self.assertEqual(flatpak["branch"], "stable")

    def test_the_source_is_the_signed_oci_remote(self):
        source = self.catalog["sources"]["artcraft-oci"]
        self.assertEqual(source["url"], "oci+https://getartcraft.com")
        self.assertEqual(source["descriptor"], "https://getartcraft.com/artcraft-oci.flatpakrepo")
        self.assertEqual(source["signing_key_fingerprint"], "2B76741B414AAD6CD33E631213A005C0B9D7C3ED")
        self.assertTrue(source["runtime_repo"]["url"].startswith("https://dl.flathub.org/"))

    def test_handlers_name_apps_that_exist(self):
        ids = {a["id"] for a in self.apps}
        covered = []
        for entry in self.catalog["handlers"]:
            self.assertIn(entry["app"], ids)
            covered.extend(entry["mime"])
        for mime in ("image/png", "image/jpeg", "image/svg+xml", "application/pdf"):
            self.assertIn(mime, covered)


class Routes(unittest.TestCase):
    def setUp(self):
        self.catalog = store.load(CATALOG)
        self.app = store.find(self.catalog, "photocraft")

    def test_flatpak_first_when_flatpak_is_there(self):
        route, reason = store.route(self.catalog, self.app, have={"flatpak": True, "apt": True})
        self.assertEqual(route, "flatpak")
        self.assertIn("flatpak", reason)

    def test_appimage_when_flatpak_is_missing(self):
        route, reason = store.route(self.catalog, self.app, have={"flatpak": False, "apt": True})
        self.assertEqual(route, "appimage")
        self.assertIn("flatpak", reason)

    def test_a_flathub_app_falls_back_to_apt_when_flatpak_is_missing(self):
        steam = store.find(self.catalog, "steam")
        route, reason = store.route(self.catalog, steam, have={"flatpak": False, "apt": True})
        self.assertEqual(route, "apt")
        self.assertIn("with the system", reason)

    def test_a_utility_with_no_flatpak_build_uses_apt(self):
        calc = store.find(self.catalog, "gnome-calculator")
        route, _ = store.route(self.catalog, calc, have={"flatpak": True, "apt": True})
        self.assertEqual(route, "apt")

    def test_a_blocked_app_raises_with_the_reason(self):
        waydroid = store.find(self.catalog, "waydroid")
        with self.assertRaises(store.Blocked) as caught:
            store.route(self.catalog, waydroid, have={"flatpak": True, "apt": True})
        self.assertIn("releases newer than this one", str(caught.exception))

    def test_an_asked_for_route_is_used(self):
        route, _ = store.route(self.catalog, self.app, prefer="deb", have={"flatpak": True})
        self.assertEqual(route, "deb")

    def test_an_unknown_route_is_refused(self):
        with self.assertRaises(ValueError):
            store.route(self.catalog, self.app, prefer="snap")

    def test_flatpak_commands_add_the_remote_then_the_runtime_then_install(self):
        commands = store.flatpak_commands(self.catalog, self.app)
        self.assertEqual([c[1] for c in commands], ["remote-add", "remote-add", "install"])
        self.assertIn("https://getartcraft.com/artcraft-oci.flatpakrepo", commands[0])
        self.assertIn("flathub", commands[1])
        self.assertEqual(commands[2][-1], "ai.storyteller.photocraft")
        for command in commands:
            self.assertIn("--user", command)

    def test_apt_commands_ask_for_authorisation(self):
        calc = store.find(self.catalog, "gnome-calculator")
        commands = store.apt_commands(calc)
        self.assertEqual(commands, [["pkexec", "apt-get", "install", "--yes", "gnome-calculator"]])

    def test_a_flathub_app_adds_flathub_once(self):
        steam = store.find(self.catalog, "steam")
        commands = store.flatpak_commands(self.catalog, steam)
        remotes = [c for c in commands if c[1] == "remote-add"]
        self.assertEqual(len(remotes), 1)
        self.assertIn("flathub", remotes[0])
        self.assertEqual(commands[-1][-1], "com.valvesoftware.Steam")

    def test_appimage_plan_names_the_published_file_and_hash(self):
        plan = store.appimage_plan(self.app, "/tmp/zient-test-store")
        self.assertTrue(plan["path"].endswith("photocraft-0.24.6-linux-x86_64.AppImage"))
        self.assertEqual(len(plan["sha256"]), 64)
        self.assertIn("curl", plan["commands"][0])


class Lookup(unittest.TestCase):
    def setUp(self):
        self.catalog = store.load(CATALOG)

    def test_exact_id(self):
        self.assertEqual(store.find(self.catalog, "pdfcraft")["name"], "PdfCraft")

    def test_name_with_any_case(self):
        self.assertEqual(store.find(self.catalog, "PhotoCraft")["id"], "photocraft")

    def test_unique_substring(self):
        self.assertEqual(store.find(self.catalog, "vector")["id"], "vectorcraft")

    def test_ambiguous_substring_is_refused_not_guessed(self):
        with self.assertRaises(LookupError):
            store.find(self.catalog, "craft")

    def test_missing_app_is_none(self):
        self.assertIsNone(store.find(self.catalog, "aftereffects"))

    def test_search_finds_by_category(self):
        hits = {a["id"] for a in store.search(self.catalog, "spreadsheet")}
        self.assertEqual(hits, {"gridcraft"})


class Handlers(unittest.TestCase):
    def setUp(self):
        self.catalog = store.load(CATALOG)

    def test_nothing_is_claimed_for_an_app_that_is_not_installed(self):
        self.assertEqual(store.handler_plan(self.catalog, set()), [])

    def test_images_svg_and_pdf_go_to_the_artcraft_apps(self):
        plan = store.handler_plan(self.catalog, {"photocraft", "vectorcraft", "pdfcraft"})
        mapping = {mime: desktop for mime, desktop, _app in plan}
        self.assertEqual(mapping["image/png"], "ai.storyteller.photocraft.desktop")
        self.assertEqual(mapping["image/svg+xml"], "ai.storyteller.vectorcraft.desktop")
        self.assertEqual(mapping["application/pdf"], "ai.storyteller.pdfcraft.desktop")

    def test_only_the_installed_app_gets_a_default(self):
        plan = store.handler_plan(self.catalog, {"pdfcraft"})
        self.assertEqual({app for _m, _d, app in plan}, {"pdfcraft"})

    def test_commands_are_xdg_mime_defaults(self):
        plan = store.handler_plan(self.catalog, {"pdfcraft"})
        commands = store.handler_commands(plan)
        self.assertEqual(commands, [["xdg-mime", "default", "ai.storyteller.pdfcraft.desktop",
                                    "application/pdf"]])


class Checksums(unittest.TestCase):
    def test_a_matching_file_verifies(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"zient" * 1000)
            path = fh.name
        try:
            digest = store.sha256_of(path)
            self.assertTrue(store.verify(path, digest))
            self.assertTrue(store.verify(path, digest.upper()))
        finally:
            os.unlink(path)

    def test_a_changed_file_does_not_verify(self):
        with tempfile.NamedTemporaryFile(delete=False) as fh:
            fh.write(b"zient")
            path = fh.name
        try:
            self.assertFalse(store.verify(path, "0" * 64))
        finally:
            os.unlink(path)

    def test_a_missing_file_does_not_verify(self):
        self.assertFalse(store.verify("/nonexistent/appimage", "0" * 64))


class ThroughTheFileHandler(unittest.TestCase):
    """The store's downloads go through the same checks a double-click does."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def write(self, name, data):
        path = Path(self.dir) / name
        path.write_bytes(data)
        return path

    def test_a_real_appimage_layout_is_accepted(self):
        path = self.write("anicraft.AppImage", elf_header(b"AI\x02"))
        result = zf.inspect_appimage(path)
        self.assertEqual(result["kind"], "appimage")
        self.assertEqual(result["blocking"], [])

    def test_an_appimage_without_the_marker_is_flagged(self):
        path = self.write("plain.AppImage", elf_header())
        result = zf.inspect_appimage(path)
        self.assertEqual(result["kind"], "appimage")
        self.assertTrue(result["blocking"])
        self.assertIn("AppImage", result["blocking"][0])

    def test_a_file_that_is_not_elf_is_refused(self):
        path = self.write("notelf.AppImage", b"#!/bin/sh\necho hi\n")
        result = zf.inspect_appimage(path)
        self.assertTrue(result["blocking"])

    def test_the_wrong_architecture_is_flagged(self):
        path = self.write("arm.AppImage", elf_header(b"AI\x02", machine=183))
        result = zf.inspect_appimage(path)
        self.assertTrue(any("arm64" in line for line in result["blocking"]))

    def test_the_full_inspector_routes_an_appimage_to_running_it(self):
        path = self.write("anicraft.AppImage", elf_header(b"AI\x02"))
        result = zf.inspect(path)
        self.assertEqual(result["kind"], "appimage")
        self.assertEqual(result["action"]["kind"], "appimage")


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ)
        env["ZIENT_STORE_CATALOG"] = str(CATALOG)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        return subprocess.run([sys.executable, str(CLI), *args],
                              capture_output=True, text=True, env=env)

    def test_list_shows_every_app_and_its_status(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("%d apps" % len(json.loads(CATALOG.read_text())["apps"]), result.stdout)
        self.assertIn("early alpha", result.stdout)

    def test_show_explains_the_gaps(self):
        result = self.run_cli("show", "photocraft")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("not ready", result.stdout)
        self.assertIn("untested", result.stdout)

    def test_unknown_app_exits_nonzero(self):
        result = self.run_cli("show", "illustrator")
        self.assertEqual(result.returncode, 1)
        self.assertIn("unknown app", result.stderr)

    def test_installing_a_blocked_app_exits_three_with_the_reason(self):
        result = self.run_cli("install", "waydroid")
        self.assertEqual(result.returncode, 3)
        self.assertIn("releases newer than this one", result.stderr)

    def test_install_dry_run_for_a_utility_prints_apt(self):
        result = self.run_cli("install", "gnome-calculator", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("pkexec apt-get install --yes gnome-calculator", result.stdout)

    def test_install_dry_run_prints_the_download(self):
        result = self.run_cli("install", "pdfcraft", "--route=appimage", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("curl", result.stdout)
        self.assertIn("pdfcraft-0.23.2-linux-x86_64.AppImage", result.stdout)

    def test_defaults_change_nothing_when_nothing_is_installed(self):
        result = self.run_cli("defaults", "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing was changed", result.stdout)

    def test_defaults_print_the_mime_mapping_for_installed_apps(self):
        result = self.run_cli("defaults", "--dry-run", "--assume", "pdfcraft")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("application/pdf", result.stdout)
        self.assertIn("xdg-mime default ai.storyteller.pdfcraft.desktop", result.stdout)

    def test_arabic_locale_translates_the_output(self):
        env = dict(os.environ)
        env["ZIENT_STORE_CATALOG"] = str(CATALOG)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["LANGUAGE"] = "ar"
        result = subprocess.run([sys.executable, str(CLI), "show", "nosuchapp"],
                                capture_output=True, text=True, env=env)
        self.assertNotIn("unknown app", result.stderr)


if __name__ == "__main__":
    unittest.main()
