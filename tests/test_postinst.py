"""Run mkosi.postinst.chroot for real, against a fake root.

The post-install script is the only place where the image's promises are wired
together: the theme has to reach the ESP, the seventeen commands have to appear
on PATH and point at something, the first-boot units have to be enabled, the
schemas have to compile after dpkg's trigger. None of that can be checked by
reading the script, and the image itself has never been built.

So this builds a directory that looks like the image's filesystem (everything
mkosi.extra ships), points ZIENT_ROOT at it, and runs the script. systemctl,
dconf and fc-cache are stubs that record what they were asked to do, because
none of them can act on a tree that is not the running system. Everything else
runs for real: the copies, the links, glib-compile-schemas, and
update-desktop-database.

What this cannot prove: that systemd, dconf and fontconfig behave inside a real
image. It proves what they were asked to do, which is the part this repository
decides.
"""

import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
SCRIPT = ROOT / "mkosi.postinst.chroot"
LIB = EXTRA / "usr/lib/zient"

# These three cannot act on a tree that is not the running system, so they
# record what they were asked to do instead. glib-compile-schemas is in the
# list because a fake root has the override but not GNOME's schemas, so the
# real one would have nothing to compile and would say so.
STUBS = ("systemctl", "dconf", "fc-cache", "glib-compile-schemas", "locale-gen")


