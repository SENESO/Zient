"""Sound: the speakers and the microphone this session is using, through pactl.

pactl is the command-line front end to the session's sound server, which on this
image is PipeWire's PulseAudio layer. What it reports is what the system is
actually playing through, and a change here is the change the session makes.
Nothing here draws anything: the window asks for the devices and calls back
with a choice.
"""

import json
import shutil
import subprocess

PACTL = "pactl"


def _run(*args, timeout=5):
    return subprocess.run([PACTL, *args], capture_output=True, text=True,
                          timeout=timeout)


def available():
    return shutil.which(PACTL) is not None


def _json(*args):
    """pactl's own JSON, or None when it is missing, old, or unhappy."""
    try:
        done = _run(*args)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        return json.loads(done.stdout or "null")
    except ValueError:
        return None


def _ok(*args):
    try:
        return _run(*args).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def percent_of(volume):
    """The average of a device's channel volumes, as the whole percent a row shows."""
    values = []
    for channel in (volume or {}).values() if isinstance(volume, dict) else []:
        text = str((channel or {}).get("value_percent") or "")
        try:
            values.append(int(text.rstrip("%")))
        except ValueError:
            continue
    return round(sum(values) / len(values)) if values else 0


def _listed(kind, default_name, skip_monitors):
    devices = []
    for entry in _json("--format=json", "list", kind) or []:
        name = entry.get("name") or ""
        # A monitor source is the speakers recorded back: it is not a microphone
        # and no one picks it on purpose, so it is not a row.
        if skip_monitors and (entry.get("monitor_of_sink") or name.endswith(".monitor")):
            continue
        devices.append({
            "name": name,
            "description": entry.get("description") or name,
            "volume": percent_of(entry.get("volume")),
            "mute": bool(entry.get("mute")),
            "default": name == default_name,
        })
    return devices


def devices():
    """(outputs, inputs), each with the one the session is using marked."""
    info = _json("--format=json", "info") or {}
    outputs = _listed("sinks", info.get("default_sink_name") or "", False)
    inputs = _listed("sources", info.get("default_source_name") or "", True)
    return outputs, inputs


def _verb(kind, action):
    side = "sink" if kind == "sinks" else "source"
    return "set-default-%s" % side if action == "default" else "set-%s-%s" % (side, action)


def set_default(kind, name):
    return _ok(_verb(kind, "default"), name)


def set_volume(kind, name, percent):
    return _ok(_verb(kind, "volume"), name, "%d%%" % max(0, min(150, int(percent))))


def set_mute(kind, name, muted):
    return _ok(_verb(kind, "mute"), name, "1" if muted else "0")


def describe(device):
    """One line for the trace, the way the other panes print theirs."""
    if not device:
        return "none"
    state = "muted" if device["mute"] else "%d%%" % device["volume"]
    return "%s (%s)" % (device["description"], state)


def summarise(outputs, inputs):
    default_output = next((d for d in outputs if d["default"]), None)
    default_input = next((d for d in inputs if d["default"]), None)
    return "out: %s; in: %s" % (describe(default_output), describe(default_input))
