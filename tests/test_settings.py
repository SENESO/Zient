"""The decisions behind the Settings window.

The window needs a desktop and NetworkManager; these functions do not, and they
are where the answers live: whether the radio is on, what the status row says,
which networks are saved, which are in range, and who the sidebar's account row
is. The pane list is checked too, because a row that opens an empty pane is the
fault this window is meant not to have.
"""

import importlib.machinery
import re
import tempfile
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "mkosi.extra/usr/lib/zient/settings/zientsettings.py"
DISPLAYS = ROOT / "mkosi.extra/usr/lib/zient/settings/zientdisplays.py"
SOUND = ROOT / "mkosi.extra/usr/lib/zient/settings/zientsound.py"
WINDOW = ROOT / "mkosi.extra/usr/lib/zient/settings/zient-settings"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


zs = load_module("zientsettings", MODULE)


class Answer:
    def __init__(self, value):
        self.value = value

    def unpack(self):
        return self.value


class FakeProxy:
    """Answers GetCurrentState with a state shaped the way mutter sends it."""

    def __init__(self, state):
        self.state = state
        self.calls = []

    def call_sync(self, name, params, flags, timeout, cancellable=None):
        self.calls.append((name, params))
        return Answer(self.state)


def a_state(modes=None, logical=None, product="QEMU Monitor"):
    """One screen, in the exact shape mutter answered with in run 394.

    A mode is (id, width, height, refresh, preferred_scale, supported_scales,
    properties) and a logical monitor lists its screens as (connector, vendor,
    product, serial). The earlier fixture put a mode id where the vendor goes
    and the scales on the monitor, which is why the tests agreed with code that
    read both from the wrong place.
    """
    modes = modes or [
        ("2560x1080@50.000", 2560, 1080, 50.0, 1.3333333730697632,
         [1.0, 1.25, 1.3333333730697632, 2.0], {}),
        ("1920x1080@60.000", 1920, 1080, 60.0, 1.0, [1.0, 1.25, 2.0], {}),
        ("1920x1080@50.000", 1920, 1080, 50.0, 1.0, [1.0, 1.25, 2.0], {}),
        ("1280x800@74.994", 1280, 800, 74.993850708007812, 1.0, [1.0, 1.25],
         {"is-current": True, "is-preferred": True}),
    ]
    logical = logical or [(0, 0, 1.0, 0, True,
                           [("Virtual-1", "RHT", product, "0x00000000")], {})]
    monitors = [(("Virtual-1", "RHT", product, "0x00000000"), modes,
                 {"is-builtin": False, "display-name": 'Red Hat, Inc. 15"'})]
    return (1, monitors, logical, {})


class FakeRun:
    """Answers one command with one stdout, the way nmcli would."""

    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, argv, **kwargs):
        self.calls.append(argv)
        for needle, stdout in self.answers.items():
            if needle in " ".join(argv):
                return type("Result", (), {"stdout": stdout, "returncode": 0})()
        return type("Result", (), {"stdout": "", "returncode": 1})()


class TheWirelessState(unittest.TestCase):
    def test_the_radio_says_enabled_or_off(self):
        self.assertEqual(zs.wifi_radio(FakeRun({"radio wifi": "enabled\n"})), "enabled")
        self.assertTrue(zs.wifi_enabled(FakeRun({"radio wifi": "enabled\n"})))
        self.assertFalse(zs.wifi_enabled(FakeRun({"radio wifi": "disabled\n"})))

    def test_a_missing_daemon_is_unknown_and_not_a_crash(self):
        self.assertEqual(zs.wifi_radio(FakeRun({})), "unknown")
        self.assertEqual(zs.general_state(FakeRun({})), "unknown")

    def test_the_status_row_names_the_network_it_is_on(self):
        run = FakeRun({"radio wifi": "enabled\n",
                       "ACTIVE,SSID": "yes:Home\nno:Neighbour\n"})
        self.assertEqual(zs.active_ssid(run), "Home")
        self.assertEqual(zs.status_sentence(run), "Connected to Home")

    def test_a_wireless_radio_that_is_off_says_off(self):
        run = FakeRun({"radio wifi": "disabled\n"})
        self.assertEqual(zs.status_sentence(run), "Off")

    def test_a_cable_connection_is_not_called_wireless(self):
        run = FakeRun({"radio wifi": "enabled\n", "STATE": "connected\n"})
        self.assertEqual(zs.status_sentence(run), "Connected by cable")


