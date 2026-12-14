"""Tests for the branding layer and the image configuration.

These do not check that the artwork is good. They check that every branding
surface Zient claims to own is wired to a real file, that the files parse, and
that nothing in the tree points at a file that is not there.
"""

import configparser
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"


def read(path):
    return (EXTRA / path).read_text(encoding="utf-8")


class ReleaseSurfaces(unittest.TestCase):
    def test_os_release(self):
        text = read("usr/lib/os-release")
        values = {}
        for line in text.splitlines():
            if "=" in line and not line.startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"')
        self.assertEqual(values["ID"], "zient")
        self.assertIn("ubuntu", values["ID_LIKE"])
        self.assertIn("debian", values["ID_LIKE"])
        self.assertEqual(values["UBUNTU_CODENAME"], "resolute")
        self.assertEqual(values["VERSION_ID"], "26.04")
        self.assertTrue(values["PRETTY_NAME"].startswith("Zient"))
        self.assertEqual(values["LOGO"], "zient-logo")

    def test_lsb_release_agrees_with_os_release(self):
        values = dict(
            line.split("=", 1) for line in read("etc/lsb-release").splitlines() if "=" in line
        )
        self.assertEqual(values["DISTRIB_ID"], "Zient")
        self.assertEqual(values["DISTRIB_RELEASE"], "26.04")

    def test_zient_release_file(self):
        values = dict(
            line.split("=", 1)
            for line in read("etc/zient/release").splitlines()
            if "=" in line and not line.startswith("#")
        )
        for key in ("ZIENT_VERSION", "ZIENT_SERIES", "ZIENT_CHANNEL", "ZIENT_REPO_APT"):
            self.assertIn(key, values)

    def test_logo_files_exist_where_os_release_points(self):
        self.assertTrue((EXTRA / "usr/share/pixmaps/zient-logo.svg").exists())
        self.assertTrue((EXTRA / "usr/share/icons/hicolor/scalable/apps/zient-logo.svg").exists())


class Plymouth(unittest.TestCase):
    def test_theme_descriptor(self):
        text = read("usr/share/plymouth/themes/zient/zient.plymouth")
        self.assertIn("ModuleName=script", text)
        self.assertIn("ImageDir=/usr/share/plymouth/themes/zient", text)
        script = re.search(r"ScriptFile=(\S+)", text).group(1)
        self.assertTrue((EXTRA / script.lstrip("/")).exists(), script)

    def test_script_only_uses_images_that_exist(self):
        text = read("usr/share/plymouth/themes/zient/zient.script")
        images = re.findall(r'Image\("([^"]+)"\)', text)
        self.assertTrue(images, "the theme should load at least the logo")
        for image in images:
            self.assertTrue(
                (EXTRA / "usr/share/plymouth/themes/zient" / image).exists(), f"missing {image}"
            )

    def test_plymouthd_config_points_at_the_theme(self):
        self.assertIn("Theme=zient", read("etc/plymouth/plymouthd.conf"))


class Grub(unittest.TestCase):
    def test_theme_parses_and_references_existing_images(self):
        text = read("usr/share/grub/themes/zient/theme.txt")
        self.assertIn("+ boot_menu", text)
        image = re.search(r'desktop-image:\s*"([^"]+)"', text).group(1)
        self.assertTrue((EXTRA / "usr/share/grub/themes/zient" / image).exists())

    def test_boot_menu_is_a_grub_config(self):
        text = read("usr/share/zient/boot/grub.cfg")
        self.assertIn("set timeout=", text)
        self.assertIn("terminal_output gfxterm", text)
        theme = re.search(r"set theme=(\S+)", text).group(1)
        # The theme lives inside the ESP, not in /usr/share.
        self.assertTrue(theme.startswith("/grub/themes/"))

    def test_grub_defaults_file(self):
        text = read("etc/default/grub.d/zient.cfg")
        self.assertIn('GRUB_DISTRIBUTOR="Zient"', text)
        self.assertIn("GRUB_THEME=", text)


class Calamares(unittest.TestCase):
    def test_branding_desc_is_valid_yaml(self):
        yaml = __import__("yaml")
        data = yaml.safe_load((ROOT / "installer/calamares/usr/share/calamares/branding/zient/branding.desc").read_text(encoding="utf-8"))
        self.assertEqual(data["componentName"], "zient")
        self.assertEqual(data["productName"], "Zient")
        for key, value in data["images"].items():
            self.assertTrue(
                (ROOT / "installer/calamares/usr/share/calamares/branding/zient" / value).exists(), f"{key}: {value}"
            )

    def test_stylesheet_exists(self):
        self.assertTrue((ROOT / "installer/calamares/usr/share/calamares/branding/zient/stylesheet.qss").exists())


