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
            "Up": "Up", "Down": "Down", "Print": "Print", "Tab": "Tab",
            "Backtick": "grave", "Space": "space", "Return": "Return"}


def profiles():
    return sorted(path.stem for path in PROFILE_DIR.glob("*.json"))


def load(name=None):
    name = name or current()
    path = PROFILE_DIR / ("%s.json" % name)
    if not path.exists():
        raise ValueError(_("there is no shortcut profile called %s") % name)
    profile = json.loads(path.read_text(encoding="utf-8"))
    if profile.get("schema") not in (1, 2):
        raise ValueError(_("the %s profile is not a version this build understands") % name)
    return profile


def unavailable(profile=None):
    """The actions this profile names but the desktop cannot deliver, and why.

    Kept beside the bindings rather than left out, so the settings page can
    show the key and say what is missing instead of silently omitting a
    shortcut someone expects to find.
    """
    return dict(load(profile).get("unavailable", {}))


def everything(profile=None):
    """Every binding in a profile, in one list, for the settings page.

    [{"action", "keys", "status", "reason", "scope"}] where status is
    "implemented" or "unavailable". Nothing that a profile mentions is left
    out: a key that does nothing has to be visible as such.
    """
    data = load(profile)
    rows = []
    for scope in ("app", "desktop"):
        for action, keys in data.get(scope, {}).items():
            rows.append({"action": action, "keys": keys, "status": "implemented",
                         "reason": "", "scope": scope})
    for action, reason in data.get("unavailable", {}).items():
        rows.append({"action": action, "keys": "", "status": "unavailable",
                     "reason": reason, "scope": "desktop"})
    return rows


def conflicts(profile=None):
    """Keys bound to more than one action within the same scope.

    App shortcuts and desktop shortcuts are separate worlds: Ctrl+Comma can
    mean "preferences" inside our apps and something else on the desktop
    without either being wrong.
    """
    data = load(profile)
    seen = {}
    for scope in ("app", "desktop"):
        for action, keys in data.get(scope, {}).items():
            seen.setdefault((scope, keys), []).append(action)
    return {key: actions for key, actions in seen.items() if len(actions) > 1}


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


# Which GNOME keybinding each desktop action drives, or what it runs when it
# needs a command. Every action in a profile's "desktop" section has to appear
# here: an action with no entry would be a key the settings page offers and the
# desktop ignores. "shell-default" means GNOME already does it and we only
# record the key.
DESKTOP_BINDINGS = {
    "desktop.search": {"shell-default": True},
    "desktop.task-view": {"schema": "org.gnome.shell.keybindings", "key": "toggle-overview"},
    "desktop.displays": {"schema": "org.gnome.mutter.keybindings", "key": "switch-monitor"},
    "desktop.workspace-left": {"schema": "org.gnome.desktop.wm.keybindings",
                               "key": "switch-to-workspace-left"},
    "desktop.workspace-right": {"schema": "org.gnome.desktop.wm.keybindings",
                                "key": "switch-to-workspace-right"},
    "desktop.minimize": {"schema": "org.gnome.desktop.wm.keybindings", "key": "minimize"},
    "desktop.window-cycle": {"schema": "org.gnome.desktop.wm.keybindings", "key": "switch-group"},
    "desktop.settings": {"custom": "zient-settings", "command": "gnome-control-center"},
    "desktop.screenshot-region": {"custom": "zient-shot-region", "command": "zient-shot region"},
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
    "desktop.app-1": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-1"},
    "desktop.app-2": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-2"},
    "desktop.app-3": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-3"},
    "desktop.app-4": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-4"},
    "desktop.app-5": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-5"},
    "desktop.app-6": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-6"},
    "desktop.app-7": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-7"},
    "desktop.app-8": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-8"},
    "desktop.app-9": {"schema": "org.gnome.shell.keybindings", "key": "switch-to-application-9"},
}

CUSTOM_PREFIX = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"


def dconf_text(profile=None):
    """The dconf fragment that makes a profile real on the desktop.

    Grouped by schema, in the order the bindings were declared, so the output
    is stable and diffable. Actions with "shell-default" are left out: GNOME
    already does them, and writing our own copy would be a second opinion.
    """
    data = load(profile)
    desktop = data["desktop"]
    groups = {}
    custom = []
    for action, binding in DESKTOP_BINDINGS.items():
        if action not in desktop:
            continue
        if "schema" in binding:
            groups.setdefault(binding["schema"], []).append(
                "%s=['%s']" % (binding["key"], to_dconf(desktop[action])))
        elif "custom" in binding:
            custom.append((binding["custom"], binding["command"], desktop[action]))

    lines = ["# Written by zient-keys from /usr/share/zient/keys/profiles/%s.json"
             % data["profile"]]
    for schema, entries in groups.items():
        lines += ["", "[%s]" % schema.replace(".", "/")] + entries
    if custom:
        lines += ["", "[org/gnome/settings-daemon/plugins/media-keys]",
                  "custom-keybindings=[%s]"
                  % ", ".join("'%s%s/'" % (CUSTOM_PREFIX, name) for name, _c, _k in custom)]
        for name, command, keys in custom:
            lines += ["",
                      "[org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/%s]" % name,
                      "name='%s'" % name,
                      "command='%s'" % command,
                      "binding='%s'" % to_dconf(keys)]
    return "\n".join(lines) + "\n"


DCONF_MODIFIERS = {"Ctrl": "Primary", "Cmd": "Primary", "Super": "Super",
                   "Alt": "Alt", "Shift": "Shift"}
DCONF_KEYS = {"Comma": "comma", "Period": "period", "Plus": "plus", "Minus": "minus",
              "Question": "question", "Backtick": "grave", "Space": "space",
              "Return": "Return", "Delete": "Delete", "BackSpace": "BackSpace"}


def to_dconf(combination):
    """dconf wants <Primary><Shift>Escape, not Ctrl+Shift+Escape."""
    parts = combination.split("+")
    mods = "".join("<%s>" % DCONF_MODIFIERS.get(part, part) for part in parts[:-1])
    last = parts[-1]
    return mods + DCONF_KEYS.get(last, last.lower() if len(last) == 1 else last)