class TheNetworkLists(unittest.TestCase):
    def test_only_wireless_connections_are_saved_networks(self):
        run = FakeRun({"connection show": "Home:802-11-wireless\nWired:802-3-ethernet\nCafe:802-11-wireless\n"})
        self.assertEqual(zs.known_networks(run), ["Home", "Cafe"])

    def test_a_colon_in_a_name_does_not_split_it(self):
        run = FakeRun({"connection show": "Flat:2:802-11-wireless\n"})
        self.assertEqual(zs.known_networks(run), ["Flat:2"])

    def test_networks_in_range_are_sorted_and_hidden_ones_dropped(self):
        # The last line is a hidden network: no SSID, so nobody can choose it.
        run = FakeRun({"device wifi list": " :Strong:88:WPA2\n :Weak:20:WPA2\n :Strong:80:WPA2\n ::40:WPA2\n"})
        found = zs.other_networks(run)
        self.assertEqual([name for name, _s, _c in found], ["Strong", "Weak"])
        self.assertEqual(found[0][1], 88)
        self.assertTrue(found[0][2])

    def test_an_open_network_is_not_marked_secured(self):
        run = FakeRun({"device wifi list": " :Cafe:70:--\n"})
        self.assertFalse(zs.other_networks(run)[0][2])

    def test_nothing_in_range_is_an_empty_list_not_a_crash(self):
        self.assertEqual(zs.other_networks(FakeRun({})), [])


class TheAccountRow(unittest.TestCase):
    def test_the_local_user_is_named_and_carries_our_label(self):
        account = zs.account()
        self.assertTrue(account["name"])
        self.assertEqual(account["detail"], "Zient Account")
        self.assertTrue(account["initials"])


class TheAppearance(unittest.TestCase):
    def test_the_mode_is_read_from_the_colour_scheme(self):
        run = FakeRun({"color-scheme": "'prefer-dark'"})
        self.assertEqual(zs.appearance_mode(run), "dark")
        run = FakeRun({"color-scheme": "'default'"})
        self.assertEqual(zs.appearance_mode(run), "light")

    def test_setting_the_mode_sets_the_scheme_and_the_theme_together(self):
        run = FakeRun({})
        zs.set_appearance("dark", run)
        written = [" ".join(call) for call in run.calls]
        self.assertTrue(any("color-scheme prefer-dark" in line for line in written), written)
        self.assertTrue(any("gtk-theme MacTahoe-Dark" in line for line in written), written)

    def test_the_accent_is_one_of_the_ones_the_pane_draws(self):
        self.assertEqual(zs.accent(FakeRun({"accent-color": "'teal'"})), "teal")
        self.assertEqual(zs.accent(FakeRun({"accent-color": "'nonsense'"})), "blue")
        with self.assertRaises(ValueError):
            zs.set_accent("nonsense", FakeRun({}))

    def test_a_wallpaper_is_set_for_both_schemes(self):
        run = FakeRun({})
        zs.set_wallpaper("/tmp/w.png", run)
        written = [" ".join(call) for call in run.calls]
        self.assertTrue(any("picture-uri file:///tmp/w.png" in line for line in written), written)
        self.assertTrue(any("picture-uri-dark file:///tmp/w.png" in line for line in written), written)


