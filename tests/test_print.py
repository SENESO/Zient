"""Printers: the commands, and the reading of what CUPS says.

There is no CUPS on this machine and no printer, so what is tested is exactly
what this repository decides: which lpadmin call adds a printer, what an
address becomes, and how lpstat's answer is read. That CUPS then prints is
CUPS's job, and it is not claimed here.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXTRA = ROOT / "mkosi.extra"
DIR = EXTRA / "usr/lib/zient/print"
CLI = DIR / "zient-print"

sys.path.insert(0, str(DIR))
import zientprint as printer  # noqa: E402

LPSTAT = """printer HP_LaserJet is idle.  enabled since Sat 13 Dec 2026
printer Office is disabled since Sat 13 Dec 2026 -
\tsystem default destination: HP_LaserJet
"""


class Reading(unittest.TestCase):
    def test_parses_printers_and_which_one_takes_jobs(self):
        found = printer.parse_printers(LPSTAT)
        self.assertEqual([entry["name"] for entry in found], ["HP_LaserJet", "Office"])
        self.assertTrue(found[0]["ready"])
        self.assertFalse(found[1]["ready"])

    def test_parses_the_default(self):
        self.assertEqual(printer.parse_default(LPSTAT), "HP_LaserJet")

    def test_no_default_is_none(self):
        self.assertIsNone(printer.parse_default("no system default destination\n"))

    def test_noise_is_ignored(self):
        self.assertEqual(printer.parse_printers("lpstat: No destinations added.\n"), [])


class Addresses(unittest.TestCase):
    def test_a_hostname_becomes_driverless_ipps(self):
        self.assertEqual(printer.network_uri("printer.local"), "ipps://printer.local/ipp/print")

    def test_a_host_and_port_keeps_the_port(self):
        self.assertEqual(printer.network_uri("10.0.0.5:631"), "ipps://10.0.0.5:631/ipp/print")

    def test_a_full_uri_is_left_alone(self):
        self.assertEqual(printer.network_uri("socket://10.0.0.9:9100"),
                         "socket://10.0.0.9:9100")

    def test_adding_a_printer_makes_it_the_default(self):
        commands = printer.add_commands("Office", "10.0.0.5", "Second floor")
        self.assertEqual(commands[0][:4], ["lpadmin", "-p", "Office", "-E"])
        self.assertIn("ipps://10.0.0.5/ipp/print", commands[0])
        self.assertIn("everywhere", commands[0])
        self.assertIn("Second floor", commands[0])
        self.assertEqual(commands[1], ["lpadmin", "-d", "Office"])


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.bin = Path(self.tmp.name)
        self.calls = self.bin / "calls"
        for name, body in (("lpstat", 'if [ "$1" = "-o" ]; then exit 0; fi\n'
                                     'echo "printer HP is idle.  enabled since now"\n'
                                     'echo "system default destination: HP"\n'),
                           ("lpadmin", "exit 0\n"), ("lp", "exit 0\n")):
            stub = self.bin / name
            stub.write_text('#!/bin/sh\necho "%s $*" >> "%s"\n%s' % (name, self.calls, body))
            stub.chmod(0o755)
        self.env = dict(os.environ, PATH="%s:%s" % (self.bin, os.environ.get("PATH", "")))

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(CLI)] + list(args), env=self.env,
                              capture_output=True, text=True)

    def test_list_marks_the_default(self):
        result = self.run_cli("list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("* HP", result.stdout)

    def test_add_writes_both_lpadmin_calls(self):
        result = self.run_cli("add", "Office", "10.0.0.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls.read_text()
        self.assertIn("lpadmin -p Office -E -v ipps://10.0.0.5/ipp/print", calls)
        self.assertIn("lpadmin -d Office", calls)

    def test_test_page_goes_to_the_default_printer(self):
        result = self.run_cli("test")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("lp -d HP", self.calls.read_text())

    def test_jobs_says_when_nothing_is_waiting(self):
        result = self.run_cli("jobs")
        self.assertEqual(result.returncode, 0)
        self.assertIn("nothing is waiting", result.stdout)


if __name__ == "__main__":
    unittest.main()
