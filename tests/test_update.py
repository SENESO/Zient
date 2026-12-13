"""Tests for the update path: the snapshot logic, the rollback wiring, the
plain-words description, and the repository pinning.

Nothing here needs btrfs or a running system: the filesystem operations are
kept in the CLI, and the decisions are pure functions.
"""

import importlib.machinery
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPDATE_DIR = ROOT / "mkosi.extra/usr/lib/zient/update"
FIXTURES = ROOT / "tests/fixtures"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


snap = load("zientsnapshot", UPDATE_DIR / "zientsnapshot.py")
upd = load("zientupdate", UPDATE_DIR / "zientupdate.py")

APT_SIMULATION = """Reading package lists...
Building dependency tree...
Inst libc6 [2.39-0ubuntu8] (2.39-0ubuntu9 Ubuntu:26.04/resolute-updates [amd64])
Inst linux-image-generic [7.0.0-14.14] (7.0.0-15.15 Ubuntu:26.04/resolute-security [amd64])
Inst firefox [1:1snap1-0ubuntu8] (160.0.1~build1 packages.mozilla.org:26.04/resolute [amd64])
Conf libc6 (2.39-0ubuntu9 Ubuntu:26.04/resolute-updates [amd64])
Need to get 82.4 MB of archives.
After this operation, 210 MB of additional disk space will be used.
"""


class UpdatePlan(unittest.TestCase):
    def test_reads_the_simulation(self):
        plan = upd.parse_simulate(APT_SIMULATION)
        self.assertEqual(plan["count"], 3)
        self.assertEqual(plan["size_mb"], 82.4)
        self.assertEqual(plan["disk_mb"], 210.0)
        self.assertTrue(plan["reboot"], "a kernel update needs a restart")

    def test_ignores_the_confirmation_lines(self):
        plan = upd.parse_simulate(APT_SIMULATION)
        names = [p["name"] for p in plan["packages"]]
        self.assertEqual(names, ["libc6", "linux-image-generic", "firefox"])

    def test_nothing_to_do(self):
        plan = upd.parse_simulate("Reading package lists...\n0 upgraded, 0 newly installed.\n")
        self.assertEqual(plan["count"], 0)
        self.assertFalse(plan["reboot"])
        self.assertEqual(upd.describe(plan)["minutes"], 0)

    def test_estimate_is_at_least_a_minute(self):
        self.assertEqual(upd.estimate_minutes(1, 1), 1)
        self.assertEqual(upd.estimate_minutes(0, 0), 0)
        self.assertGreaterEqual(upd.estimate_minutes(400, 200), 10)

    def test_description_says_what_a_person_needs(self):
        description = upd.describe(upd.parse_simulate(APT_SIMULATION))
        text = " ".join(description["lines"])
        self.assertIn("82.4", text)
        self.assertIn("minute", text)
        self.assertIn("restart", text)
        self.assertIn("snapshot", text)

    def test_failure_advice_is_specific(self):
        advice = upd.failure_advice(100, "E: Could not get lock /var/lib/dpkg/lock-frontend")
        self.assertIn("another update", advice["cause"])
        advice = upd.failure_advice(1, "No space left on device")
        self.assertIn("disk space", advice["cause"])
        advice = upd.failure_advice(1, "something nobody has seen before")
        self.assertTrue(advice["can_roll_back"])
        self.assertTrue(advice["advice"])

    def test_success_has_no_advice(self):
        self.assertIsNone(upd.failure_advice(0, ""))


class Snapshots(unittest.TestCase):
    def test_id_is_sortable_and_readable(self):
        identifier = snap.snapshot_id("before-upgrade", datetime(2026, 12, 13, 9, 15, tzinfo=timezone.utc))
        self.assertEqual(identifier, "20261213T091500Z-before-upgrade")
        self.assertLess(
            snap.snapshot_id("a", datetime(2026, 1, 1, tzinfo=timezone.utc)),
            snap.snapshot_id("a", datetime(2026, 2, 1, tzinfo=timezone.utc)),
        )

    def test_odd_reason_is_made_safe(self):
        identifier = snap.snapshot_id("Before Upgrade!! ../etc")
        self.assertNotIn("/", identifier)
        self.assertNotIn(" ", identifier)
        self.assertNotIn("..", identifier)

    def test_list_ignores_foreign_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "20261213T091500Z-before-upgrade").mkdir()
            (base / "20261214T091500Z-before-upgrade").mkdir()
            (base / "not-a-snapshot").mkdir()
            (base / "random-file").write_text("x")
            found = snap.list_snapshots(base)
            self.assertEqual(found, ["20261214T091500Z-before-upgrade", "20261213T091500Z-before-upgrade"])

    def test_prune_never_removes_the_newest(self):
        existing = ["c", "b", "a"]
        self.assertEqual(snap.prune_plan(existing, keep=1), ["b", "a"])
        self.assertEqual(snap.prune_plan(existing, keep=0), ["b", "a"])
        self.assertEqual(snap.prune_plan(existing, keep=10), [])