class TheDisplays(unittest.TestCase):
    def setUp(self):
        self.module = load_module("zientdisplays", DISPLAYS)

    def test_a_mode_is_described_the_way_a_person_reads_it(self):
        self.assertEqual(self.module.describe({"width": 1920, "height": 1080, "rates": [60]}),
                         "1920 × 1080, 60 Hz")
        self.assertEqual(self.module.describe(None), "—")

    def test_the_state_is_read_into_one_entry_per_screen(self):
        screens = self.module.displays(FakeProxy(a_state()))
        self.assertEqual(len(screens), 1)
        screen = screens[0]
        self.assertEqual(screen["connector"], "Virtual-1")
        self.assertEqual(screen["name"], "QEMU Monitor")
        self.assertTrue(screen["primary"])
        # Two refresh rates of one size are one choice, not two rows.
        self.assertEqual([(c["width"], c["height"]) for c in screen["modes"]],
                         [(2560, 1080), (1920, 1080), (1280, 800)])
        self.assertEqual(screen["modes"][1]["rates"], [60, 50])

    def test_the_current_mode_is_the_one_mutter_marks_current(self):
        # The mode in use is in the mode's own properties. The logical monitor
        # does not name a mode at all - its second field is the vendor - and
        # reading that as one is how a pane came to print 2560 x 1080 on a
        # 1280 x 800 screen.
        screen = self.module.displays(FakeProxy(a_state()))[0]
        self.assertEqual(screen["current"]["mode_id"], "1280x800@74.994")
        self.assertEqual(screen["current_mode_id"], "1280x800@74.994")
        self.assertEqual((screen["current"]["width"], screen["current"]["height"]),
                         (1280, 800))
        self.assertIn("1280 × 800", self.module.summarise([screen]))

    def test_the_scale_choices_are_the_ones_the_mode_lists(self):
        screen = self.module.displays(FakeProxy(a_state()))[0]
        self.assertEqual(screen["scales"], [1.0, 1.25])

    def test_a_screen_with_no_reported_mode_says_so_instead_of_guessing(self):
        # No mode carries is-current: the compositor listed the monitor but
        # named no mode for it.
        state = a_state(modes=[("1920x1080@60.000", 1920, 1080, 60.0, 1.0, [1.0], {}),
                               ("1280x800@60.000", 1280, 800, 60.0, 1.0, [1.0], {})])
        screens = self.module.displays(FakeProxy(state))
        self.assertIsNone(screens[0]["current"])
        self.assertIn("not listed", self.module.summarise(screens))

    def test_the_summary_names_the_screen_and_what_it_is_set_to(self):
        screens = self.module.displays(FakeProxy(a_state()))
        self.assertIn("QEMU Monitor", self.module.summarise(screens))
        self.assertIn("1280 × 800", self.module.summarise(screens))

    def test_applying_a_mode_keeps_the_other_screens_where_they_are(self):
        proxy = FakeProxy(a_state())
        self.module.apply("Virtual-1", "1280x800@60", None, proxy)
        self.assertEqual([call[0] for call in proxy.calls],
                         ["GetCurrentState", "ApplyMonitorsConfig"])
        serial, method, logical, _properties = proxy.calls[1][1].unpack()
        self.assertEqual(serial, 1)
        self.assertEqual(method, 2, "a change has to persist past the next login")
        # The configuration names a screen by its mode id, which the state does
        # not carry in the logical monitor: it has to come from the mode the
        # screen is in.
        self.assertEqual(logical[0][5][0], ("Virtual-1", "1280x800@60", {}))

    def test_a_second_screen_keeps_the_mode_it_is_in(self):
        state = a_state()
        monitors = state[1] + [(("Virtual-2", "RHT", "Second", "0x1"),
                                [("1920x1080@60.000", 1920, 1080, 60.0, 1.0, [1.0],
                                  {"is-current": True})], {})]
        logical = [(0, 0, 1.0, 0, True,
                    [("Virtual-1", "RHT", "QEMU Monitor", "0x0")], {}),
                   (1280, 0, 1.0, 0, False,
                    [("Virtual-2", "RHT", "Second", "0x1")], {})]
        proxy = FakeProxy((1, monitors, logical, {}))
        self.module.apply("Virtual-1", "2560x1080@50.000", None, proxy)
        _serial, _method, rebuilt, _properties = proxy.calls[1][1].unpack()
        self.assertEqual(rebuilt[1][5][0], ("Virtual-2", "1920x1080@60.000", {}))

    def test_a_screen_with_no_known_mode_is_refused_rather_than_invented(self):
        state = a_state()
        logical = [(0, 0, 1.0, 0, True,
                    [("Virtual-1", "RHT", "QEMU Monitor", "0x0"),
                     ("Virtual-9", "RHT", "Ghost", "0x9")], {})]
        proxy = FakeProxy((1, state[1], logical, {}))
        with self.assertRaises(ValueError):
            self.module.apply("Virtual-1", "1280x800@60", None, proxy)


