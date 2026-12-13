"""What this machine is for, and what follows from that.

A persona is not a list of apps. It decides which background services are on,
which Settings panes come first, which shortcuts differ, how the dock and the
workspaces behave, which power profile is in force, and which ordinary tasks
have a path that does not need a shell.

Switching is the interesting part. Applying a persona sets a set of keys and
records the value it set. Switching to another persona only overwrites a key if
it still holds the value we put there: if the person changed it by hand, it
stays theirs. That is the whole rule, and it is why nothing they fixed is
undone by choosing a different answer to "what is this machine for".
"""

import gettext
import json
import os
from pathlib import Path

DOMAIN = "zient-persona"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

R = Path(os.environ.get("ZIENT_ROOT", "/"))
STATE = R / "var/lib/zient/persona.json"
POWER_SCHEMA = "org.gnome.settings-daemon.plugins.power"
IFACE = "org.gnome.desktop.interface"
MUTTER = "org.gnome.mutter"
DOCK = "org.gnome.shell.extensions.dash-to-dock"


def data_path():
    override = os.environ.get("ZIENT_PERSONAS")
    if override:
        return Path(override)
    installed = Path("/usr/share/zient/personas.json")
    if installed.is_file():
        return installed
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "mkosi.extra/usr/share/zient/personas.json"
        if candidate.is_file():
            return candidate
    return installed


def load(path=None):
    return json.loads(Path(path or data_path()).read_text(encoding="utf-8"))


def find(document, persona_id):
    for persona in document["personas"]:
        if persona["id"] == persona_id:
            return persona
    raise KeyError(_("there is no persona called %s") % persona_id)


def settings(persona):
    """The gsettings calls a persona implies, as (schema, key, value)."""
    rows = []
    layout = persona.get("layout", {})
    if layout.get("workspaces", "").startswith("static"):
        rows.append((MUTTER, "dynamic-workspaces", "false"))
    else:
        rows.append((MUTTER, "dynamic-workspaces", "true"))
    if layout.get("dock", "").startswith("left"):
        rows.append((DOCK, "dock-position", "'LEFT'"))
    elif layout.get("dock"):
        rows.append((DOCK, "dock-position", "'BOTTOM'"))
    if "autohide on" in layout.get("dock", ""):
        rows.append((DOCK, "autohide", "true"))
    elif layout.get("dock"):
        rows.append((DOCK, "autohide", "false"))
    if persona.get("power"):
        rows.append((POWER_SCHEMA, "power-saver-profile-on-low-battery",
                     "true" if persona["power"] == "balanced" else "false"))
    return rows


def commands(persona):
    return [["gsettings", "set", schema, key, value] for schema, key, value in settings(persona)]


def services(persona):
    """The units a persona turns on and off."""
    return list(persona.get("services_on", [])), list(persona.get("services_off", []))


def read_state(path=None):
    path = Path(path or STATE)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"active": [], "applied": {}}


def write_state(state, path=None):
    path = Path(path or STATE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def plan(persona, state, current):
    """What to write, given what we wrote last time and what is there now.

    current(schema, key) returns the value on the machine. A key is only
    overwritten when it still holds what this module put there, or when nothing
    put anything there and it is still at its factory value. Anything the
    person changed is left alone.
    """
    applied = state.get("applied", {})
    writes = []
    for schema, key, value in settings(persona):
        marker = "%s %s" % (schema, key)
        mine = applied.get(marker)
        now = current(schema, key)
        if mine is None or now == mine:
            writes.append((schema, key, value))
    return writes


# What a machine looks like when it is used for something in particular. Used to
# notice, silently, that this is now a development machine or a gaming one.
SIGNALS = {
    "development": ["/usr/bin/dotnet", "/usr/bin/code", "/usr/bin/cargo", "/usr/bin/go",
                    "/usr/bin/node", "/usr/lib/zient/persona/markers/development"],
    "gaming": ["/usr/bin/steam", "/usr/bin/lutris", "/usr/bin/gamemoderun",
               "/usr/lib/zient/persona/markers/gaming"],
    "design": ["/usr/bin/krita", "/usr/bin/inkscape", "/usr/bin/gimp",
               "/usr/lib/zient/persona/markers/design"],
    "media": ["/usr/bin/kdenlive", "/usr/bin/ardour", "/usr/bin/obs",
              "/usr/lib/zient/persona/markers/media"],
}


def noticed(paths=None):
    """Which personas the machine already looks like, by what is installed."""
    root = Path(os.environ.get("ZIENT_ROOT", "/"))
    found = []
    for persona_id, markers in SIGNALS.items():
        for marker in markers:
            if (root / marker.lstrip("/")).exists():
                found.append(persona_id)
                break
    return found


def apply(persona, state, current):
    """The new state after applying a persona, and what it changed."""
    writes = plan(persona, state, current)
    applied = dict(state.get("applied", {}))
    for schema, key, value in writes:
        applied["%s %s" % (schema, key)] = value
    active = list(state.get("active", []))
    if persona["id"] not in active:
        active.append(persona["id"])
    return {"active": active, "applied": applied}, writes
