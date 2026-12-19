"""The decisions behind Settings, without any widgets.

A pane is in the sidebar only when there is something real behind it: a row that
opens an empty pane is worse than a row that is not there. This module says
which panes exist and reads what they show - the wireless radio and its
networks from NetworkManager, and the local account the sidebar carries at its
top. The GTK window (zient-settings) only draws these answers.
"""

import gettext
import os
import pwd
import subprocess
from pathlib import Path

DOMAIN = "zient-settings"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

NMCLI = os.environ.get("ZIENT_NMCLI", "nmcli")

# The panes that exist, in the order the reference puts them. Each entry is
# (key, title). A pane is added here only in the change that makes it work.
# Screen Time and Siri are not here and will not be: there is nothing behind
# them on this image, and the reference's row list is not the target - its
# layout is.
PANES = [
    ("wifi", _("Wi-Fi")),
    ("appearance", _("Appearance")),
    ("displays", _("Displays")),
    ("sound", _("Sound")),
    ("notifications", _("Notifications")),
    ("network", _("Network")),
]

ACCOUNT_LABEL = _("Zient Account")

GSETTINGS = os.environ.get("ZIENT_GSETTINGS", "gsettings")
INTERFACE = "org.gnome.desktop.interface"
BACKGROUND = "org.gnome.desktop.background"
NOTIFICATIONS = "org.gnome.desktop.notifications"
NOTIFICATIONS_APP = "org.gnome.desktop.notifications.application"

# The theme each appearance mode wears. Dark is the theme this build ships;
# light is the light theme the image already carries, so switching does not
# leave the person on a half-drawn desktop.
THEME_FOR_MODE = {
    "dark": ("prefer-dark", "MacTahoe-Dark"),
    "light": ("default", "WhiteSur-Light"),
}

# The accent colours, in the reference's order. The reference's list is
# Multicolor, Blue, Purple, Pink, Red, Orange, Yellow, Green, Graphite; GNOME has
# no multicolour accent - its accent is one colour, chosen here - so the eight
# that exist are laid out in the reference's order and the two names that are
# ours (teal, slate) take the places of the two that are not (multicolour, the
# first, and graphite, the last). See docs/decisions.md: a swatch is offered
# because there is a setting behind it, not because the reference has a slot.
ACCENTS = ["blue", "purple", "pink", "red", "orange", "yellow", "green", "teal", "slate"]
ACCENT_COLOURS = {
    "blue": "#0A84FF", "teal": "#00C7BE", "green": "#30D158", "yellow": "#FFD60A",
    "orange": "#FF9F0A", "red": "#FF453A", "pink": "#FF375F", "purple": "#BF5AF2",
    "slate": "#8E8E93",
}


