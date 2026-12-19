"""Displays: what the compositor says about the screens, and how to change it.

The interface is mutter's own DisplayConfig on the session bus - the same one
GNOME's Displays panel uses, which is why a change here is the change the
session actually makes. Nothing here draws anything: the window asks for the
state and calls back with a choice.
"""

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

BUS = "org.gnome.Mutter.DisplayConfig"
PATH = "/org/gnome/Mutter/DisplayConfig"

# The method to apply with. 2 is "persistent": the change survives a reboot,
# which is what a person changing their resolution expects. 1 is temporary and
# would be undone at the next login.
PERSISTENT = 2

LOGICAL_MONITOR = "(iiduba(ssa{sv}))"


def _proxy(connection=None):
    if connection is not None:
        return Gio.DBusProxy.new_sync(
            connection, Gio.DBusProxyFlags.NONE, None, BUS, PATH, BUS, None)
    return Gio.DBusProxy.new_for_bus_sync(
        Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, BUS, PATH, BUS, None)


def current_state(proxy=None):
    """(serial, monitors, logical monitors, properties) as mutter gives them."""
    proxy = proxy or _proxy()
    answer = proxy.call_sync("GetCurrentState", None, Gio.DBusCallFlags.NONE, 2000, None)
    return answer.unpack()


def _modes(monitor):
    """The modes a monitor offers, biggest first, without duplicate refresh rates."""
    _connector, _vendor, _product, _serial = monitor[0]
    seen = {}
    for mode in monitor[1]:
        mode_id, width, height, refresh = mode[0], mode[1], mode[2], mode[3]
        key = (int(width), int(height))
        entry = seen.setdefault(key, {"mode_id": mode_id, "rates": set(), "preferred": False})
        entry["rates"].add(round(float(refresh)))
        # The mode tuple is (id, width, height, refresh, preferred_scale,
        # supported_scales, properties): mode[4] is a scale, not a flag, so
        # reading it as "preferred" marked every mode. The flag is in the
        # properties, under the name mutter gives it.
        properties = mode[6] if len(mode) > 6 and isinstance(mode[6], dict) else {}
        if properties.get("is-preferred"):
            entry["preferred"] = True
    choices = []
    for (width, height), entry in seen.items():
        choices.append({
            "mode_id": entry["mode_id"],
            "width": width,
            "height": height,
            "rates": sorted(entry["rates"], reverse=True),
            "preferred": entry["preferred"],
        })
    choices.sort(key=lambda choice: (-(choice["width"] * choice["height"]), -choice["width"]))
    return choices


def displays(proxy=None):
    """One entry per connected screen, with what is set and what is offered."""
    serial, monitors, logical_monitors, _properties = current_state(proxy)
    found = []
    for monitor in monitors:
        connector, _vendor, product, _serial = monitor[0]
        choices = _modes(monitor)
        current_mode = None
        scale = None
        primary = False
        for logical in logical_monitors:
            for entry in logical[5]:
                if entry[0] == connector:
                    scale = float(logical[2])
                    primary = bool(logical[4])
                    current_mode = entry[1]
        current = None
        for choice in choices:
            if choice["mode_id"] == current_mode:
                current = choice
        found.append({
            "connector": connector,
            "name": product or connector,
            "modes": choices,
            "current": current,
            # The id mutter reported, kept even when it is not in the list: a
            # pane that shows the biggest mode instead of the current one is
            # showing a number the machine is not in.
            "current_mode_id": current_mode,
            "scale": scale if scale is not None else 1.0,
            "primary": primary,
            "scales": [float(value) for value in monitor[2].get("supported-scales", [1.0])]
            if isinstance(monitor[2], dict) else [1.0],
        })
    return found


def apply(connector, mode_id, scale=None, proxy=None):
    """Set one screen's mode, keeping every other screen where it is."""
    proxy = proxy or _proxy()
    serial, _monitors, logical_monitors, _properties = current_state(proxy)
    rebuilt = []
    for logical in logical_monitors:
        x, y, logical_scale, transform, primary, entries = logical
        monitors = []
        touched = False
        for entry in entries:
            entry_connector, entry_mode, entry_properties = entry
            if entry_connector == connector:
                touched = True
                monitors.append((entry_connector, mode_id, entry_properties))
            else:
                monitors.append((entry_connector, entry_mode, entry_properties))
        new_scale = float(scale) if (touched and scale is not None) else float(logical_scale)
        rebuilt.append((int(x), int(y), new_scale, int(transform), bool(primary), monitors))
    parameters = GLib.Variant(
        "(uua(iiduba(ssa{sv}))a{sv})",
        (int(serial), PERSISTENT, rebuilt, {}))
    proxy.call_sync("ApplyMonitorsConfig", parameters, Gio.DBusCallFlags.NONE, 5000, None)


def describe(choice):
    """A resolution as a person reads it: 1920 × 1080, 60 Hz."""
    if choice is None:
        return "—"
    rate = choice["rates"][0] if choice.get("rates") else None
    if rate is None:
        return "%d × %d" % (choice["width"], choice["height"])
    return "%d × %d, %d Hz" % (choice["width"], choice["height"], rate)


def summarise(found):
    """The whole display setup in one sentence, for the pane's subheading."""
    if not found:
        return ""
    parts = []
    for screen in found:
        sentence = screen["name"]
        if screen["current"] is not None:
            sentence += " — " + describe(screen["current"])
        else:
            # The raw id, so a trace says what the compositor answered even
            # when that answer is not one of the modes it listed.
            sentence += " — current mode not listed (%s)" % (
                screen.get("current_mode_id") or "not reported")
        if screen["scale"] and screen["scale"] != 1.0:
            sentence += " at %d%%" % round(screen["scale"] * 100)
        parts.append(sentence)
    return "; ".join(parts)