class TheSound(unittest.TestCase):
    def setUp(self):
        self.module = load_module("zientsound", SOUND)

    def test_a_volume_is_the_average_of_its_channels(self):
        self.assertEqual(self.module.percent_of(
            {"front-left": {"value_percent": "40%"}, "front-right": {"value_percent": "60%"}}),
            50)
        self.assertEqual(self.module.percent_of({}), 0)

    def test_the_default_device_is_marked_and_a_monitor_is_not_a_microphone(self):
        listed = {
            ("sinks",): [{"name": "alsa.out", "description": "Speakers",
                          "volume": {"a": {"value_percent": "55%"}}, "mute": False},
                         {"name": "hdmi.out", "description": "Screen",
                          "volume": {}, "mute": True}],
            ("sources",): [{"name": "alsa.in", "description": "Microphone",
                            "volume": {"a": {"value_percent": "30%"}}, "mute": False},
                           {"name": "alsa.out.monitor", "description": "Monitor of Speakers",
                            "monitor_of_sink": "0", "volume": {}, "mute": False}],
        }
        info = {"default_sink_name": "alsa.out", "default_source_name": "alsa.in"}
        self.module._json = lambda *args: (
            info if args[:2] == ("--format=json", "info")
            else listed.get((args[2],), []))
        outputs, inputs = self.module.devices()
        self.assertEqual([device["name"] for device in outputs], ["alsa.out", "hdmi.out"])
        self.assertTrue(outputs[0]["default"])
        self.assertFalse(outputs[1]["default"])
        self.assertEqual(outputs[0]["volume"], 55)
        self.assertEqual([device["name"] for device in inputs], ["alsa.in"])

    def test_a_volume_is_set_on_the_device_that_was_chosen(self):
        sent = []
        self.module._ok = lambda *args: sent.append(args) or True
        self.module.set_volume("sinks", "alsa.out", 42)
        self.assertEqual(sent, [("set-sink-volume", "alsa.out", "42%")])
        self.module.set_mute("sources", "alsa.in", True)
        self.assertEqual(sent[1], ("set-source-mute", "alsa.in", "1"))
        self.module.set_default("sinks", "hdmi.out")
        self.assertEqual(sent[2], ("set-default-sink", "hdmi.out"))

    def test_a_device_nobody_chose_reads_as_one_line(self):
        self.assertEqual(self.module.describe(None), "none")
        self.assertEqual(self.module.describe({"description": "Speakers", "mute": True,
                                               "volume": 40}), "Speakers (muted)")
        self.assertEqual(self.module.describe({"description": "Speakers", "mute": False,
                                               "volume": 40}), "Speakers (40%)")


