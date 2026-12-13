"""One place that knows what a keyboard shortcut is.

Every Zient app asks here instead of hard-coding a key, so switching from the
Windows profile to the Mac one changes all of them at once. The desktop side
lives in /etc/dconf/db/local.d, written from the same profiles.
"""

import gettext
import json
import os
from pathlib import Path

DOMAIN = "zient-keys"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

def _profile_dir():
    """The profiles, wherever they are: installed, or in a source checkout."""
    if os.environ.get("ZIENT_KEYS_DIR"):
        return Path(os.environ["ZIENT_KEYS_DIR"])
    installed = Path("/usr/share/zient/keys/profiles")
    if installed.is_dir():
        return installed
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "mkosi.extra/usr/share/zient/keys/profiles"
        if candidate.is_dir():
            return candidate
    return installed


PROFILE_DIR = _profile_dir()
PROFILE_FILE = Path(os.environ.get("ZIENT_KEYS_PROFILE", "/etc/zient/keys-profile"))
DEFAULT_PROFILE = "windows"

# GTK wants the modifiers spelled its own way, and the two names differ enough
# to be worth one table instead of a guess at every call site.
GTK_MODIFIERS = {"Ctrl": "<Primary>", "Cmd": "<Primary>", "Super": "<Super>",
                 "Alt": "<Alt>", "Shift": "<Shift>"}
GTK_KEYS = {"Comma": "comma", "Period": "period", "Plus": "plus", "Minus": "minus",
            "Question": "question", "Escape": "Escape", "Delete": "Delete",
            "BackSpace": "BackSpace", "Left": "Left", "Right": "Right",
            "Up": "Up", "Down": "Down", "Print": "Print", "Tab": "Tab"}


def profiles():
    return sorted(path.stem for path in PROFILE_DIR.glob("*.json"))


def load(name=None):
    name = name or current()
    path = PROFILE_DIR / ("%s.json" % name)
    if not path.exists():
        raise ValueError(_("there is no shortcut profile called %s") % name)
    profile = json.loads(path.read_text(encoding="utf-8"))
    if profile.get("schema") != 1:
        raise ValueError(_("the %s profile is not version 1") % name)
    return profile


def current():
    """Which profile is in force. A missing file means the default, not an error."""
    try:
        name = PROFILE_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_PROFILE
    return name or DEFAULT_PROFILE


def accel(action, profile=None):
    """The shortcut for one action, in the spelling our profiles use."""
    data = load(profile)
    for section in ("app", "desktop"):
        if action in data.get(section, {}):
            return data[section][action]
    raise KeyError(_("no shortcut is defined for %s") % action)


def gtk_accel(action, profile=None):
    """The same shortcut in the spelling GTK's accelerator parser wants."""
    return to_gtk(accel(action, profile))


def to_gtk(combination):
    parts = combination.split("+")
    out = []
    for part in parts[:-1]:
        out.append(GTK_MODIFIERS.get(part, "<%s>" % part))
    last = parts[-1]
    out.append(GTK_KEYS.get(last, last.lower() if len(last) == 1 else last))
    return "".join(out)


def menu(model, profile=None):
    """Fill a menu description's accelerators from the profile.

    The model is plain data: [{"label": "File", "items": [{"action": ..., "label": ...}]}]
    so the menus can be checked without a window.
    """
    filled = []
    for menu_entry in model:
        items = []
        for item in menu_entry["items"]:
            entry = dict(item)
            if item.get("action"):
                try:
                    entry["accel"] = gtk_accel(item["action"], profile)
                    entry["keys"] = accel(item["action"], profile)
                except KeyError:
                    entry["accel"] = None
                    entry["keys"] = None
            items.append(entry)
        filled.append({"label": menu_entry["label"], "items": items})
    return filled