def _run(args, run=subprocess.run):
    """One command's stdout, or "" - a settings window must never crash on a
    missing daemon."""
    try:
        result = run(args, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout or ""


def wifi_radio(run=subprocess.run):
    """"enabled", "disabled", or "unknown" when NetworkManager will not say."""
    answer = _run([NMCLI, "radio", "wifi"], run).strip()
    return answer or "unknown"


def wifi_enabled(run=subprocess.run):
    return wifi_radio(run) == "enabled"


def general_state(run=subprocess.run):
    answer = _run([NMCLI, "-t", "-e", "no", "-f", "STATE", "general"], run).strip()
    return answer or "unknown"


def active_ssid(run=subprocess.run):
    """The network the wireless device is on, or None."""
    for line in _run([NMCLI, "-t", "-e", "no", "-f", "ACTIVE,SSID", "device", "wifi"],
                     run).splitlines():
        active, _, ssid = line.partition(":")
        if active.strip() == "yes" and ssid.strip():
            return ssid.strip()
    return None


def status_sentence(run=subprocess.run):
    """What the row under the switch says. Three answers, never a guess."""
    if wifi_radio(run) == "disabled":
        return _("Off")
    ssid = active_ssid(run)
    if ssid:
        return _("Connected to %s") % ssid
    if general_state(run) == "connected":
        return _("Connected by cable")
    return _("Not connected")


def known_networks(run=subprocess.run):
    """The wireless connections this machine has been told about, by name."""
    names = []
    for line in _run([NMCLI, "-t", "-e", "no", "-f", "NAME,TYPE", "connection", "show"],
                     run).splitlines():
        name, _, kind = line.rpartition(":")
        if kind.strip() == "802-11-wireless" and name.strip():
            names.append(name.strip())
    return names


def other_networks(run=subprocess.run):
    """The access points in range: (ssid, signal 0-100, secured).

    Read from the device's own list, which is what the person is looking for
    when they open this pane. A hidden network has no name and is not shown: a
    blank row with a signal bar is not something anyone can choose.
    """
    found = []
    seen = set()
    for line in _run([NMCLI, "-t", "-e", "no", "-f", "IN-USE,SSID,SIGNAL,SECURITY",
                      "device", "wifi", "list"], run).splitlines():
        parts = line.split(":")
        if len(parts) < 4:
            continue
        in_use, ssid, signal, security = parts[0], parts[1], parts[2], ":".join(parts[3:])
        ssid = ssid.strip()
        if not ssid or ssid in seen:
            continue
        seen.add(ssid)
        try:
            strength = int(signal.strip())
        except ValueError:
            strength = 0
        found.append((ssid, strength, bool(security.strip()) and security.strip() != "--"))
    found.sort(key=lambda item: -item[1])
    return found


def _setting(schema, key, run=subprocess.run):
    """One gsettings value, unquoted. "" when the schema or key is absent."""
    answer = _run([GSETTINGS, "get", schema, key], run).strip()
    return answer.strip().strip("'")


def _write_setting(schema, key, value, run=subprocess.run):
    run([GSETTINGS, "set", schema, key, value], capture_output=True, text=True, timeout=10)


def wired_devices(run=subprocess.run):
    """The wired devices NetworkManager knows, and what each one is doing."""
    out = _run([NMCLI, "-t", "-e", "no", "-f", "DEVICE,TYPE,STATE,CONNECTION",
                "device", "status"], run)
    devices = []
    for line in out.splitlines():
        parts = line.split(":")
        if len(parts) < 4 or parts[1] != "ethernet":
            continue
        devices.append({"device": parts[0], "state": parts[2], "connection": parts[3]})
    return devices


def connection_addresses(name, run=subprocess.run):
    """(address, gateway) of one connection, empty when it has none."""
    if not name:
        return "", ""
    out = _run([NMCLI, "-t", "-e", "no", "-f", "IP4.ADDRESS,IP4.GATEWAY",
                "connection", "show", name], run)
    address = gateway = ""
    for line in out.splitlines():
        key, _, value = line.partition(":")
        if key.startswith("IP4.ADDRESS"):
            address = value.split("/")[0]
        elif key.startswith("IP4.GATEWAY"):
            gateway = value
    return address, gateway


def vpn_connections(run=subprocess.run):
    """The VPN profiles that exist. An empty list is a machine with no VPN set up."""
    out = _run([NMCLI, "-t", "-e", "no", "-f", "NAME,TYPE", "connection", "show"], run)
    names = []
    for line in out.splitlines():
        name, _, kind = line.rpartition(":")
        if kind == "vpn" and name:
            names.append(name)
    return names


def notifications_enabled(run=subprocess.run):
    """Whether banners are shown at all: the switch a person calls Do Not Disturb."""
    return _setting(NOTIFICATIONS, "show-banners", run) == "true"


def set_notifications_enabled(value, run=subprocess.run):
    _write_setting(NOTIFICATIONS, "show-banners", "true" if value else "false", run)


def notifications_on_lock_screen(run=subprocess.run):
    return _setting(NOTIFICATIONS, "show-in-lock-screen", run) == "true"


def set_notifications_on_lock_screen(value, run=subprocess.run):
    _write_setting(NOTIFICATIONS, "show-in-lock-screen", "true" if value else "false", run)


def notification_apps(run=subprocess.run):
    """The applications that have a notification setting, by their own ids.

    GNOME keeps one relocatable schema per application, and this key lists the
    ones it has. An application appears here the first time it sends a
    notification, so the list is what has actually spoken, not a catalogue.
    """
    raw = _setting(NOTIFICATIONS, "application-children", run).strip("[]")
    return [part.strip().strip("'\"") for part in raw.split(",") if part.strip().strip("'\"")]


def _app_schema(app_id):
    return "%s:/org/gnome/desktop/notifications/application/%s/" % (NOTIFICATIONS_APP, app_id)


def notification_app_enabled(app_id, run=subprocess.run):
    return _setting(_app_schema(app_id), "enable", run) == "true"


def set_notification_app_enabled(app_id, value, run=subprocess.run):
    _write_setting(_app_schema(app_id), "enable", "true" if value else "false", run)


def appearance_mode(run=subprocess.run):
    """Dark or light, from the colour scheme the session is actually using."""
    scheme = _setting(INTERFACE, "color-scheme", run)
    return "dark" if scheme == "prefer-dark" else "light"


def set_appearance(mode, run=subprocess.run):
    """Both halves of one choice: the scheme, and the theme that draws it."""
    scheme, theme = THEME_FOR_MODE.get(mode, THEME_FOR_MODE["dark"])
    _write_setting(INTERFACE, "color-scheme", scheme, run)
    _write_setting(INTERFACE, "gtk-theme", theme, run)


def accent(run=subprocess.run):
    name = _setting(INTERFACE, "accent-color", run)
    return name if name in ACCENT_COLOURS else "blue"


def set_accent(name, run=subprocess.run):
    if name not in ACCENT_COLOURS:
        raise ValueError(_("there is no %s accent") % name)
    _write_setting(INTERFACE, "accent-color", name, run)


def wallpaper(run=subprocess.run):
    """The current background as a path, or None when it is not a file."""
    value = _setting(BACKGROUND, "picture-uri", run)
    if value.startswith("file://"):
        return value[len("file://"):]
    return None


def set_wallpaper(path, run=subprocess.run):
    """Set the background, and the dark-scheme one with it.

    GNOME keeps two pictures, one per scheme, and setting only the light one
    leaves a person on a dark desktop looking at the old wallpaper.
    """
    uri = path if path.startswith("file://") else "file://" + str(path)
    _write_setting(BACKGROUND, "picture-uri", uri, run)
    _write_setting(BACKGROUND, "picture-uri-dark", uri, run)


def account():
    """The local user the sidebar shows: name, and a picture if there is one."""
    try:
        entry = pwd.getpwuid(os.getuid())
    except KeyError:  # pragma: no cover - the user always exists
        return {"name": "", "detail": "", "picture": None, "initials": ""}
    full = (entry.pw_gecos or "").split(",")[0].strip()
    name = full or entry.pw_name
    initials = "".join(word[0] for word in name.split()[:2]).upper() or name[:1].upper()
    picture = None
    for candidate in (Path.home() / ".face",
                      Path("/var/lib/AccountsService/icons") / entry.pw_name):
        if candidate.is_file():
            picture = str(candidate)
            break
    return {"name": name, "detail": ACCOUNT_LABEL, "picture": picture, "initials": initials}


def pane_titles():
    return [title for _key, title in PANES]
