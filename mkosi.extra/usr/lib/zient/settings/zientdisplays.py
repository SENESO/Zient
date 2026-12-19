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


def _mode_properties(mode):
    return mode[6] if len(mode) > 6 and isinstance(mode[6], dict) else {}


def _modes(monitor):
    """The modes a monitor offers, biggest first, one entry per size.

    The mode tuple is (id, width, height, refresh, preferred_scale,
    supported_scales, properties). Everything mutter says about the mode - that
    it is the one in use, that it is the panel's preferred one, which scales it
    supports - is in those last two fields. Run 394's GetCurrentState is the
    record: the current mode carries {"is-current": true, "is-preferred": true}
    in its properties and its scales in the field before, while the monitor's
    own properties carry neither.
    """
    seen = {}
    for mode in monitor[1]:
        mode_id, width, height, refresh = mode[0], mode[1], mode[2], mode[3]
        properties = _mode_properties(mode)
        scales = [float(value) for value in (mode[5] if len(mode) > 5 else [1.0])]
        key = (int(width), int(height))
        entry = seen.setdefault(key, {"mode_id": mode_id, "rates": set(), "preferred": False,
                                      "current": False, "scales": scales})
        entry["rates"].add(round(float(refresh)))
        if properties.get("is-preferred"):
            entry["preferred"] = True
        if properties.get("is-current"):
            entry["current"] = True
        if len(scales) > len(entry["scales"]):
            entry["scales"] = scales
    choices = []
    for (width, height), entry in seen.items():
        choices.append({
            "mode_id": entry["mode_id"],
            "width": width,
            "height": height,
            "rates": sorted(entry["rates"], reverse=True),
            "preferred": entry["preferred"],
            "current": entry["current"],
            "scales": entry["scales"],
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
        scale = None
        primary = False
        # A logical monitor lists its screens as (connector, vendor, product,
        # serial); the mode is not in that tuple. Reading entry[1] as a mode id
        # gave "RHT" - the vendor - which matched no mode, and the pane fell
        # back to the biggest one. What is in use is in the mode's properties.
        for logical in logical_monitors:
            for entry in logical[5]:
                if entry[0] == connector:
                    scale = float(logical[2])
                    primary = bool(logical[4])
        current_mode_id = None
        for mode in monitor[1]:
            if _mode_properties(mode).get("is-current"):
                current_mode_id = mode[0]
        current = None
        for choice in choices:
            if choice["current"] or choice["mode_id"] == current_mode_id:
                current = choice
        found.append({
            "connector": connector,
            "name": product or connector,
            "modes": choices,
            "current": current,
            # The id mutter reported, kept even when it is not in the list: a
            # pane that shows the biggest mode instead of the current one is
            # showing a number the machine is not in.
            "current_mode_id": current_mode_id,
            "scale": scale if scale is not None else 1.0,
            "primary": primary,
            # The scales the panel supports are listed on each mode, not on the
            # monitor, so an earlier version always found [1.0] and the pane
            # never offered a second one.
            "scales": (current or (choices[0] if choices else {})).get("scales") or [1.0],
        })
    return found


def current_modes(monitors):
    """The mode id each connector is in, from the modes mutter marks current."""
    modes = {}
    for monitor in monitors:
        connector = monitor[0][0]
        for mode in monitor[1]:
            if _mode_properties(mode).get("is-current"):
                modes[connector] = mode[0]
    return modes


def apply(connector, mode_id, scale=None, proxy=None):
    """Set one screen's mode, keeping every other screen where it is.

    The state and the configuration are two different shapes: GetCurrentState
    describes a logical monitor's screens as (connector, vendor, product,
    serial), while ApplyMonitorsConfig wants (connector, mode id, properties).
    Reading the state as if it were already the configuration is what made
    every other screen's mode the string "RHT".
    """
    proxy = proxy or _proxy()
    serial, monitors, logical_monitors, _properties = current_state(proxy)
    in_use = current_modes(monitors)
    rebuilt = []
    for logical in logical_monitors:
        x, y, logical_scale, transform, primary, entries = logical[:6]
        placed = []
        touched = False
        for entry in entries:
            entry_connector = entry[0]
            if entry_connector == connector:
                touched = True
                placed.append((entry_connector, mode_id, {}))
                continue
            known = in_use.get(entry_connector)
            if known is None:
                raise ValueError(
                    "the compositor did not report the mode of %s" % entry_connector)
            placed.append((entry_connector, known, {}))
        new_scale = float(scale) if (touched and scale is not None) else float(logical_scale)
        rebuilt.append((int(x), int(y), new_scale, int(transform), bool(primary), placed))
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
