"""A clean front end over KDE Connect.

The transport is KDE Connect, because it exists and works; there is no Zient
companion app and this module does not pretend there is one. What it adds is a
front end that says what state the phone is in, sends a file without a
five-step dance, turns on the plugins that make the phone a remote, and shows
phone notifications with Arabic reading the right way round.
"""

import gettext
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

DOMAIN = "zient-phone"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

_text_dir = Path(__file__).resolve().parent.parent / "text"
if str(_text_dir) not in sys.path:
    sys.path.insert(0, str(_text_dir))
import zienttext as text  # noqa: E402

DEVICE_LINE = re.compile(r"^-\s+(?P<name>.+?):\s+(?P<id>[A-Za-z0-9_\-]+)\s*(?P<rest>.*)$")

# The three things a person actually wants from their phone, and the KDE Connect
# plugin each one needs. Names taken from the upstream plugin list.
PLUGINS = {
    "send-files": ("share", _("send a file to the phone and back")),
    "notifications": ("notifications", _("see the phone's notifications on the screen")),
    "remote": ("mousepad", _("use the phone as a touchpad")),
    "remote-keyboard": ("remotekeyboard", _("type on the machine from the phone")),
}


def parse_devices(output):
    """Read `kdeconnect-cli -l`. The format is upstream's, not ours."""
    devices = []
    for line in (output or "").splitlines():
        match = DEVICE_LINE.match(line.strip())
        if not match:
            continue
        rest = match.group("rest") or ""
        devices.append({
            "name": match.group("name").strip(),
            "id": match.group("id"),
            "paired": "(paired" in rest,
            "reachable": "reachable" in rest,
            "via": rest.split("via ", 1)[1].strip() if "via " in rest else None,
            "direction": text.base_direction(match.group("name").strip()),
        })
    return devices


def state_words(device):
    if device["paired"] and device["reachable"]:
        return _("connected now")
    if device["reachable"]:
        return _("in reach, not paired yet")
    if device["paired"]:
        return _("paired, not in reach")
    return _("not paired")


def choose_device(devices, wanted=None):
    """The phone to act on, refusing to guess between two."""
    if wanted:
        for device in devices:
            if device["id"] == wanted or device["name"].lower() == wanted.lower():
                return device
        raise KeyError(_("no device called %s") % wanted)
    usable = [d for d in devices if d["paired"] and d["reachable"]]
    if len(usable) == 1:
        return usable[0]
    if not usable:
        raise LookupError(_("no phone is connected right now; open KDE Connect on the phone and try again"))
    raise LookupError(_("more than one phone is connected: %s")
                      % ", ".join(d["name"] for d in usable))


def cli_available(kdeconnect_cli="kdeconnect-cli"):
    return shutil.which(kdeconnect_cli) is not None


def devices_command():
    return ["kdeconnect-cli", "--list-devices"]


def pair_command(device):
    return ["kdeconnect-cli", "--pair", "--device", device["id"]]


def unpair_command(device):
    return ["kdeconnect-cli", "--unpair", "--device", device["id"]]


def share_command(device, path):
    return ["kdeconnect-cli", "--share", str(path), "--device", device["id"]]


def ping_command(device):
    return ["kdeconnect-cli", "--ping", "--device", device["id"]]


def ring_command(device):
    return ["kdeconnect-cli", "--ring", "--device", device["id"]]


def daemon_running(pidof=None):
    """Is the KDE Connect daemon up? The front end cannot work without it."""
    runner = pidof or (lambda name: subprocess.run(["pidof", name], capture_output=True).returncode == 0)
    return runner("kdeconnectd")


def plugin_names(needs=None):
    return [PLUGINS[need][0] for need in (needs or PLUGINS)]


def plugin_lines(needs=None):
    return ["%-14s %s" % (PLUGINS[need][0], PLUGINS[need][1]) for need in (needs or PLUGINS)]


# --- notifications ----------------------------------------------------------
def format_notification(app_name, title, body, when=None):
    """One phone notification, with the direction its text actually reads.

    This is the part that is usually broken: an Arabic notification in a
    left-to-right window comes out with its punctuation at the wrong end.
    """
    title = (title or "").strip()
    body = (body or "").strip()
    direction = text.direction_for_body(title + "\n" + body)
    return {"app": app_name or "", "title": title, "body": body,
            "direction": direction,
            "when": when}


def notification_lines(notification, width=60):
    """The lines a notification viewer shows, wrapped and marked for direction."""
    mark = "\u200f" if notification["direction"] == "rtl" else ""
    lines = ["%s%s" % (mark, notification["title"] or notification["app"] or _("notification"))]
    for chunk in _wrap(notification["body"], width):
        lines.append("  " + mark + chunk)
    if notification.get("app"):
        lines.append("  " + _("from %s") % notification["app"])
    return lines


def _wrap(text_value, width):
    words = (text_value or "").split()
    lines, current = [], ""
    for word in words:
        if len(current) + len(word) + 1 > width and current:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)
    return lines


def run(argv):
    return subprocess.run(argv, capture_output=True, text=True)