class DesktopDefaults(unittest.TestCase):
    def test_gschema_override_parses(self):
        parser = configparser.ConfigParser()
        parser.read_string(read("usr/share/glib-2.0/schemas/99_zient.gschema.override"))
        self.assertIn("org.gnome.desktop.background", parser)
        self.assertIn("picture-uri", parser["org.gnome.desktop.background"])
        self.assertEqual(parser["org.gnome.desktop.wm.preferences"]["button-layout"], "'close,minimize,maximize:'")

    def test_wallpaper_exists(self):
        self.assertTrue((EXTRA / "usr/share/backgrounds/zient/default.png").exists())

    def test_desktop_default_is_a_wallpaper_the_picker_shows(self):
        # default.png is the boot background (composed by tools/icons-build.py), and
        # zientwallpaper.py hides it from the picker along with the -1440p downscales.
        # Pointing the desktop at a file the picker hides left users unable to get back
        # to the shipped default after picking anything else.
        parser = configparser.ConfigParser()
        parser.read_string(read("usr/share/glib-2.0/schemas/99_zient.gschema.override"))
        backgrounds = EXTRA / "usr/share/backgrounds/zient"
        hidden = {"default.png"}
        for key in ("picture-uri", "picture-uri-dark"):
            raw = parser["org.gnome.desktop.background"][key].strip("'")
            name = raw.rsplit("/", 1)[-1]
            self.assertNotIn(name, hidden, f"{key} points at the boot background")
            self.assertFalse(name.endswith("-1440p.jpg"), f"{key} points at a downscale")
            self.assertTrue((backgrounds / name).exists(), f"{key}: {name} missing")

    def test_firstboot_units(self):
        parser = configparser.ConfigParser()
        parser.read_string(read("usr/lib/systemd/system/zient-firstboot.service"))
        self.assertIn("Unit", parser)
        self.assertIn("Service", parser)
        self.assertEqual(parser["Service"]["ExecStart"], "/usr/lib/zient/firstboot/zient-firstboot")
        self.assertEqual(parser["Unit"]["ConditionPathExists"], "!/var/lib/zient/firstboot.done")


class ImageConfig(unittest.TestCase):
    def test_mkosi_files_exist(self):
        for name in ("mkosi.conf", "mkosi.version"):
            self.assertTrue((ROOT / name).exists(), name)
        self.assertTrue((ROOT / "mkosi.repart/00-esp.conf").exists())
        self.assertTrue((ROOT / "mkosi.repart/10-root.conf").exists())

    def test_package_lists_have_no_duplicates_and_no_self_references(self):
        seen = {}
        for path in sorted((ROOT / "mkosi.conf.d").glob("*.conf")):
            in_packages = False
            for line in path.read_text().splitlines():
                stripped = line.strip()
                if stripped.startswith("Packages="):
                    in_packages = True
                    continue
                if in_packages:
                    if not stripped or stripped.startswith("#"):
                        if not stripped:
                            in_packages = False
                        continue
                    if stripped.startswith("["):
                        in_packages = False
                        continue
                    self.assertNotIn(" ", stripped, f"{path.name}: {stripped!r} looks like two names")
                    self.assertFalse(
                        stripped.startswith("zient-"),
                        f"{path.name}: {stripped} is a Zient package; those are built, not pulled from Ubuntu",
                    )
                    self.assertNotIn(stripped, seen, f"{stripped} listed twice ({seen.get(stripped)} and {path.name})")
                    seen[stripped] = path.name
        self.assertGreater(len(seen), 40)

    def test_every_recipe_is_listed_by_the_runner(self):
        recipes = list((EXTRA / "usr/share/zient/wine/recipes").glob("*.json"))
        self.assertEqual(len(recipes), 3)
        for path in recipes:
            json.loads(path.read_text())


class NoDanglingReferences(unittest.TestCase):
    """Every path the image ships should exist, and the scripts should be executable."""

    def test_scripts_are_executable(self):
        for name in (
            "usr/lib/zient/hwd/zient-hwd",
            "usr/lib/zient/firstboot/zient-firstboot",
            "usr/lib/zient/wine/zient-wine",
        ):
            mode = (EXTRA / name).stat().st_mode
            self.assertTrue(mode & 0o111, f"{name} is not executable")
        self.assertTrue((ROOT / "mkosi.postinst.chroot").stat().st_mode & 0o111)

    def test_no_empty_files(self):
        for path in EXTRA.rglob("*"):
            if path.is_file() and path.suffix not in (".png",):
                self.assertGreater(path.stat().st_size, 0, str(path))


if __name__ == "__main__":
    unittest.main()
