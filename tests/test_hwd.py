"""Tests for zient-hwd: the fingerprint and the rule engine.

The rule engine is tested on synthetic hardware, so the tests say what Zient
does for an NVIDIA laptop or an Intel desktop without needing those machines.
"""

import importlib.machinery
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HWD_PATH = ROOT / "mkosi.extra/usr/lib/zient/hwd/zient-hwd"
DEVICES = ROOT / "mkosi.extra/usr/share/zient/hardware/devices.json"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


hwd = load_module("zient_hwd", HWD_PATH)


def facts(dmi=None, pci=None, usb=None, flags=None, mode="efi", chassis=None):
    dmi = dict(dmi or {})
    if chassis is not None:
        dmi["chassis_type"] = chassis
    return {
        "dmi": dmi or None,
        "pci": pci or [],
        "usb": usb or [],
        "cpu": {"flags": flags or []},
        "host": {"mode": mode, "secure_boot": True, "kernel": "7.0.0", "arch": "x86_64"},
    }


def gpu(vendor, device="0000", pci_class="030000"):
    return {"slot": "0000:01:00.0", "id": f"{vendor}:{device}", "class": pci_class, "class_name": "3D controller", "driver": None}


class RuleEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = json.loads(DEVICES.read_text())
        cls.rules = {rule["id"]: rule for rule in cls.db["rules"]}

    def matches(self, rule_id, fact):
        return hwd.rule_matches(self.rules[rule_id], fact)

    def test_nvidia_gpu_matches(self):
        self.assertTrue(self.matches("nvidia", facts(pci=[gpu("10de", "2484")])))

    def test_intel_ethernet_is_not_an_intel_gpu(self):
        ethernet = {"slot": "0000:00:1f.6", "id": "8086:15be", "class": "020000", "class_name": "Ethernet controller", "driver": "e1000e"}
        self.assertFalse(self.matches("intel-gpu", facts(pci=[ethernet])))

    def test_intel_gpu_matches_on_display_class(self):
        self.assertTrue(self.matches("intel-gpu", facts(pci=[gpu("8086", "9a49")])))

    def test_broadcom_wifi_needs_network_class(self):
        wifi = gpu("14e4", "43a0", pci_class="028000")
        storage = gpu("14e4", "16d7", pci_class="010802")
        self.assertTrue(self.matches("broadcom-wifi", facts(pci=[wifi])))
        self.assertFalse(self.matches("broadcom-wifi", facts(pci=[storage])))

    def test_laptop_chassis(self):
        self.assertTrue(self.matches("laptop", facts(dmi={"vendor": "LENOVO"}, chassis=10)))
        self.assertFalse(self.matches("laptop", facts(dmi={"vendor": "LENOVO"}, chassis=3)))

    def test_vm_detection(self):
        self.assertTrue(self.matches("vm-vendor", facts(dmi={"vendor": "QEMU"})))
        self.assertTrue(self.matches("vm-product", facts(dmi={"product": "Standard PC (Q35 + ICH9, 2009)"})))
        self.assertFalse(self.matches("vm-vendor", facts(dmi={"vendor": "LENOVO"})))

    def test_fallback_matches_everything(self):
        self.assertTrue(self.matches("fallback", facts()))

    def test_merged_plan_for_nvidia_laptop(self):
        fact = facts(dmi={"vendor": "LENOVO", "product": "ThinkPad X1"}, pci=[gpu("10de", "2484")], chassis=10)
        matched = [
            rule
            for rule in sorted(self.db["rules"], key=lambda r: r["priority"], reverse=True)
            if hwd.rule_matches(rule, fact)
        ]
        matched = [m for m in matched if m["priority"] > 0]
        plan = hwd.build_plan(
            [{"rule": r["id"], "priority": r["priority"], "profile": r["profile"], "why": ""} for r in matched],
            self.db["profiles"],
        )
        self.assertEqual(plan["profiles"], ["nvidia", "laptop"])
        self.assertIn("nvidia-driver-590", plan["packages"])
        self.assertIn("power-profiles-daemon", plan["packages"])
        self.assertIn("nvidia-drm.modeset=1", plan["kernel_cmdline"])
        self.assertIn("mem_sleep_default=deep", plan["suggested_cmdline"])
        self.assertNotIn("mem_sleep_default=deep", plan["kernel_cmdline"])
        self.assertEqual(plan["support"], "partial")

    def test_every_profile_referenced_by_a_rule_exists(self):
        for rule in self.db["rules"]:
            self.assertIn(rule["profile"], self.db["profiles"], rule["id"])


class Fingerprint(unittest.TestCase):
    def test_device_id_is_stable_and_driver_independent(self):
        first = facts(pci=[gpu("10de", "2484")])
        second = facts(pci=[dict(gpu("10de", "2484"), driver="nvidia")])
        self.assertEqual(hwd.device_id(first["dmi"], first["pci"], first["usb"]),
                         hwd.device_id(second["dmi"], second["pci"], second["usb"]))
        self.assertEqual(len(hwd.device_id(None, [], [])), 16)

    def test_device_id_changes_with_the_machine(self):
        one = hwd.device_id({"vendor": "LENOVO", "product": "X1"}, [], [])
        two = hwd.device_id({"vendor": "DELL", "product": "XPS"}, [], [])
        self.assertNotEqual(one, two)

    def test_real_machine_produces_a_plan(self):
        """Runs against the real /sys of whatever machine the tests run on."""
        result = hwd.collect(str(DEVICES))
        self.assertIn("device_id", result)
        self.assertTrue(result["matches"], "at least the fallback rule must match")
        self.assertIn("plan", result)
        self.assertIsInstance(result["plan"]["packages"], list)


if __name__ == "__main__":
    unittest.main()
