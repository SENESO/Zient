"""The installer: a module sequence that names only modules that exist.

Calamares shipped branding in this repository and no settings at all, so the
installer had no sequence to run. What is checked here is that the sequence
names modules the Ubuntu package really ships, that every module in it has the
config it needs, that the files are valid YAML, and that the branding points at
images that exist.

What is not checked here, and is the honest gap: none of this has been run. No
disk has been partitioned by it, no squashfs unpacked, no bootloader installed.
docs/verification.md records that, and docs/installer.md says what a build host
has to do to change it.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
# The installer lives in installer/calamares, not in mkosi.extra: it is the
# installer, and only the live medium carries it (mkosi.profiles/live/mkosi.conf
# copies it in with ExtraTrees). Keeping it out of mkosi.extra is also what keeps
# a change to the installer from rebuilding the desktop image.
CALAMARES = ROOT / "installer/calamares/etc/calamares"
MODULES = CALAMARES / "modules"
BRANDING = ROOT / "installer/calamares/usr/share/calamares/branding/zient"
SHIPPED = ROOT / "tools/calamares-modules.txt"
BASE = ROOT / "tools/calamares-modules-base.txt"
UBUNTU = ROOT / "tools/calamares-modules-ubuntu.txt"
DEBIAN_ONLY = ROOT / "tools/calamares-modules-debian-only.txt"


def module_list(path):
    return [line.strip() for line in Path(path).read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")]


def load_yaml(path):
    import yaml
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


class TheModuleList(unittest.TestCase):
    def test_the_list_comes_from_the_packages(self):
        text = SHIPPED.read_text(encoding="utf-8")
        self.assertIn("calamares 3.3.14-0ubuntu25", text)
        self.assertEqual(len(module_list(BASE)), 60)
        self.assertEqual(len(module_list(UBUNTU)), 2)
        self.assertEqual(len(module_list(DEBIAN_ONLY)), 6)

    def test_the_inventory_has_no_duplicates(self):
        names = module_list(BASE) + module_list(UBUNTU)
        self.assertEqual(len(names), len(set(names)))

    def test_the_debian_only_modules_are_kept_separate(self):
        # They exist in Debian's settings package and nowhere on our image.
        inventory = set(module_list(BASE)) | set(module_list(UBUNTU))
        for name in module_list(DEBIAN_ONLY):
            self.assertNotIn(name, inventory, "%s is Debian-only" % name)

    def test_every_module_we_name_is_on_the_image(self):
        inventory = set(module_list(BASE)) | set(module_list(UBUNTU))
        settings = load_yaml(CALAMARES / "settings.conf")
        instance_ids = {instance["id"] for instance in settings.get("instances", [])}
        used = set()
        for step in settings["sequence"]:
            for kind, modules in step.items():
                for name in modules:
                    used.add(name.split("@")[0])
        self.assertTrue(used)
        for name in used:
            if name in instance_ids:
                continue
            self.assertIn(name, inventory, "%s is not a module the package ships" % name)

    def test_no_debian_only_module_is_named(self):
        text = (CALAMARES / "settings.conf").read_text(encoding="utf-8")
        for name in module_list(DEBIAN_ONLY):
            self.assertNotIn(name, text, "%s would fail mid-install" % name)

    def test_an_instance_is_declared_before_a_sequence_names_it(self):
        settings = load_yaml(CALAMARES / "settings.conf")
        declared = {instance["id"]: instance["module"] for instance in settings.get("instances", [])}
        for step in settings["sequence"]:
            for kind, modules in step.items():
                for name in modules:
                    if "@" in name:
                        # The id after the @ is what has to be declared, not the
                        # module name in front of it.
                        self.assertIn(name.split("@", 1)[1], declared,
                                      "%s is named without an instance" % name)


class TheSequence(unittest.TestCase):
    def setUp(self):
        self.settings = load_yaml(CALAMARES / "settings.conf")

    def test_it_shows_then_installs_then_finishes(self):
        kinds = [list(step)[0] for step in self.settings["sequence"]]
        self.assertEqual(kinds[0], "show")
        self.assertIn("exec", kinds)
        self.assertEqual(kinds[-1], "show")
        self.assertIn("finished", self.settings["sequence"][-1]["show"])

    def test_partition_runs_before_the_disk_is_written(self):
        exec_modules = []
        for step in self.settings["sequence"]:
            if "exec" in step:
                exec_modules = step["exec"]
        self.assertEqual(exec_modules[0], "partition")
        self.assertLess(exec_modules.index("partition"), exec_modules.index("unpackfs"))
        self.assertLess(exec_modules.index("unpackfs"), exec_modules.index("bootloader"))
        self.assertEqual(exec_modules[-1], "umount")

    def test_every_module_in_the_sequence_has_its_config(self):
        instances = {instance["id"]: instance for instance in self.settings.get("instances", [])}
        for step in self.settings["sequence"]:
            for kind, modules in step.items():
                for name in modules:
                    if "@" in name:
                        module, identifier = name.split("@", 1)
                        config = instances[identifier]["config"]
                        name = module
                    else:
                        config = name + ".conf"
                    if name in ("finished",):
                        config = "finished.conf"
                    self.assertTrue((MODULES / config).is_file(), "%s has no %s" % (name, config))

    def test_the_sequence_asks_nothing_technical(self):
        # The product promise: the installer does not ask a person to choose a
        # filesystem, a swap size, a bootloader or a package set.
        settings = self.settings
        self.assertFalse(settings.get("prompt-install", False))
        self.assertFalse(settings.get("oem-setup", False))
        # shellprocess is the one exception, and it is not a question: it is the
        # cleanup that runs after the install, named as an instance so the
        # script it runs is in cleanup.conf and not in this file.
        instances = {instance["id"]: instance for instance in settings.get("instances", [])}
        allowed = {name for name, instance in instances.items()
                   if instance["module"] == "shellprocess"}
        for step in settings["sequence"]:
            for kind, modules in step.items():
                for name in modules:
                    if "@" in name and name.split("@", 1)[1] in allowed:
                        continue
                    self.assertNotIn(name, ("packages", "netinstall", "packagechooser",
                                            "rawfs", "zfs", "shellprocess"),
                                     "%s would ask a person a question they cannot answer" % name)

    def test_the_one_shell_step_is_the_cleanup(self):
        settings = self.settings
        instances = {instance["id"]: instance for instance in settings.get("instances", [])}
        self.assertEqual(sorted(instances), ["cleanup"])
        self.assertEqual(instances["cleanup"]["module"], "shellprocess")
        config = load_yaml(MODULES / "cleanup.conf")
        self.assertFalse(config["dontChroot"], "the cleanup has to run inside the target")
        self.assertEqual(config["script"], ["/usr/lib/zient/installer/zient-installer-cleanup"])
        self.assertTrue((ROOT / "installer/live/usr/lib/zient/installer/zient-installer-cleanup").is_file())

    def test_the_cancel_button_goes_away_once_the_disk_is_written(self):
        self.assertTrue(self.settings["disable-cancel-during-exec"])
        self.assertFalse(self.settings["disable-cancel"])


class TheModuleConfigs(unittest.TestCase):
    def test_every_config_parses(self):
        files = sorted(MODULES.glob("*.conf")) + [CALAMARES / "settings.conf"]
        self.assertGreater(len(files), 10)
        for path in files:
            load_yaml(path)

    def test_the_partition_screen_preselects_one_answer(self):
        config = load_yaml(MODULES / "partition.conf")
        self.assertEqual(config["initialPartitioningChoice"], "erase")
        self.assertEqual(config["initialSwapChoice"], "none")
        # btrfs, because the update path snapshots / before every package
        # transaction and the apt hook aborts the transaction when the snapshot
        # fails. An ext4 install would be a machine that can never update.
        self.assertEqual(config["defaultFileSystemType"], "btrfs")
        self.assertEqual(config["availableFileSystemTypes"], ["btrfs"])
        # The ESP goes where the image puts it, so an installed machine and the
        # image have the same filesystem layout.
        self.assertEqual(config["efiSystemPartition"], "/efi")
        self.assertEqual([entry["mountPoint"] for entry in config["btrfsSubvolumes"]], ["/", "/home"])

    def test_the_account_screen_asks_for_one_password_and_no_root_password(self):
        config = load_yaml(MODULES / "users.conf")
        self.assertFalse(config["setRootPassword"])
        self.assertFalse(config["doAutologin"])
        self.assertGreaterEqual(config["passwordRequirements"]["minLength"], 8)

    def test_the_installer_installs_our_splash(self):
        self.assertEqual(load_yaml(MODULES / "plymouthcfg.conf")["plymouththeme"], "zient")

    def test_the_bootloader_is_grub_on_efi_and_its_efi_entry_is_ours(self):
        config = load_yaml(MODULES / "bootloader.conf")
        self.assertEqual(config["efiBootLoader"], "grub")
        self.assertEqual(config["grubCfg"], "/boot/grub/grub.cfg")
        self.assertEqual(config["efiBootloaderId"], "zient")

    def test_the_splash_is_installed_before_the_initramfs_is_built(self):
        # Otherwise the theme is installed and never drawn.
        exec_modules = []
        for step in load_yaml(CALAMARES / "settings.conf")["sequence"]:
            if "exec" in step:
                exec_modules = step["exec"]
        self.assertLess(exec_modules.index("plymouthcfg"), exec_modules.index("initramfs"))
        self.assertLess(exec_modules.index("grubcfg"), exec_modules.index("bootloader"))

    def test_the_session_manager_installed_is_gdm(self):
        self.assertEqual(load_yaml(MODULES / "displaymanager.conf")["displaymanagers"], ["gdm"])


class TheBranding(unittest.TestCase):
    def setUp(self):
        self.desc = load_yaml(BRANDING / "branding.desc")

    def test_the_images_it_names_exist(self):
        for name in ("productLogo", "productIcon", "productWelcome"):
            self.assertTrue((BRANDING / self.desc["images"][name]).is_file(), name)

    def test_it_no_longer_says_it_is_not_wired(self):
        text = (BRANDING / "branding.desc").read_text(encoding="utf-8")
        self.assertNotIn("Not wired to an installer yet", text)

    def test_the_colours_are_the_theme_s_own(self):
        import json
        tokens = json.loads((EXTRA / "usr/share/zient/theme/tokens.json").read_text(encoding="utf-8"))
        dark = tokens["modes"]["dark"]
        qss = (BRANDING / "stylesheet.qss").read_text(encoding="utf-8")
        self.assertIn(dark["accent"], qss)
        self.assertIn(dark["text"], qss)
        # The accent the desktop used before the theme was tokenised.
        self.assertNotIn("#4C8DFF", qss)
        self.assertNotIn("#4C8DFF", (BRANDING / "branding.desc").read_text(encoding="utf-8"))

    def test_the_qt_palette_is_the_theme_s_own_too(self):
        # Calamares is Qt, so its frame and its dialogs are drawn from the
        # palette Qt's GTK platform theme reads out of a GTK theme: this file is
        # a second copy of the dark palette. Nothing watched it, so it kept the
        # navy greys for a day after the tokens moved to neutral ones and the
        # installer's dialog stayed a different grey from its own content.
        #
        # The colours come from the token file rather than being named here a
        # third time. A colour that no dark-mode token defines is the drift.
        import json
        import re
        tokens = json.loads((EXTRA / "usr/share/zient/theme/tokens.json").read_text(encoding="utf-8"))
        dark = tokens["modes"]["dark"]
        defined = {value.replace(" ", "").upper() for value in dark.values() if isinstance(value, str)}
        theme = ROOT / "installer/live/usr/share/themes/Zient-Dark/gtk-3.0/gtk.css"
        text = theme.read_text(encoding="utf-8")
        found = re.findall(r"#[0-9A-Fa-f]{6}\b|rgba\([^)]*\)", text)
        self.assertTrue(found, "the Qt palette defines no colours at all")
        strangers = sorted({c for c in found if c.replace(" ", "").upper() not in defined})
        self.assertEqual(strangers, [], "colours the Qt palette uses that no dark-mode token "
                                        "defines, so the two have drifted: %s" % strangers)
        # And the two that carry the look: the accent and the text.
        upper = [c.upper() for c in found]
        self.assertIn(dark["accent"].upper(), upper)
        self.assertIn(dark["text"].upper(), upper)

    def test_the_layout_names_a_root_partition_calamares_will_create(self):
        # Run 101's install created the 300MiB EFI partition and no root
        # partition at all, so unpackfs had nothing to unpack onto and rsync
        # filled the tmpfs instead. The default layout was supposed to give a
        # root at 100%, and Calamares skips a partition whose computed size
        # comes out zero without logging anything
        # (PartitionLayout.cpp: "if (sectors == 0) { continue; }"). So the
        # layout is written out here, and this test holds it to the rules that
        # file enforces: "name" and "size" are mandatory, and a percentage entry
        # needs a fixed minSize so the arithmetic cannot come out zero.
        config = load_yaml(MODULES / "partition.conf")
        layout = config.get("partitionLayout")
        self.assertTrue(layout, "partition.conf must name its own layout")
        for entry in layout:
            self.assertIn("name", entry)
            self.assertIn("size", entry)
            if str(entry["size"]).endswith("%"):
                self.assertIn("minSize", entry,
                              "a percentage entry without minSize is the one Calamares can skip silently")
        roots = [entry for entry in layout if entry.get("mountPoint") == "/"]
        self.assertEqual(len(roots), 1, "exactly one partition must be the root")
        self.assertEqual(roots[0]["filesystem"], "btrfs")
        # The EFI partition is not in the layout: doAutopartition creates it
        # before the layout is applied. Listing it here would create two.
        self.assertEqual([entry for entry in layout if entry.get("mountPoint") == "/efi"], [])

    def test_the_product_name_and_version_are_ours(self):
        self.assertEqual(self.desc["productName"], "Zient")
        self.assertEqual(self.desc["shortVersion"], "26.04")
        self.assertEqual(self.desc["componentName"], "zient")


if __name__ == "__main__":
    unittest.main()