class ThePaneList(unittest.TestCase):
    def test_only_panes_that_work_are_listed(self):
        keys = [key for key, _title in zs.PANES]
        self.assertIn("wifi", keys)
        self.assertIn("sound", keys)
        self.assertIn("notifications", keys)
        self.assertIn("network", keys)
        # The reference's rows for things this image does not have are not here,
        # and neither is a pane that would open empty.
        titles = " ".join(zs.pane_titles()).lower()
        self.assertNotIn("screen time", titles)
        self.assertNotIn("siri", titles)

    def test_every_listed_pane_has_its_own_tile(self):
        source = WINDOW.read_text(encoding="utf-8")
        for key, _title in zs.PANES:
            self.assertIn('"%s": (' % key, source,
                          "the sidebar would draw the fallback tile for %r" % key)

    def test_every_listed_pane_is_built_by_the_window(self):
        source = WINDOW.read_text(encoding="utf-8")
        self.assertIn("self.panes.add_named(self.safe_pane(key), key)", source)
        for key, _title in zs.PANES:
            self.assertIn("def %s_pane(self)" % key, source,
                          "the sidebar row for %r has no pane behind it" % key)

    def test_a_pane_that_raises_costs_the_pane_and_not_the_window(self):
        source = WINDOW.read_text(encoding="utf-8")
        # Runs 395 and 396 had the app alive on the bus with no window: an
        # exception in the constructor is a window nobody sees.
        self.assertIn("def safe_pane(self, key):", source)
        self.assertIn("ZIENT-SETTINGS-PANE", source)
        self.assertIn("ZIENT-SETTINGS-FAILED", source)
        self.assertIn("traceback.print_exc()", source)

    def setUp(self):
        self.source = WINDOW.read_text(encoding="utf-8")

    def test_the_pane_loop_does_not_shadow_the_title_function(self):
        # `for key, _title in PANES` made _title local to __init__, so the
        # super().__init__(title=_title()) above it raised UnboundLocalError and
        # no window was ever built. One name.
        self.assertNotIn("_title in zientsettings.PANES", self.source)
        self.assertIn("for key, _label in zientsettings.PANES", self.source)

    def test_the_fallback_window_has_the_shape_the_pane_action_reads(self):
        # The pane action reads window.rows and window.rows_widget. A bare
        # ApplicationWindow there turns one bad pane into every pane failing.
        self.assertIn("def broken_window(self, error):", self.source)
        self.assertIn("window.rows = {}", self.source)
        self.assertIn("window.rows_widget = rows", self.source)
        self.assertIn("window.panes = stack", self.source)

    def test_the_drop_down_uses_a_selection_value_pygobject_exposes(self):
        source = WINDOW.read_text(encoding="utf-8")
        # Gtk.INVALID_LIST_POSITION is a C #define; PyGObject has no such
        # attribute, and reading it in the constructor is what kept the window
        # from mapping.
        self.assertNotIn("= Gtk.INVALID_LIST_POSITION", source)
        self.assertIn("NO_SELECTION = 0xFFFFFFFF", source)


class TheNetwork(unittest.TestCase):
    def test_only_the_wired_devices_are_rows(self):
        run = FakeRun({"device status":
                       "ens3:ethernet:connected:Wired connection 1\n"
                       "lo:loopback:unmanaged:\n"
                       "wlan0:wifi:disconnected:\n"})
        self.assertEqual(zs.wired_devices(run),
                         [{"device": "ens3", "state": "connected",
                           "connection": "Wired connection 1"}])

    def test_a_connection_reports_its_address_and_gateway(self):
        run = FakeRun({"connection show":
                       "IP4.ADDRESS[1]:192.168.1.24/24\nIP4.GATEWAY:192.168.1.1\n"})
        self.assertEqual(zs.connection_addresses("Wired connection 1", run),
                         ("192.168.1.24", "192.168.1.1"))
        self.assertEqual(zs.connection_addresses("", run), ("", ""))

    def test_only_the_vpn_profiles_are_named(self):
        run = FakeRun({"connection show":
                       "Wired connection 1:802-3-ethernet\nHome VPN:vpn\n"})
        self.assertEqual(zs.vpn_connections(run), ["Home VPN"])
        self.assertEqual(zs.vpn_connections(FakeRun({})), [])