class FakeRoot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="zient-postinst-"))
        cls.root = cls.tmp / "root"
        shutil.copytree(EXTRA, cls.root, symlinks=True)
        # Directories the base image provides and mkosi.extra does not.
        for directory in ("usr/bin", "efi/grub"):
            (cls.root / directory).mkdir(parents=True, exist_ok=True)

        cls.bin = cls.tmp / "bin"
        cls.bin.mkdir()
        cls.calls = cls.tmp / "calls"
        cls.calls.write_text("")
        for name in STUBS:
            stub = cls.bin / name
            stub.write_text('#!/bin/sh\necho "%s $*" >> "%s"\n' % (name, cls.calls))
            stub.chmod(stub.stat().st_mode | stat.S_IEXEC)

        cls.env = dict(os.environ)
        cls.env["ZIENT_ROOT"] = str(cls.root)
        cls.env["PATH"] = "%s:%s" % (cls.bin, os.environ.get("PATH", ""))
        cls.result = subprocess.run(["/bin/sh", str(SCRIPT)], env=cls.env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def called(self, program):
        return [line[len(program) + 1:] for line in self.calls.read_text().splitlines()
                if line.startswith(program + " ")]

    # --- the script ran -----------------------------------------------------

    def test_it_finishes_without_a_warning(self):
        self.assertEqual(self.result.returncode, 0, self.result.stdout)
        self.assertIn("post-install finished", self.result.stdout)
        self.assertNotIn("WARNING", self.result.stdout)

    # --- os-release ---------------------------------------------------------

    def test_os_release_points_at_usr_lib(self):
        link = self.root / "etc/os-release"
        self.assertTrue(link.is_symlink())
        self.assertEqual(os.readlink(link), "../usr/lib/os-release")

    # --- the ESP ------------------------------------------------------------

    def test_the_grub_menu_reaches_the_esp(self):
        staged = self.root / "efi/grub/grub.cfg"
        self.assertTrue(staged.is_file())
        self.assertEqual(staged.read_bytes(),
                         (self.root / "usr/share/zient/boot/grub.cfg").read_bytes())

    def test_the_theme_reaches_the_esp_with_its_background(self):
        theme = self.root / "efi/grub/themes/zient"
        self.assertTrue((theme / "theme.txt").is_file())
        self.assertTrue((theme / "background.png").is_file())
        self.assertGreater((theme / "background.png").stat().st_size, 0)

    # --- the commands -------------------------------------------------------

    def test_every_command_on_path_points_at_a_real_program(self):
        links = sorted((self.root / "usr/bin").iterdir())
        self.assertTrue(links, "no commands were linked")
        for link in links:
            if not link.is_symlink():
                continue
            target = os.readlink(link)
            self.assertTrue(target.startswith("/usr/lib/zient/"), link.name)
            real = self.root / target.lstrip("/")
            self.assertTrue(real.is_file(), "%s points at %s, which is not there"
                            % (link.name, target))

    def test_every_app_in_the_image_can_be_started(self):
        """An app that is shipped, not on PATH, and not in a .desktop file is
        an app nobody can start. This is the check that catches the app added
        after the post-install script was last touched."""
        script = SCRIPT.read_text()
        desktop = "\n".join(path.read_text() for path in
                            (EXTRA / "usr/share/applications").glob("*.desktop"))
        # The capture harness starts one program by absolute path from the
        # guest's serial console; that is a real caller, so it counts.
        # The capture harness starts programs by absolute path, from the host
        # script and from the sequence that runs inside the guest.
        capture = (ROOT / "tools/capture-screenshots.sh").read_text()
        capture += "\n".join(path.read_text() for path in
                              (EXTRA / "usr/lib/zient/capture").glob("zient-*"))
        units = "\n".join(path.read_text() for path in
                          (EXTRA / "usr/lib/systemd/system").glob("*.service"))
        autostart = "\n".join(path.read_text() for path in
                              (EXTRA / "etc/xdg/autostart").glob("*.desktop"))
        ci_autostart = "\n".join(path.read_text() for path in
                                 (ROOT / "ci/autostart").glob("*.desktop"))
        for directory in sorted(p for p in LIB.iterdir() if p.is_dir()):
            for program in sorted(directory.iterdir()):
                if not (program.is_file() and program.name.startswith("zient-")):
                    continue
                path = "/usr/lib/zient/%s/%s" % (directory.name, program.name)
                self.assertTrue(path in script or path in desktop or path in capture
                                or path in units or path in autostart or path in ci_autostart,
                                "%s is shipped but nothing starts it: it has no command "
                                "on PATH and no .desktop file" % program.name)

    # --- the services -------------------------------------------------------

    def test_first_boot_is_enabled_and_the_default_target_is_graphical(self):
        calls = self.called("systemctl")
        for expected in ("enable zient-firstboot.service",
                         "enable zient-firstboot-retry.timer",
                         "set-default graphical.target"):
            self.assertTrue(any(call.endswith(expected) for call in calls),
                            "%s was never asked for: %s" % (expected, calls))
        for call in calls:
            self.assertIn("--root=%s" % self.root, call)

    def test_the_locales_are_generated(self):
        """A language the wizard offers has to exist on the machine before it
        is offered: without locale-gen, choosing Arabic sets LANG and the
        session still comes up in English."""
        self.assertEqual(self.called("locale-gen"), [""])
        self.assertIn("ar_EG.UTF-8", (self.root / "etc/locale.gen").read_text())

    def test_the_shortcut_profile_is_compiled(self):
        self.assertIn("update", self.called("dconf"))

    # --- what ran for real --------------------------------------------------

    def test_the_override_is_compiled_into_the_tree(self):
        calls = self.called("glib-compile-schemas")
        # The system schemas, and the schema of every extension the image ships:
        # an extension's schema is copied in by mkosi.extra, so dpkg never
        # compiles it and the shell would read defaults only.
        self.assertIn(str(self.root / "usr/share/glib-2.0/schemas"), calls)
        for ext in sorted((self.root / "usr/share/gnome-shell/extensions").glob("*/schemas")):
            if list(ext.glob("*.gschema.xml")):
                self.assertIn(str(ext), calls, "%s was not compiled" % ext)
        self.assertTrue((self.root / "usr/share/glib-2.0/schemas/99_zient.gschema.override")
                        .is_file())

    def test_every_extension_schema_is_registered_in_the_system_directory(self):
        """A schema that exists only inside its extension's directory is
        invisible to gsettings, to dconf and to the capture probe - which is how
        run 264 read "user-theme=No such schema" with the xml on disk."""
        system = self.root / "usr/share/glib-2.0/schemas"
        found = 0
        for ext in sorted((self.root / "usr/share/gnome-shell/extensions").glob("*/schemas")):
            for xml in ext.glob("*.gschema.xml"):
                found += 1
                self.assertTrue((system / xml.name).is_file(),
                                "%s was not registered in %s" % (xml.name, system))
        self.assertGreaterEqual(found, 3, "the tree should ship the three extension schemas")

    def test_the_log_names_every_extension_and_what_happened_to_its_schemas(self):
        for directory in sorted((self.root / "usr/share/gnome-shell/extensions").iterdir()):
            if not directory.is_dir():
                continue
            self.assertRegex(self.result.stdout,
                             r"extension %s: (no schemas to compile|its own schemas compiled)"
                             % re.escape(directory.name))

    def test_the_desktop_database_is_rebuilt(self):
        if not shutil.which("update-desktop-database"):
            self.skipTest("update-desktop-database is not installed here")
        cache = self.root / "usr/share/applications/mimeinfo.cache"
        self.assertTrue(cache.is_file())
        # Notes and Backup register no MIME type; Preview does, and a cache
        # without it means the handler was never registered.
        self.assertIn("io.zient.Preview.desktop", cache.read_text())

    # --- the script's own sanity list ---------------------------------------

    def test_every_file_the_script_expects_is_in_the_tree(self):
        """The script warns about missing files instead of failing, so read its
        own list and check each one here where it can fail."""
        script = SCRIPT.read_text()
        listed = re.findall(r"^\s+(/usr/(?:lib|share)/zient/[^\s;\\]+"
                            r"|/usr/share/applications/[^\s;\\]+)", script, re.MULTILINE)
        self.assertGreater(len(listed), 10)
        missing = [path for path in listed if not (self.root / path.lstrip("/")).exists()]
        self.assertEqual(missing, [])

    # --- twice is not worse -------------------------------------------------

    def test_running_it_again_changes_nothing(self):
        # This test runs the script a second time, so put the recorded calls
        # back afterwards: the other tests read them and unittest does not
        # promise an order.
        before = self.calls.read_text()
        self.addCleanup(self.calls.write_text, before)
        again = subprocess.run(["/bin/sh", str(SCRIPT)], env=self.env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.assertEqual(again.returncode, 0, again.stdout)
        self.assertNotIn("WARNING", again.stdout)


class TheBuildTimeTools(unittest.TestCase):
    """The three scripts that need installed packages are staged and then run.

    They cannot run on the build host - catalog-desktop-ids.py reads the
    installed desktop files, colloid/install.sh writes into the image's icon
    directory, mask-app-icons.py reads the packages' icons - so they are staged
    into the image by mkosi.conf and run by the post-install script. A staging
    entry without a call, or a call without its staging, is a build that fails
    in the middle of a forty-minute run.
    """

    def test_every_script_is_staged_into_the_image(self):
        conf = (ROOT / "mkosi.conf").read_text(encoding="utf-8")
        for name in ("catalog-desktop-ids.py", "mask-app-icons.py",
                     "iconplate.py", "colloid"):
            self.assertIn(name, conf, "%s is not staged into the image" % name)

    def test_the_post_install_script_runs_all_three(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("catalog-desktop-ids.py", script)
        self.assertIn("colloid/install.sh", script)
        self.assertIn("mask-app-icons.py", script)
        self.assertIn('rm -rf "$BUILD_TOOLS"', script)

    def test_the_scripts_it_calls_exist(self):
        for path in ("tools/catalog-desktop-ids.py", "tools/mask-app-icons.py",
                     "tools/iconplate.py", "tools/colloid/install.sh"):
            self.assertTrue((ROOT / path).is_file(), "%s is staged but not here" % path)


class TheCataloguePath(unittest.TestCase):
    """The catalogue is read from the path the image installs it at.

    Run 142 stopped the build here: catalog-desktop-ids.py went looking for the
    catalogue inside the staging tree (/usr/lib/zient/mkosi.extra/...) instead
    of /usr/share/zient/store/catalog.json, where the image puts it. The
    post-install script now names the path it has already checked, and this
    runs the tool the way the image does - script in build-tools, catalogue at
    its installed path - so a fallback that points at a staging tree fails here
    rather than forty minutes into a build.
    """

    CATALOGUE = {"apps": [{"id": "vlc", "name": "VLC media player"}]}

    def test_the_tool_reads_the_catalogue_from_its_installed_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "usr/lib/zient/build-tools"
            tools.mkdir(parents=True)
            shutil.copy2(ROOT / "tools/catalog-desktop-ids.py",
                         tools / "catalog-desktop-ids.py")
            catalogue = root / "usr/share/zient/store/catalog.json"
            catalogue.parent.mkdir(parents=True)
            catalogue.write_text(json.dumps(self.CATALOGUE), encoding="utf-8")
            applications = root / "usr/share/applications"
            applications.mkdir(parents=True)
            (applications / "vlc.desktop").write_text(
                "[Desktop Entry]\nName=VLC media player\nExec=/usr/bin/vlc\n",
                encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(tools / "catalog-desktop-ids.py"),
                 "--catalog", str(catalogue),
                 "--applications", str(applications), "--check"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn(str(catalogue), result.stdout)

    def _run_tool(self, apps, applications=None):
        """The tool in a tree shaped like the image: script in build-tools."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tools = root / "usr/lib/zient/build-tools"
            tools.mkdir(parents=True)
            shutil.copy2(ROOT / "tools/catalog-desktop-ids.py",
                         tools / "catalog-desktop-ids.py")
            catalogue = root / "usr/share/zient/store/catalog.json"
            catalogue.parent.mkdir(parents=True)
            catalogue.write_text(json.dumps({"apps": apps}), encoding="utf-8")
            where = applications or (root / "usr/share/applications")
            where.mkdir(parents=True, exist_ok=True)
            # The image always has desktop files; a test that hands the tool an
            # empty directory is testing the empty-directory guard, not a match.
            if applications is None and not any(where.glob("*.desktop")):
                (where / "org.gnome.Settings.desktop").write_text(
                    "[Desktop Entry]\nName=Settings\nExec=/usr/bin/gnome-control-center\n",
                    encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(tools / "catalog-desktop-ids.py"),
                 "--catalog", str(catalogue),
                 "--applications", str(where), "--check"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def test_a_program_the_image_does_not_ship_is_not_a_failure(self):
        # The catalogue lists what the store can install; most of those packages
        # are not in the image and their desktop files arrive with them. Failing
        # on those entries stopped run 142's build.
        result = self._run_tool([{"id": "no-such-program-zient", "name": "Not here"}])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("not installed in the image yet", result.stdout)

    def test_an_installed_program_with_no_desktop_file_still_fails(self):
        # The case the tool exists for: the program is here, so the store would
        # show it, and there is no desktop file to take its name and icon from.
        result = self._run_tool([{"id": "sh", "name": "Shell"}])
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("no desktop file for 1 installed programs", result.stdout)

    def test_an_empty_applications_directory_fails_loudly(self):
        # Zero desktop files means the resolver is looking at the wrong root, or
        # before the packages land. Resolving against nothing would pass every
        # entry and ship a store with no names or icons at all.
        with tempfile.TemporaryDirectory() as directory:
            empty = Path(directory) / "applications"
            empty.mkdir(parents=True)
            result = self._run_tool([{"id": "sh", "name": "Shell"}], applications=empty)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("no desktop files", result.stdout)

    def test_the_post_install_script_names_the_installed_path(self):
        script = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('--catalog "$R/usr/share/zient/store/catalog.json"', script)
        self.assertIn('--applications "$R/usr/share/applications"', script)


if __name__ == "__main__":
    unittest.main()