# The desktop side: which GNOME keybinding each desktop action drives, and what
# it runs when it needs a command.
DESKTOP_BINDINGS = {
    "desktop.show-desktop": {"schema": "org.gnome.desktop.wm.keybindings", "key": "show-desktop"},
    "desktop.run": {"schema": "org.gnome.desktop.wm.keybindings", "key": "panel-run-dialog"},
    "desktop.lock": {"schema": "org.gnome.desktop.screensaver", "key": "lock"},
    "desktop.snap-left": {"schema": "org.gnome.mutter.keybindings", "key": "toggle-tiled-left"},
    "desktop.snap-right": {"schema": "org.gnome.mutter.keybindings", "key": "toggle-tiled-right"},
    "desktop.snap-up": {"schema": "org.gnome.desktop.wm.keybindings", "key": "maximize"},
    "desktop.snap-down": {"schema": "org.gnome.desktop.wm.keybindings", "key": "unmaximize"},
    "desktop.switch-apps": {"schema": "org.gnome.desktop.wm.keybindings", "key": "switch-applications"},
    "desktop.close-window": {"schema": "org.gnome.desktop.wm.keybindings", "key": "close"},
    # Our own tool, so Print gives a region, an annotation bar and OCR.
    "desktop.screenshot": {"custom": "zient-shot", "command": "zient-shot region"},
    # These two need a command, so they are custom keybindings in dconf.
    "desktop.files": {"custom": "zient-files-open", "command": "nautilus --new-window"},
    "desktop.system-monitor": {"custom": "zient-system-monitor", "command": "zient-system-monitor"},
}

CUSTOM_PREFIX = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"


def dconf_text(profile=None):
    """The dconf fragment that makes a profile real on the desktop."""
    data = load(profile)
    lines = ["# Written by zient-keys from /usr/share/zient/keys/profiles/%s.json" % data["profile"],
             "[org/gnome/desktop/wm/keybindings]"]
    for action, binding in DESKTOP_BINDINGS.items():
        if "schema" not in binding:
            continue
        if binding["schema"] == "org.gnome.desktop.wm.keybindings":
            lines.append("%s=['%s']" % (binding["key"], to_dconf(data["desktop"][action])))
    lines += ["", "[org.gnome.desktop.screensaver]",
              "lock=['%s']" % to_dconf(data["desktop"]["desktop.lock"]),
              "", "[org.gnome.mutter/keybindings]",
              "toggle-tiled-left=['%s']" % to_dconf(data["desktop"]["desktop.snap-left"]),
              "toggle-tiled-right=['%s']" % to_dconf(data["desktop"]["desktop.snap-right"]),
              "", "[org.gnome.shell/keybindings]",
              "show-screenshot-ui=['%s']" % to_dconf(data["desktop"]["desktop.screenshot"]),
              "", "[org.gnome.settings-daemon.plugins.media-keys]"]

    custom = [action for action, binding in DESKTOP_BINDINGS.items() if "custom" in binding]
    paths = "".join("'%s%s/', " % (CUSTOM_PREFIX, DESKTOP_BINDINGS[a]["custom"]) for a in custom)
    lines.append("custom-keybindings=[%s]" % paths.rstrip(", "))
    for action in custom:
        binding = DESKTOP_BINDINGS[action]
        lines += ["",
                  "[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/%s]" % binding["custom"],
                  "name='%s'" % binding["custom"],
                  "command='%s'" % binding["command"],
                  "binding='%s'" % to_dconf(data["desktop"][action])]
    return "\n".join(lines) + "\n"


DCONF_MODIFIERS = {"Ctrl": "Primary", "Cmd": "Primary", "Super": "Super",
                   "Alt": "Alt", "Shift": "Shift"}


def to_dconf(combination):
    """dconf wants <Primary><Shift>Escape, not Ctrl+Shift+Escape."""
    parts = combination.split("+")
    mods = "".join("<%s>" % DCONF_MODIFIERS.get(part, part) for part in parts[:-1])
    last = parts[-1]
    return mods + (last.lower() if len(last) == 1 else last)