class TheNotifications(unittest.TestCase):
    def test_the_applications_are_the_ones_that_have_a_setting(self):
        answers = {"application-children": "['firefox.desktop', 'gnome-terminal']",
                   "show-banners": "false", "show-in-lock-screen": "true"}

        def run(args, **_kwargs):
            return subprocess.CompletedProcess(args, 0, answers.get(args[-1], ""), "")

        self.assertEqual(zs.notification_apps(run),
                         ["firefox.desktop", "gnome-terminal"])
        self.assertFalse(zs.notifications_enabled(run))
        self.assertTrue(zs.notifications_on_lock_screen(run))

    def test_an_empty_list_is_no_applications(self):
        run = lambda args, **_kwargs: subprocess.CompletedProcess(args, 0, "[]", "")
        self.assertEqual(zs.notification_apps(run), [])

    def test_a_switch_writes_the_value_the_setting_expects(self):
        written = []

        def run(args, **_kwargs):
            written.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")

        zs.set_notifications_enabled(False, run)
        self.assertEqual(written[-1][-1], "false")
        zs.set_notifications_on_lock_screen(True, run)
        self.assertEqual(written[-1][-1], "true")
        zs.set_notification_app_enabled("firefox.desktop", False, run)
        self.assertEqual(written[-1][2],
                         "org.gnome.desktop.notifications.application:"
                         "/org/gnome/desktop/notifications/application/firefox.desktop/")
        self.assertEqual(written[-1][-1], "false")


class TheWallpaperThumbnail(unittest.TestCase):
    """The row's box is fixed; the picture inside it is the whole picture.

    midnight.png in this image is about 17 by 12 - the real file, not a bug -
    and drawing it at its own size put a 17-pixel patch in a 100-pixel box,
    which reads as a broken row. It is fitted inside the box instead: whole,
    its own aspect, on the card's fill.
    """

    def setUp(self):
        try:
            import gi
            gi.require_version("GdkPixbuf", "2.0")
            from gi.repository import GdkPixbuf
        except (ImportError, ValueError):  # pragma: no cover - depends on the host
            self.skipTest("GdkPixbuf is not installed here")
        self.GdkPixbuf = GdkPixbuf
        source = WINDOW.read_text(encoding="utf-8")
        start = source.index("def _inside_rounded(")
        end = source.index("def window_control_colours(")
        namespace = {"GdkPixbuf": GdkPixbuf,
                     "GLib": __import__("gi.repository", fromlist=["GLib"]).GLib,
                     "os": __import__("os")}
        exec(compile(source[start:end], "zient-settings", "exec"), namespace)
        self.thumbnail = namespace["wallpaper_thumbnail"]
        self.tmp = tempfile.mkdtemp()

    def write(self, width, height, colour):
        pixbuf = self.GdkPixbuf.Pixbuf.new(self.GdkPixbuf.Colorspace.RGB, True, 8,
                                           width, height)
        pixbuf.fill((colour[0] << 24) | (colour[1] << 16) | (colour[2] << 8) | 0xFF)
        path = Path(self.tmp) / ("%dx%d.png" % (width, height))
        pixbuf.savev(str(path), "png", [], [])
        return path

    def test_a_tiny_wallpaper_is_fitted_and_not_left_as_a_patch(self):
        thumb = self.thumbnail(self.write(17, 12, (20, 24, 60)))
        self.assertEqual((thumb.get_width(), thumb.get_height()), (100, 60))
        # Fitted, not stretched: the picture touches the top and bottom of the
        # box and is letterboxed left and right, in the card's own colour.
        self.assertEqual(thumb.get_pixels()[0:4], bytes([0x2A, 0x2C, 0x31, 0]),
                         "the letterbox is the card's fill, and the corner is cut")

    def test_a_large_wallpaper_fills_the_same_box(self):
        thumb = self.thumbnail(self.write(2560, 1440, (30, 40, 90)))
        self.assertEqual((thumb.get_width(), thumb.get_height()), (100, 60))


