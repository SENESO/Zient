"""End to end install tests for the store, with real apt and a stand-in flatpak.

Two of the three routes can be exercised for real here:

* apt is real. The test builds real .deb files, publishes them as a real
  repository (dpkg-scanpackages), and installs them with the real apt-get and
  dpkg into a throwaway root. Dependencies are resolved by apt, not by us.
* flatpak is not installed in this environment and cannot be. The stub below
  answers the same argv the store sends and prints the same shapes flatpak
  prints, so the store's sequence, its error handling and its refusal to touch
  handlers after a failure are all real behaviour. It is a stand-in, and the
  tests say so.

The AppImage route is exercised with a stand-in curl for the network cases and
with the real space check against the real filesystem.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "mkosi.extra/usr/lib/zient/store/zient-store"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"

HAVE_APT = all(shutil.which(tool) for tool in ("apt-get", "dpkg", "dpkg-deb", "dpkg-scanpackages"))


def write_exec(path, body):
    path.write_text(body)
    path.chmod(0o755)
    return path


class Lab:
    """A throwaway apt root, a fake PATH, and a catalog that points at them."""

    def __init__(self):
        self.dir = Path(tempfile.mkdtemp(prefix="zient-store-lab-"))
        self.bin = self.dir / "bin"
        self.repo = self.dir / "repo"
        self.root = self.dir / "root"
        self.home = self.dir / "home"
        for path in (self.bin, self.repo, self.home,
                     self.root / "var/lib/dpkg/info", self.root / "var/lib/dpkg/updates",
                     self.root / "var/cache/apt/archives/partial", self.root / "var/lib/apt/lists/partial",
                     self.root / "var/log/apt", self.root / "etc/apt/apt.conf.d",
                     self.root / "etc/apt/preferences.d"):
            path.mkdir(parents=True, exist_ok=True)
        (self.root / "var/lib/dpkg/status").touch()
        self.log = self.dir / "flatpak.log"
        self.mime_log = self.dir / "mime.log"
        self.installed = self.dir / "flatpak-installed"
        self.installed.touch()
        self.curl_target_bytes = b""
        self._write_bin()
        self.apt_config = self._write_apt_repo() if HAVE_APT else None

    # --- the stand-ins -----------------------------------------------------
    def _write_bin(self):
        write_exec(self.bin / "pkexec", '#!/bin/sh\nexec "$@"\n')
        write_exec(self.bin / "xdg-mime", """#!/bin/sh
echo "$@" >> "$FAKE_MIME_LOG"
exit 0
""")
        write_exec(self.bin / "flatpak", """#!/bin/sh
echo "$@" >> "$FAKE_FLATPAK_LOG"
state="$FAKE_FLATPAK_INSTALLED"
case "$1" in
  remote-add) exit 0 ;;
  remotes) cat "$FAKE_FLATPAK_REMOTES" 2>/dev/null; exit 0 ;;
  list) cat "$state"; exit 0 ;;
  uninstall) exit 0 ;;
  install)
    if [ "${FAKE_FLATPAK_FAIL:-}" = "install" ]; then
      echo "error: Failed to pull org.freedesktop.Platform: no space left on device" >&2
      exit 1
    fi
    for last; do :; done
    echo "$last" >> "$state"
    exit 0 ;;
  *) exit 0 ;;
esac
""")
        write_exec(self.bin / "curl", """#!/bin/sh
out=""
prev=""
for arg in "$@"; do
  if [ "$prev" = "-o" ]; then out="$arg"; fi
  prev="$arg"
done
if [ -n "${FAKE_CURL_FAIL:-}" ]; then
  echo "curl: (${FAKE_CURL_FAIL}) simulated network failure" >&2
  exit "$FAKE_CURL_FAIL"
fi
if [ -n "${FAKE_CURL_WRONG:-}" ]; then
  printf 'not the file you asked for' > "$out"
  exit 0
