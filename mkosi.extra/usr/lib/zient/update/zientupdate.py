"""What an update will do, in words a person can act on.

The UI, the command line and the failure messages all come from here, so the
answer to "what is it installing and how long" is the same everywhere.
"""

import gettext
import os
import re
from pathlib import Path

DOMAIN = "zient-update"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

INST_LINE = re.compile(r"^Inst\s+(\S+)\s+\[([^\]]+)\]\s+\(([^ ]+)")
GET_LINE = re.compile(r"Need to get ([\d.,]+) ([kMG]B)")
DISK_LINE = re.compile(r"After this operation, ([\d.,]+) ([kMG]B)")

# Packages whose replacement usually means "restart to finish".
REBOOT_HINTS = ("linux-image", "linux-generic", "linux-firmware", "systemd", "libc6", "libc-bin", "dbus-daemon")

UNITS = {"kB": 1 / 1024, "MB": 1, "GB": 1024}


def _mb(value, unit):
    try:
        return float(value.replace(",", "")) * UNITS.get(unit, 1)
    except ValueError:
        return 0.0


def parse_simulate(text):
    """Read apt-get -s output. Simulation, not a transaction: nothing changes."""
    packages = []
    size_mb = 0.0
    disk_mb = 0.0
    for line in text.splitlines():
        match = INST_LINE.match(line.strip())
        if match:
            name, old, new = match.groups()
            packages.append({"name": name, "from": old, "to": new.split(")")[0]})
            continue
        match = GET_LINE.search(line)
        if match:
            size_mb = _mb(match.group(1), match.group(2))
            continue
        match = DISK_LINE.search(line)
        if match:
            disk_mb = _mb(match.group(1), match.group(2))
    reboot = any(pkg["name"].startswith(REBOOT_HINTS) for pkg in packages)
    return {
        "packages": packages,
        "count": len(packages),
        "size_mb": round(size_mb, 1),
        "disk_mb": round(disk_mb, 1),
        "reboot": reboot,
    }


def estimate_minutes(size_mb, count):
    """A rough, honest estimate: download plus dpkg time, floored at a minute.

    Deliberately crude. A number that is sometimes wrong by a minute is better
    than a progress bar with no number at all.
    """
    if count == 0:
        return 0
    minutes = size_mb / 40.0 + count / 25.0
    return max(1, int(round(minutes)))


def describe(plan):
    """The one screen a user reads before pressing the button."""
    count = plan["count"]
    if count == 0:
        return {
            "headline": _("Everything is up to date"),
            "lines": [_("No updates are waiting.")],
            "minutes": 0,
        }

    headline = _("%d update(s) ready") % count
    lines = [
        _("Download size: %s MB") % plan["size_mb"],
        _("Time needed: about %d minute(s)") % estimate_minutes(plan["size_mb"], count),
    ]
    if plan["reboot"]:
        lines.append(_("One restart is needed when it finishes."))
    lines.append(_("A snapshot is taken first, so you can go back."))
    return {"headline": headline, "lines": lines, "minutes": estimate_minutes(plan["size_mb"], count)}


# Wrapped in _() here, at definition time, so the extractor sees these strings.
# A literal that only reaches gettext through a variable is a string nobody
# translates.
FAILURE_HINTS = (
    ("No space left on device", _("there is no disk space left"),
     _("Free some space and try again. Nothing was changed.")),
    ("Could not get lock", _("another update is already running"),
     _("Wait for it to finish, then try again.")),
    ("Temporary failure resolving", _("the network is not reachable"),
     _("Check the connection and try again. Nothing was changed.")),
    ("dpkg: error", _("a package failed to install"),
     _("The previous state is saved. Use 'go back' to return to it.")),
    ("E:", _("the package manager stopped"),
     _("The previous state is saved. Use 'go back' to return to it.")),
)


def failure_advice(exit_code, output):
    """Plain words plus the one action that helps."""
    if exit_code == 0:
        return None
    for needle, cause, advice in FAILURE_HINTS:
        if needle in output:
            return {
                "headline": _("The update did not finish"),
                "cause": cause,
                "advice": advice,
                "can_roll_back": True,
            }
    return {
        "headline": _("The update did not finish"),
        "cause": _("the package manager stopped without a clear reason"),
        "advice": _("The previous state is saved. Use 'go back' to return to it."),
        "can_roll_back": True,
    }


def snapshot_available(snapshot_dir=None):
    from zientsnapshot import SNAPSHOT_DIR, list_snapshots

    return bool(list_snapshots(snapshot_dir or SNAPSHOT_DIR))