class TheDesktopEntry(unittest.TestCase):
    """An entry whose command does not exist opens nothing.

    Run 391's bar showed io.zient.Settings instead of Settings because the
    entry said Exec=zient-settings and no such command was installed: the app
    lives under /usr/lib, and the build's table of /usr/bin links never named
    it. This checks every entry the same way, so the next one cannot slip in.
    """

    def entries(self):
        return sorted((ROOT / "mkosi.extra/usr/share/applications").glob("io.zient.*.desktop"))

    def links(self):
        text = (ROOT / "mkosi.postinst.chroot").read_text(encoding="utf-8")
        return set(re.findall(r'"([a-z0-9-]+):(/usr/lib/[^"]+)"', text))

    def test_every_entry_names_a_command_that_exists(self):
        linked = dict(self.links())
        for entry in self.entries():
            text = entry.read_text(encoding="utf-8")
            match = re.search(r"(?m)^Exec=(\S+)", text)
            self.assertIsNotNone(match, "%s has no Exec" % entry.name)
            command = match.group(1)
            if command.startswith("/"):
                self.assertTrue((ROOT / "mkosi.extra" / command.lstrip("/")).exists(),
                                "%s runs %s, which is not in the tree" % (entry.name, command))
            else:
                self.assertIn(command, linked,
                              "%s runs %r, which no /usr/bin link provides" % (entry.name, command))
                target = linked[command]
                self.assertTrue((ROOT / "mkosi.extra" / target.lstrip("/")).exists(),
                                "%s links %s, which is not in the tree" % (entry.name, target))

    def test_the_settings_entry_opens_the_settings_app(self):
        entry = ROOT / "mkosi.extra/usr/share/applications/io.zient.Settings.desktop"
        text = entry.read_text(encoding="utf-8")
        self.assertIn("Exec=/usr/lib/zient/settings/zient-settings", text)
        # The window's own class is the application id, which is how the bar
        # finds this entry; a class line in the file is not what it reads.
        self.assertNotIn("StartupWMClass", text)


class TheWindow(unittest.TestCase):
    def setUp(self):
        self.source = WINDOW.read_text(encoding="utf-8")

    def test_the_search_field_does_not_set_the_sidebar_width(self):
        # A plain entry asks for a field's worth of characters as its natural
        # width; between run 393 and 394 that made the sidebar 135 pixels
        # wider and took the width out of the pane. One character of natural
        # width, then hexpand, keeps the field filling its own box.
        self.assertIn("entry.set_width_chars(1)", self.source)
        self.assertNotIn("Gtk.SearchEntry()", self.source,
                         "the theme's search icon is a dot in this icon theme")

    def test_it_does_not_use_libadwaita(self):
        # Adwaita draws its own header bar and its own controls whatever the
        # theme says; the wizard learned that the expensive way.
        self.assertNotIn("Adw", self.source)
        self.assertIn("gi.require_version(\"Gtk\", \"4.0\")", self.source)

    def test_the_lights_are_ours_and_inside_the_sidebar(self):
        self.assertIn('self.set_titlebar(Gtk.Box())', self.source)
        self.assertIn("Gtk.WindowHandle()", self.source)
        self.assertIn('add_css_class("zient-light")', self.source)

    def test_every_glyph_is_drawn_here(self):
        # No borrowed artwork: each mark is a path in this file.
        self.assertIn("def svg_texture(", self.source)
        self.assertIn("WIFI_MARK = (", self.source)
        self.assertIn("LOCK_MARK = (", self.source)
        self.assertIn("CHECK_MARK = (", self.source)
        # No borrowed artwork and no borrowed font: the note in the docstring
        # says so, and nothing here reads a file from the system's icon sets.
        for borrowed in (".icns", "SF-Pro", "sf-pro", "apple/", "Apple Inc"):
            self.assertNotIn(borrowed, self.source)
        self.assertIn("no Apple asset is used", self.source)

    def test_it_prints_what_it_would_show(self):
        self.assertIn("--print", self.source)


class TheCommandLine(unittest.TestCase):
    def test_it_answers_without_a_desktop(self):
        # --print is answered before GTK is imported, so the pane list and the
        # readings can be checked on a machine with no display.
        result = subprocess.run([sys.executable, str(WINDOW), "--print"],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("panes: Wi-Fi", result.stdout)
        self.assertIn("account:", result.stdout)


if __name__ == "__main__":
    unittest.main()
