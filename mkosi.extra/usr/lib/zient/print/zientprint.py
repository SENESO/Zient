"""Printers, without a terminal and without a driver hunt.

CUPS does the work; this module is the part that decides what to ask it and how
to read the answer. Everything here builds a command or parses one line of
lpstat output, so it can be tested on a machine with no printer attached and no
CUPS running.

The two printers a person actually has are a network printer that avahi finds
on its own, and one they know the address of. Both are here.
"""

import gettext
import os
import re
import subprocess
from pathlib import Path

DOMAIN = "zient-print"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

# A printer line from `lpstat -p -d`: "printer HP_LaserJet is idle.  enabled..."
PRINTER_LINE = re.compile(r"^printer (?P<name>\S+) (?:is|now) (?P<state>[^.]+)")


def parse_printers(text):
    """The printers lpstat knows, with whether each one is taking jobs."""
    printers = []
    for line in text.splitlines():
        match = PRINTER_LINE.match(line.strip())
        if not match:
            continue
        state = match.group("state").strip()
        printers.append({
            "name": match.group("name"),
            "state": state,
            "ready": "disabled" not in state and "idle" in state,
        })
    return printers


def parse_default(text):
    """The default printer, from `lpstat -d`."""
    for line in text.splitlines():
        if "default destination:" in line.lower() or "system default destination:" in line.lower():
            return line.split(":", 1)[1].strip()
    return None


def network_uri(address):
    """What to hand lpadmin for a printer at an address.

    People know an address, not a URI scheme. IPP over IPPS is what every
    printer made in the last fifteen years speaks, so that is what an address
    becomes unless it already says otherwise.
    """
    address = address.strip()
    if re.match(r"^(ipp|ipps|ipp14|socket|usb|lpd|smb)://", address):
        return address
    if ":" in address:
        host, _, port = address.partition(":")
        return "ipps://%s:%s/ipp/print" % (host, port)
    return "ipps://%s/ipp/print" % address


def add_commands(name, address, location=None):
    """The lpadmin call that adds a printer, and makes it the default."""
    command = ["lpadmin", "-p", name, "-E", "-v", network_uri(address), "-m", "everywhere"]
    if location:
        command += ["-L", location]
    return [command, ["lpadmin", "-d", name]]


def test_page(name):
    """Print a page that says which printer it came from."""
    return ["lp", "-d", name, "-t", "Zient test page", "-"]


def state_commands():
    return [["lpstat", "-p", "-d"], ["lpstat", "-o"]]


def run(command, input_text=None, dry_run=False):
    if dry_run:
        print("$ " + " ".join(command))
        return 0, ""
    result = subprocess.run(command, capture_output=True, text=True, input=input_text)
    return result.returncode, (result.stdout or "") + (result.stderr or "")