fi
cp "$FAKE_CURL_SOURCE" "$out"
exit 0
""")

    # --- a real repository of real packages --------------------------------
    def _write_apt_repo(self):
        def build(name, version, depends):
            src = self.dir / "build" / f"{name}-{version}"
            (src / "DEBIAN").mkdir(parents=True, exist_ok=True)
            (src / f"usr/share/{name}").mkdir(parents=True, exist_ok=True)
            control = ["Package: %s" % name, "Version: %s" % version, "Architecture: all",
                       "Maintainer: Zient test <test@zient.invalid>"]
            if depends:
                control.append("Depends: %s" % depends)
            control += ["Description: test package %s" % name,
                        " A package built by the test harness."]
            (src / "DEBIAN/control").write_text("\n".join(control) + "\n")
            (src / f"usr/share/{name}/version").write_text(f"{name} {version}\n")
            subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(src),
                            str(self.repo / f"{name}_{version}_all.deb")],
                           check=True, capture_output=True)

        build("zient-test-lib", "1.0", "")
        build("zient-test-app", "1.0", "zient-test-lib")
        build("zient-test-broken", "1.0", "does-not-exist-anywhere")

        scan = subprocess.run(["dpkg-scanpackages", ".", "/dev/null"], cwd=self.repo,
                              capture_output=True, text=True, check=True)
        (self.repo / "Packages").write_text(scan.stdout)

        (self.dir / "sources.list").write_text(
            f"deb [trusted=yes] file:{self.repo} ./\n")
        write_exec(self.dir / "dpkg", "#!/bin/sh\n"
                   f'exec /usr/bin/dpkg --root={self.root} --force-not-root '
                   '--force-script-chrootless "$@"\n')
        config = self.dir / "apt.conf"
        config.write_text("\n".join([
            f'Dir "{self.root}";',
            f'Dir::State "{self.root}/var/lib/apt";',
            f'Dir::State::status "{self.root}/var/lib/dpkg/status";',
            f'Dir::Cache "{self.root}/var/cache/apt";',
            f'Dir::Etc "{self.root}/etc/apt";',
            f'Dir::Etc::sourcelist "{self.dir}/sources.list";',
            'Dir::Etc::sourceparts "/dev/null";',
            f'Dir::Bin::dpkg "{self.dir}/dpkg";',
            'APT::Get::AllowUnauthenticated "true";',
            'Debug::NoLocking "1";',
            'Dpkg::Options { "--force-not-root"; "--force-script-chrootless"; };',
            ""]))
        env = dict(os.environ)
        env["APT_CONFIG"] = str(config)
        subprocess.run(["apt-get", "update"], env=env, capture_output=True, check=True)
        return config

    # --- catalog and runs --------------------------------------------------
    def catalog(self, extra_apps=(), handlers=None):
        catalog = json.loads(CATALOG.read_text())
        catalog["apps"] = [a for a in catalog["apps"] if a["id"] not in
                           {app["id"] for app in extra_apps}] + list(extra_apps)
        if handlers is not None:
            catalog["handlers"] = handlers
        path = self.dir / "catalog.json"
        path.write_text(json.dumps(catalog))
        return path

    def env(self, **overrides):
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}:{env['PATH']}"
        env["HOME"] = str(self.home)
        env["ZIENT_LOCALEDIR"] = str(ROOT / "mkosi.extra/usr/share/locale")
        env["ZIENT_STORE_DOWNLOAD_DIR"] = str(self.dir / "downloads")
        env["FAKE_FLATPAK_LOG"] = str(self.log)
        env["FAKE_FLATPAK_INSTALLED"] = str(self.installed)
        env["FAKE_FLATPAK_REMOTES"] = str(self.dir / "flatpak-remotes")
        env["FAKE_MIME_LOG"] = str(self.mime_log)
        if self.apt_config:
            env["APT_CONFIG"] = str(self.apt_config)
        env.update(overrides)
        return env

    def run(self, catalog_path, *args, **overrides):
        return subprocess.run([sys.executable, str(CLI), "--catalog", str(catalog_path), *args],
                              capture_output=True, text=True, env=self.env(**overrides))

    def calls(self):
        return [line.split() for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def mime_calls(self):
        return self.mime_log.read_text().splitlines() if self.mime_log.exists() else []

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def apt_app(app_id, package):
    return {
        "id": app_id, "name": app_id.title(), "category": "Test", "summary": "A test package.",
        "version": "1.0", "status": "stable", "origin": "ubuntu",
        "upstream": {"site": "https://packages.ubuntu.com/"},
        "compat": {"usable_for": "testing", "gaps": [], "gaps_source": None,
                   "verified": [{"what": "built by the harness", "detail": package}],
                   "not_tested": ["everything else"]},
        "install": {"apt": {"packages": [package]}},
    }


def flatpak_app(app_id, flatpak_id):
    return {
        "id": app_id, "name": app_id.title(), "category": "Test", "summary": "A test app.",
        "version": "1.0", "status": "stable", "origin": "flathub",
        "upstream": {"site": "https://flathub.org/"},
        "compat": {"usable_for": "testing", "gaps": [], "gaps_source": None,
                   "verified": [{"what": "test fixture", "detail": flatpak_id}],
                   "not_tested": ["everything else"]},
        "install": {"flatpak": {"app_id": flatpak_id, "remote": "flathub", "branch": "stable"}},
    }


class LabCase(unittest.TestCase):
    def setUp(self):
        self.lab = Lab()
        self.addCleanup(self.lab.close)


class AptInstall(LabCase):
    """Real apt, real dpkg, a real local repository, a throwaway root."""

    def setUp(self):
        super().setUp()
        if not HAVE_APT:
            self.skipTest("apt, dpkg and dpkg-scanpackages are needed for this")

    def test_install_pulls_the_dependency_and_writes_the_package(self):
        catalog = self.lab.catalog([apt_app("zient-test-app", "zient-test-app")])
        result = self.lab.run(catalog, "install", "zient-test-app")
        self.assertEqual(result.returncode, 0, result.stderr)
        installed = self.lab.root / "usr/share/zient-test-app/version"
        dependency = self.lab.root / "usr/share/zient-test-lib/version"
        self.assertTrue(installed.exists(), "the app itself was not installed")
        self.assertTrue(dependency.exists(), "apt did not pull the dependency")
        status = (self.lab.root / "var/lib/dpkg/status").read_text()
        self.assertIn("Package: zient-test-app", status)
        self.assertIn("Status: install ok installed", status)

    def test_the_user_sees_the_apt_command_that_ran(self):
        catalog = self.lab.catalog([apt_app("zient-test-app", "zient-test-app")])
        result = self.lab.run(catalog, "install", "zient-test-app")
        self.assertIn("pkexec apt-get install --yes zient-test-app", result.stdout)

    def test_an_unsatisfiable_dependency_stops_with_a_plain_reason(self):
        catalog = self.lab.catalog([apt_app("zient-test-broken", "zient-test-broken")])
        result = self.lab.run(catalog, "install", "zient-test-broken")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("apt-get returned 100", result.stderr)
        self.assertIn("could not satisfy the dependencies", result.stderr)
        self.assertFalse((self.lab.root / "usr/share/zient-test-broken").exists())


class FlatpakInstall(LabCase):
    """A stand-in flatpak: same argv, same output shapes, no sandbox."""

    def test_the_remote_then_the_runtime_then_the_app(self):
        catalog = self.lab.catalog([flatpak_app("testcraft", "ai.storyteller.testcraft")])
        result = self.lab.run(catalog, "install", "testcraft")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.lab.calls()
        verbs = [call[0] for call in calls]
        self.assertEqual(verbs[0], "remote-add")
        self.assertIn("--user", calls[0])
        self.assertEqual(calls[0][-1], "https://dl.flathub.org/repo/flathub.flatpakrepo")
        installs = [call for call in calls if call[0] == "install"]
        self.assertEqual(len(installs), 1)
        self.assertEqual(installs[0][-1], "ai.storyteller.testcraft")

    def test_handlers_are_set_only_after_the_install_succeeds(self):
        catalog = self.lab.catalog(
            [flatpak_app("testcraft", "ai.storyteller.testcraft")],
            handlers=[{"app": "testcraft", "mime": ["image/png", "image/svg+xml"]}])
        result = self.lab.run(catalog, "install", "testcraft")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(self.lab.mime_calls()),
                         sorted(["default ai.storyteller.testcraft.desktop image/png",
                                 "default ai.storyteller.testcraft.desktop image/svg+xml"]))

    def test_a_failed_install_shows_the_error_and_changes_no_handler(self):
        catalog = self.lab.catalog(
            [flatpak_app("testcraft", "ai.storyteller.testcraft")],
            handlers=[{"app": "testcraft", "mime": ["image/png"]}])
        result = self.lab.run(catalog, "install", "testcraft", FAKE_FLATPAK_FAIL="install")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no space left on device", result.stderr)
        self.assertIn("flatpak stopped", result.stderr)
        self.assertEqual(self.lab.mime_calls(), [])


class AppImageInstall(LabCase):
    def appimage_app(self, size=1024):
        payload = self.lab.dir / "payload.AppImage"
        payload.write_bytes(b"zient appimage payload\n" * 10)
        import hashlib
        digest = hashlib.sha256(payload.read_bytes()).hexdigest()
        return payload, {
            "id": "testimage", "name": "TestImage", "category": "Test", "summary": "An AppImage.",
            "version": "1.0", "status": "stable", "origin": "artcraft",
            "upstream": {"site": "https://example.invalid/"},
            "compat": {"usable_for": "testing", "gaps": [], "gaps_source": None,
                       "verified": [{"what": "fixture", "detail": "built here"}],
                       "not_tested": ["everything else"]},
            "install": {"appimage": {"url": "https://example.invalid/testimage.AppImage",
                                     "filename": "testimage-1.0-linux-x86_64.AppImage",
                                     "size": size, "sha256": digest}},
        }

    def test_a_checked_download_is_kept_and_made_executable(self):
        payload, app = self.appimage_app()
        catalog = self.lab.catalog([app])
        result = self.lab.run(catalog, "install", "testimage",
                              FAKE_CURL_SOURCE=str(payload))
        self.assertEqual(result.returncode, 0, result.stderr)
        target = self.lab.dir / "downloads" / app["install"]["appimage"]["filename"]
        self.assertTrue(target.exists())
        self.assertTrue(os.access(target, os.X_OK))

    def test_a_download_that_does_not_match_its_hash_is_deleted(self):
        _payload, app = self.appimage_app()
        catalog = self.lab.catalog([app])
        result = self.lab.run(catalog, "install", "testimage", FAKE_CURL_WRONG="1")
        self.assertEqual(result.returncode, 3)
        self.assertIn("does not match the published sha256", result.stderr)
        self.assertFalse((self.lab.dir / "downloads" / app["install"]["appimage"]["filename"]).exists())

    def test_a_failed_download_says_what_went_wrong(self):
        _payload, app = self.appimage_app()
        catalog = self.lab.catalog([app])
        result = self.lab.run(catalog, "install", "testimage", FAKE_CURL_FAIL="6")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not reach the server", result.stderr)

    def test_no_space_stops_before_the_download_starts(self):
        _payload, app = self.appimage_app(size=10 ** 15)  # a petabyte
        catalog = self.lab.catalog([app])
        result = self.lab.run(catalog, "install", "testimage", FAKE_CURL_SOURCE="/dev/null")
        self.assertEqual(result.returncode, 4)
        self.assertIn("not enough space", result.stderr)
        self.assertIn("nothing was downloaded", result.stderr)
        self.assertFalse((self.lab.dir / "downloads").exists())


class SpaceCheck(unittest.TestCase):
    def test_a_real_disk_is_measured(self):
        import importlib.machinery
        import importlib.util

        loader = importlib.machinery.SourceFileLoader(
            "zientstore", str(ROOT / "mkosi.extra/usr/lib/zient/store/zientstore.py"))
        spec = importlib.util.spec_from_loader("zientstore", loader)
        store = importlib.util.module_from_spec(spec)
        loader.exec_module(store)

        enough, free, message = store.space_check(tempfile.gettempdir(), 1024)
        self.assertTrue(enough)
        self.assertGreater(free, 1024)
        self.assertIn("not enough space", message)
        enough, _free, _message = store.space_check(tempfile.gettempdir(), 10 ** 18)
        self.assertFalse(enough)


if __name__ == "__main__":
    unittest.main()