class GrubEntries(unittest.TestCase):
    def setUp(self):
        # A real grub.cfg produced by mkosi 27.1 for this image.
        self.text = (FIXTURES / "mkosi-grub.cfg").read_text()
        self.linux, self.initrds = snap.parse_boot_lines(self.text)

    def test_reads_the_machines_own_boot_lines(self):
        self.assertEqual(self.linux, ["/ubuntu/7.0.0-48-generic/vmlinuz"])
        self.assertEqual(
            self.initrds,
            ["/ubuntu/microcode.initrd", "/ubuntu/initrd", "/ubuntu/7.0.0-48-generic/kernel-modules.initrd"],
        )

    def test_entry_boots_the_snapshot_read_write(self):
        entry = snap.grub_entry("20261213T091500Z-before-upgrade", self.linux, self.initrds)
        self.assertIn("--id zient-snapshot-20261213T091500Z-before-upgrade", entry)
        self.assertIn("rootflags=subvol=/.snapshots/20261213T091500Z-before-upgrade", entry)
        self.assertIn(" rw", entry)
        self.assertNotIn("linux linux", entry)
        self.assertIn("initrd /ubuntu/microcode.initrd /ubuntu/initrd", entry)

    def test_no_double_linux_and_no_stale_rootflags(self):
        entry = snap.grub_entry("x-1", ["/ubuntu/vmlinuz", "rootflags=subvol=@"], ["/ubuntu/initrd"])
        self.assertEqual(entry.count("linux "), 1)
        self.assertEqual(entry.count("rootflags="), 1)

    def test_config_is_empty_without_snapshots(self):
        self.assertIn("No snapshots", snap.grub_config([], self.linux, self.initrds))
        self.assertIn("No snapshots", snap.grub_config(["20261213T091500Z-x"], [], []))

    def test_config_lists_every_snapshot_in_a_submenu(self):
        config = snap.grub_config(["20261213T091500Z-a", "20261212T091500Z-b"], self.linux, self.initrds)
        self.assertIn("submenu", config)
        self.assertEqual(config.count("menuentry"), 2)


class GrubEnv(unittest.TestCase):
    def test_block_is_exactly_one_grub_block(self):
        block = snap.write_grubenv({"zient_default": "zient-snapshot-20261213T091500Z-a"})
        self.assertEqual(len(block), 1024)
        self.assertTrue(block.startswith("# GRUB Environment Block\n"))
        self.assertTrue(block.rstrip("#").endswith("\n"))
        values = snap.parse_grubenv(block)
        self.assertEqual(values["zient_default"], "zient-snapshot-20261213T091500Z-a")

    def test_overflow_is_refused(self):
        with self.assertRaises(ValueError):
            snap.write_grubenv({"x": "y" * 2000})


class RollbackCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.snapshots = self.dir / "snapshots"
        self.snapshots.mkdir()
        (self.snapshots / "20261213T091500Z-before-upgrade").mkdir()
        (self.snapshots / "20261212T091500Z-before-upgrade").mkdir()
        self.env_file = self.dir / "grubenv"
        self.env = {
            **os.environ,
            "ZIENT_SNAPSHOT_DIR": str(self.snapshots),
            "ZIENT_GRUBENV": str(self.env_file),
            "ZIENT_GRUB_SNAPSHOTS": str(self.dir / "snapshots.cfg"),
            "ZIENT_LOCALEDIR": str(ROOT / "mkosi.extra/usr/share/locale"),
        }

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(UPDATE_DIR / "zient-rollback"), *args],
            capture_output=True,
            text=True,
            env=self.env,
        )

    def test_list_marks_the_current_choice(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("20261213T091500Z-before-upgrade", result.stdout)

    def test_use_latest_writes_the_environment_block(self):
        result = self.run_cli("use", "--latest")
        self.assertEqual(result.returncode, 0, result.stderr)
        values = snap.parse_grubenv(self.env_file.read_text())
        self.assertEqual(values["zient_default"], "zient-snapshot-20261213T091500Z-before-upgrade")
        listed = self.run_cli("list").stdout
        self.assertIn("* 20261213T091500Z-before-upgrade", listed)

    def test_use_a_named_snapshot(self):
        self.run_cli("use", "20261212T091500Z-before-upgrade")
        values = snap.parse_grubenv(self.env_file.read_text())
        self.assertEqual(values["zient_default"], "zient-snapshot-20261212T091500Z-before-upgrade")

    def test_unknown_snapshot_is_refused(self):
        result = self.run_cli("use", "nope")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.env_file.exists())

    def test_normal_clears_the_choice(self):
        self.run_cli("use", "--latest")
        self.run_cli("normal")
        self.assertNotIn("zient_default", snap.parse_grubenv(self.env_file.read_text()))

    def test_no_snapshots_is_handled(self):
        shutil.rmtree(self.snapshots)
        self.snapshots.mkdir()
        result = self.run_cli("use", "--latest")
        self.assertEqual(result.returncode, 2)
        self.assertIn("nothing to go back to", result.stderr)


class AptHook(unittest.TestCase):
    def test_hook_snapshots_before_dpkg_and_can_abort(self):
        hook = (ROOT / "mkosi.extra/etc/apt/apt.conf.d/80-zient-snapshot").read_text()
        self.assertIn("DPkg::Pre-Invoke", hook)
        self.assertIn("zient-snapshot create", hook)
        self.assertIn("exit 1", hook)

    def test_boot_menu_reads_the_environment_and_sources_snapshots(self):
        menu = (ROOT / "mkosi.extra/usr/share/zient/boot/grub.cfg").read_text()
        self.assertIn("load_env -f /grub/grubenv", menu)
        self.assertIn("zient_default", menu)
        self.assertIn("source /grub/snapshots.cfg", menu)

    def test_root_filesystem_is_btrfs(self):
        root = (ROOT / "mkosi.repart/10-root.conf").read_text()
        self.assertIn("Format=btrfs", root)


class Repository(unittest.TestCase):
    def test_pin_keeps_packages_away_from_ubuntus_archive(self):
        pref = (ROOT / "mkosi.extra/etc/apt/preferences.d/zient.pref").read_text()
        self.assertIn('Pin: origin "repo.zient.io"', pref)
        self.assertIn("Pin-Priority: 1000", pref)
        self.assertIn("Pin-Priority: -1", pref)
        self.assertIn("firefox*", pref)
        self.assertIn("linux-image-*", pref)

    def test_source_is_a_template_not_an_active_source(self):
        template = ROOT / "mkosi.extra/usr/share/zient/apt/zient.list"
        self.assertTrue(template.exists())
        self.assertFalse((ROOT / "mkosi.extra/etc/apt/sources.list.d/zient.list").exists(),
                         "an unreachable source would break every apt call on the machine")
        self.assertIn("signed-by=/usr/share/keyrings/zient-archive-keyring.gpg", template.read_text())

    def test_sync_script_publishes_under_zients_key(self):
        script = (ROOT / "repo/scripts/zient-repo-sync.sh").read_text()
        self.assertIn("publish switch", script)
        self.assertIn("-gpg-key", script)
        self.assertIn("snapshot merge", script)

    @unittest.skipIf(shutil.which("gpg") is None, "gpg is not installed here")
    def test_key_script_generates_a_usable_signing_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GNUPGHOME": f"{tmp}/gnupg", "PUBLIC_DIR": f"{tmp}/public"}
            script = str(ROOT / "repo/scripts/zient-repo-key.sh")
            first = subprocess.run(["sh", script], capture_output=True, text=True, env=env)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertTrue(Path(f"{tmp}/public/zient-archive-keyring.gpg").exists())
            self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", Path(f"{tmp}/public/zient-archive-keyring.asc").read_text())

            fingerprint = subprocess.run(["sh", script, "--show"], capture_output=True, text=True, env=env)
            self.assertRegex(fingerprint.stdout.strip(), r"^[0-9A-F]{40}$")

            second = subprocess.run(["sh", script], capture_output=True, text=True, env=env)
            self.assertNotEqual(second.returncode, 0, "a second key must never be generated silently")


if __name__ == "__main__":
    unittest.main()
