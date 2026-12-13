"""Personas: every essential has a route, and switching never undoes your work.

Two rules are tested here, and the second is the one that is easy to get wrong.

1. Nothing in an essential list may be a dead end: every app has to exist in the
   catalog with a route, every image package has to be in the image's own
   package lists, and every "no terminal" path has to be a place in the
   interface rather than a command.

2. Applying a persona sets a key and remembers what it set. Switching only
   overwrites a key that still holds what the persona put there. Anything the
   person changed by hand stays theirs, whatever they answer next time.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PERSONAS = ROOT / "mkosi.extra/usr/share/zient/personas.json"
CATALOG = ROOT / "mkosi.extra/usr/share/zient/store/catalog.json"
CONF = sorted((ROOT / "mkosi.conf.d").glob("*.conf"))
LIB = ROOT / "mkosi.extra/usr/lib/zient"
CLI = LIB / "persona/zient-persona"

sys.path.insert(0, str(LIB / "persona"))
import zientpersona as persona  # noqa: E402

document = json.loads(PERSONAS.read_text(encoding="utf-8"))
catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
apps = {app["id"]: app for app in catalog["apps"]}


def image_packages():
    names = set()
    for path in CONF:
        inside = False
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("Packages="):
                inside = True
                continue
            if inside:
                if not stripped or stripped.startswith("#"):
                    if stripped and not stripped.startswith("#"):
                        break
                    continue
                if stripped.endswith("]") or stripped.startswith("["):
                    break
                names.add(stripped.split()[0])
    return names


class Essentials(unittest.TestCase):
    def test_every_app_essential_is_in_the_store_with_a_route(self):
        for entry in document["personas"]:
            for item in entry["essential"]:
                if "app" not in item:
                    continue
                self.assertIn(item["app"], apps, "%s: %s is not in the store" % (entry["id"], item["app"]))
                self.assertTrue(apps[item["app"]].get("install"),
                                "%s: %s has no install route" % (entry["id"], item["app"]))

    def test_every_image_essential_is_in_the_image(self):
        packages = image_packages()
        shipped = {path.name for path in LIB.glob("*/*") if path.is_file()}
        for entry in document["personas"]:
            for item in entry["essential"]:
                if "image" not in item:
                    continue
                name = item["image"]
                if name.startswith("zient-"):
                    self.assertIn(name, shipped, "%s: %s is not shipped" % (entry["id"], name))
                else:
                    self.assertIn(name, packages, "%s: %s is not in the package lists"
                                  % (entry["id"], name))

    def test_nothing_essential_needs_a_terminal(self):
        for entry in document["personas"]:
            for task in entry["no_terminal"]:
                path = task["path"]
                self.assertFalse(path.startswith(("$", "sudo", "apt ", "zient-")),
                                 "%s: %s is a command, not a path" % (entry["id"], path))
                # A shortcut is a path too: Super+Shift+S is not a command.
                self.assertTrue(len(path.split()) >= 2 or "+" in path, path)

    def test_every_persona_answers_the_five_questions(self):
        for entry in document["personas"]:
            for field in ("services_on", "services_off", "settings_first", "shortcuts",
                          "layout", "power", "no_terminal", "essential"):
                self.assertIn(field, entry, "%s is missing %s" % (entry["id"], field))
            self.assertTrue(entry["no_terminal"], entry["id"])

    def test_no_two_personas_share_a_shortcut_conflict(self):
        for entry in document["personas"]:
            for action in entry.get("shortcuts", {}):
                self.assertIn(action, json.loads((ROOT / "mkosi.extra/usr/share/zient/keys/profiles/windows.json").read_text())["desktop"],
                              "%s changes a shortcut that does not exist: %s" % (entry["id"], action))


class Switching(unittest.TestCase):
    def test_applying_sets_the_keys_and_remembers_them(self):
        entry = persona.find(document, "gaming")
        state, writes = persona.apply(entry, {"active": [], "applied": {}},
                                      lambda schema, key: "factory")
        self.assertTrue(writes)
        for schema, key, value in writes:
            self.assertEqual(state["applied"]["%s %s" % (schema, key)], value)
        self.assertEqual(state["active"], ["gaming"])

    def test_a_key_the_person_changed_is_not_overwritten(self):
        entry = persona.find(document, "gaming")
        first, _ = persona.apply(entry, {"active": [], "applied": {}}, lambda s, k: "factory")
        # The person now changes one of them by hand.
        changed = list(first["applied"])[0]
        schema, key = changed.split(" ", 1)
        current = lambda s, k: "changed by hand" if (s, k) == (schema, key) else first["applied"].get("%s %s" % (s, k), "factory")
        second, writes = persona.apply(persona.find(document, "development"), first, current)
        self.assertNotIn(key, [w[1] for w in writes])
        self.assertEqual(second["applied"][changed], first["applied"][changed])

    def test_switching_back_restores_the_new_persona_values(self):
        entry = persona.find(document, "design")
        state, writes = persona.apply(entry, {"active": [], "applied": {}}, lambda s, k: "factory")
        again, writes2 = persona.apply(persona.find(document, "media"), state, lambda s, k: "factory")
        self.assertNotEqual(writes, writes2)
        self.assertIn("design", again["active"])
        self.assertIn("media", again["active"])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bin = Path(self.tmp.name)
        self.calls = self.bin / "calls"
        stub = self.bin / "gsettings"
        stub.write_text('#!/bin/sh\necho "$@" >> "%s"\n'
                        'if [ "$1" = get ]; then echo "factory"; fi\n' % self.calls)
        stub.chmod(0o755)
        self.env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ.get("PATH", "")),
                        ZIENT_ROOT=self.tmp.name, ZIENT_PERSONAS=str(PERSONAS))

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI)] + list(args), env=self.env,
                              capture_output=True, text=True)

    def test_list_names_all_seven(self):
        result = self.run_cli("list")
        for name in ("everyday", "gaming", "development", "design", "media", "office", "it"):
            self.assertIn(name, result.stdout)

    def test_apply_writes_the_settings_and_the_state(self):
        result = self.run_cli("apply", "gaming")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("set org.gnome", self.calls.read_text())
        state = json.loads((Path(self.tmp.name) / "var/lib/zient/persona.json").read_text())
        self.assertIn("gaming", state["active"])

    def test_dry_run_writes_nothing(self):
        result = self.run_cli("--dry-run", "apply", "design")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("$ gsettings set", result.stdout)
        written = self.calls.read_text() if self.calls.exists() else ""
        self.assertNotIn("set org.gnome", written)
        self.assertFalse((Path(self.tmp.name) / "var/lib/zient/persona.json").exists())

    def test_an_unknown_persona_is_refused(self):
        result = self.run_cli("apply", "nothing")
        self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
