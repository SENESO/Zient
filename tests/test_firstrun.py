"""Tests for the first-run wizard's logic.

The window needs a desktop; these functions do not, and they are where the
decisions live: which languages to offer, whether there is a network, and how
the hardware result is put into words.
"""

import importlib.machinery
import json
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "mkosi.extra/usr/lib/zient/firstrun/zientfirstrun.py"


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


fr = load_module("zientfirstrun", MODULE)


class FakeRun:
    def __init__(self, stdout="", returncode=0):
        self.stdout = stdout
        self.returncode = returncode

    def __call__(self, argv, **kwargs):
        return subprocess.CompletedProcess(argv, self.returncode, self.stdout, "")


def facts(profiles, support="partial", notes=None, dmi=None, kernel="7.0.0-14-generic"):
    return {
        "dmi": dmi or {"vendor": "LENOVO", "product": "ThinkPad X1 Carbon"},
        "host": {"kernel": kernel, "arch": "x86_64", "mode": "efi", "secure_boot": True},
        "plan": {"profiles": profiles, "support": support, "notes": notes or []},
    }


class Languages(unittest.TestCase):
    def test_english_is_always_first(self):
        languages = fr.languages()
        self.assertTrue(languages)
        self.assertEqual(languages[0][0], "en")

    def test_arabic_is_named_in_arabic(self):
        names = dict(fr.languages())
        if "ar" in names:
            self.assertEqual(names["ar"], "العربية")


class SuggestedLanguage(unittest.TestCase):
    """The wizard opens on a language. It never picks one for the person."""

    def test_an_arabic_region_pre_selects_arabic(self):
        for zone in ("Africa/Cairo", "Asia/Riyadh", "Asia/Dubai", "Africa/Casablanca"):
            self.assertEqual(fr.suggested_language(zone), "ar", zone)

    def test_everything_else_pre_selects_english(self):
        for zone in ("Europe/London", "America/New_York", "Asia/Tokyo", "Europe/Berlin"):
            self.assertEqual(fr.suggested_language(zone), "en", zone)

    def test_an_unknown_region_pre_selects_english(self):
        self.assertEqual(fr.suggested_language(None), "en")
        self.assertEqual(fr.suggested_language(""), "en")

    def test_the_zone_is_read_from_localtime(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as work:
            link = Path(work) / "localtime"
            link.symlink_to("/usr/share/zoneinfo/Africa/Cairo")
            self.assertEqual(fr.timezone_name(localtime=link,
                                              timezone_file=Path(work) / "absent"), "Africa/Cairo")

    def test_the_zone_falls_back_to_the_timezone_file(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as work:
            zone = Path(work) / "timezone"
            zone.write_text("Asia/Riyadh\n")
            self.assertEqual(fr.timezone_name(localtime=Path(work) / "absent",
                                              timezone_file=zone), "Asia/Riyadh")

    def test_no_zone_at_all_is_english(self):
        from pathlib import Path

        self.assertIsNone(fr.timezone_name(localtime=Path("/nonexistent"),
                                           timezone_file=Path("/nonexistent")))
        self.assertEqual(fr.suggested_language(fr.timezone_name(
            localtime=Path("/nonexistent"), timezone_file=Path("/nonexistent"))), "en")


class Network(unittest.TestCase):
    """nmcli and the sysfs fallback are both injected, so these tests do not
    depend on what the machine running them happens to have."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.netdir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_connected_through_nmcli(self):
        connected, description = fr.network_state(
            run=FakeRun("connected\n"), which=lambda name: "/usr/bin/nmcli", netdir=self.netdir
        )
        self.assertTrue(connected)
        self.assertTrue(description)

    def test_disconnected_through_nmcli(self):
        connected, _description = fr.network_state(
            run=FakeRun("disconnected\n"), which=lambda name: "/usr/bin/nmcli", netdir=self.netdir
        )
        self.assertFalse(connected)

    def test_a_broken_nmcli_does_not_crash_the_wizard(self):
        def boom(argv, **kwargs):
            raise OSError("no nmcli here")

        connected, description = fr.network_state(
            run=boom, which=lambda name: "/usr/bin/nmcli", netdir=self.netdir
        )
        self.assertFalse(connected)
        self.assertTrue(description)

    def test_sysfs_fallback_sees_an_interface_that_is_up(self):
        (self.netdir / "wlan0").mkdir()
        (self.netdir / "wlan0" / "operstate").write_text("up\n")
        connected, description = fr.network_state(which=lambda name: None, netdir=self.netdir)
        self.assertTrue(connected)
        self.assertTrue(description)

    def test_no_network_at_all(self):
        connected, description = fr.network_state(which=lambda name: None, netdir=self.netdir)
        self.assertFalse(connected)
        self.assertEqual(description, fr._("unknown"))


class HardwareReport(unittest.TestCase):
    def test_supported_machine(self):
        report = fr.hardware_report(facts(["default"], support="supported"))
        self.assertEqual(report["support"], "supported")
        self.assertIn("included", report["verdict"])

    def test_nvidia_laptop_says_what_it_costs(self):
        report = fr.hardware_report(facts(["nvidia", "laptop"]))
        text = " ".join(report["sentences"])
        self.assertIn("NVIDIA", text)
        self.assertIn("reboot", text)
        self.assertIn("laptop", text.lower())

    def test_virtual_machine(self):
        report = fr.hardware_report(facts(["vm"], support="supported"))
        self.assertIn("virtual machine", " ".join(report["sentences"]))

    def test_details_carry_the_machine(self):
        details = dict(fr.hardware_report(facts(["default"]))["details"])
        # The rows read as labels, not as lower-case keys: the frame shows them
        # above their values, the way a table's headings do.
        self.assertIn("LENOVO", details["Machine"])
        self.assertEqual(details["Kernel"], "7.0.0-14-generic")
        # No row for this build's own profile labels: "vm" in a details table is
        # the same fault as an input source that reads "af".
        self.assertNotIn("Profiles", details)
        self.assertEqual(sorted(details), ["Kernel", "Machine"])

    def test_notes_are_used_when_no_profile_sentence_fits(self):
        report = fr.hardware_report(facts(["default"], notes=["Nothing special here."]))
        self.assertEqual(report["sentences"], ["Nothing special here."])


class LanguageFile(unittest.TestCase):
    def test_arabic_locale_line(self):
        self.assertEqual(fr.apply_language("ar"), "LANG=ar_EG.UTF-8\n")

    def test_english_locale_line(self):
        self.assertEqual(fr.apply_language("en"), "LANG=en_US.UTF-8\n")

    def test_other_locale_line(self):
        self.assertEqual(fr.apply_language("de"), "LANG=de.UTF-8\n")


if __name__ == "__main__":
    unittest.main()


class TheWindowControls(unittest.TestCase):
    """The wizard's traffic lights are ours, not GTK's.

    Adwaita's window controls carry state rules that a theme cannot outrank - the
    third one drew a white square through every selector written for it - so the
    wizard hides GTK's and packs its own.
    """

    def setUp(self):
        self.source = (ROOT / "mkosi.extra/usr/lib/zient/firstrun/zient-firstrun").read_text(encoding="utf-8")

    def test_gtk_draws_none_of_them(self):
        self.assertIn("header.set_show_title_buttons(False)", self.source)

    def test_an_instance_with_no_frame_clock_leaves_for_a_restart(self):
        self.assertIn("GLib.timeout_add(8000, give_up_if_no_clock)", self.source)
        body = self.source.split("def give_up_if_no_clock", 1)[1].split("GLib.timeout_add(8000", 1)[0]
        self.assertIn('if ticks["n"] > 0:', body)
        self.assertIn("ZIENT-NO-CLOCK", body)
        self.assertIn("application.no_clock = True", body)
        self.assertIn("application.quit()", body)
        # The status the unit acts on, and the attempt number in the log.
        self.assertIn('if getattr(app, "no_clock", False):', self.source)
        self.assertIn("result = 3", self.source)
        self.assertIn('print("ZIENT-ATTEMPT %d of 3" % _attempt_number()', self.source)

    def test_a_dropped_first_commit_is_answered_with_bounded_represents(self):
        body = self.source.split("def on_map", 1)[1].split("def count_tick", 1)[0] \
            if "def on_map" in self.source else ""
        self.assertIn('self.connect("map", on_map)', self.source)
        self.assertIn("widget.queue_draw()", body)
        self.assertIn("self.present()", body)
        # A budget, not a loop: five ticks, then the callback stops itself.
        self.assertIn('reassert = {"left": 5}', self.source)
        self.assertIn('return reassert["left"] > 0', self.source)
        self.assertIn('if reassert["left"] <= 0:', self.source)

    def test_instance_diagnostics_observe_without_requesting_the_bus_name(self):
        probe = self.source.split("def bus_owner_before_registration", 1)[1].split("\ndef ", 1)[0]
        self.assertIn('query("GetNameOwner"', probe)
        self.assertIn('query("GetConnectionUnixProcessID"', probe)
        self.assertIn("NO_AUTO_START", probe)
        self.assertNotIn("RequestName", probe)
        self.assertIn('notify::is-registered', self.source)
        self.assertIn('action=exit-without-registering', self.source)

    def test_the_header_bar_is_attached_to_the_window(self):
        # A header bar that is built and never attached leaves GTK's own title
        # bar on screen. That is what runs 75 to 94 photographed.
        self.assertIn("self.set_titlebar(header)", self.source)

    def test_three_of_our_own_are_packed(self):
        self.assertIn('self.add_css_class("zient-wizard-light-%s" % action)', self.source)
        for action in ("close", "minimize", "maximize"):
            self.assertIn('("%s"' % action, self.source)
        self.assertIn("toggle_maximized", self.source)


class TheWindowControlColours(unittest.TestCase):
    """Each control carries its own rule, attached to the button itself.

    libadwaita loads its stylesheet above the theme's, and an application-level
    provider lost to it twice (runs 75 and 77). A widget-level provider beats
    every application-level one, so the colour cannot be lost to load order.
    Run 86 came back grey anyway, so a display-level provider at user priority
    is now installed as well; both paths are checked here.
    """

    TOKENS = ROOT / "mkosi.extra/usr/share/zient/theme/tokens.json"
    WIZARD = ROOT / "mkosi.extra/usr/lib/zient/firstrun/zient-firstrun"

    def setUp(self):
        self.controls = json.loads(self.TOKENS.read_text(encoding="utf-8"))["window-controls"]
        self.source = self.WIZARD.read_text(encoding="utf-8")

    def test_each_button_gets_its_own_colour_and_size(self):
        for action in ("close", "minimize", "maximize"):
            css = fr.window_control_css(action, self.TOKENS)
            self.assertIn("background-color: %s" % self.controls[action], css)
            self.assertIn("min-width: %s" % self.controls["diameter"], css)
            self.assertIn("border-radius: %s" % self.controls["radius"], css)

    def test_the_wizard_controls_are_exact_size_textures(self):
        self.assertIn("class TrafficLight(Gtk.Image)", self.source)
        self.assertIn("self.normal = svg_texture(13, 13, circle)", self.source)
        self.assertIn("self.hovered = svg_texture(13, 13, circle + mark)", self.source)
        self.assertIn('motion.connect("leave",', self.source)
        self.assertIn("min-height: 47px; padding: 0 16px", self.source)

    def test_the_painted_colours_come_from_the_tokens(self):
        colours, diameter = fr.window_control_colours(self.TOKENS)
        for action in ("close", "minimize", "maximize"):
            self.assertEqual(colours[action], self.controls[action])
        self.assertEqual(diameter, int(self.controls["diameter"].replace("px", "")))

    def test_a_missing_token_file_falls_back_to_the_reference_colours(self):
        colours, diameter = fr.window_control_colours(ROOT / "no-such-tokens.json")
        self.assertEqual(colours["close"], fr.WINDOW_CONTROL_FALLBACK["close"])
        self.assertEqual(diameter, 12)

    def test_the_buttons_have_no_child_at_all(self):
        # The white square was a glyph drawn at full size; a button with no
        # child has nothing that can draw one.
        self.assertNotIn("new_from_icon_name", self.source)
        self.assertNotIn("set_child(Gtk.Image", self.source)

    def test_missing_tokens_are_not_a_crash(self):
        self.assertIsNone(fr.window_control_css("close", ROOT / "no-such-tokens.json"))


class TheInputSources(unittest.TestCase):
    """A list of layout codes is not a list of input sources.

    Run 385's frame says "Input Sources: af": the first code in localectl's
    list, printed as it came, because nothing turned a code into a name.
    """

    def test_an_input_source_is_named_the_way_the_reference_names_it(self):
        # The reference screen lists "ABC" and "Urdu", not "English (US)" and
        # "Urdu (Pakistan)": the row shows the input source's own name.
        self.assertEqual(fr.input_sources("en", {}), ["ABC"])
        self.assertEqual(fr.input_sources("ar", {}), ["ABC", "Arabic"])
        self.assertEqual(fr.input_sources("ur", {}), ["ABC", "Urdu"])

    def test_a_politically_loaded_xkb_name_is_not_shipped(self):
        self.assertEqual(fr.input_source_name("tw"), "Chinese, Traditional")
        self.assertEqual(fr.input_source_name("cn"), "Chinese, Simplified")

    def test_a_language_with_no_layout_of_its_own_gets_abc(self):
        self.assertEqual(fr.input_sources("xx", {}), ["ABC"])

    def test_a_missing_rules_file_is_not_a_crash(self):
        self.assertEqual(fr.layout_descriptions(ROOT / "no-such-evdev.xml"), {})
        self.assertEqual(fr.input_sources("en", {}), ["ABC"])

    def test_a_name_xkb_does_not_carry_falls_back_to_its_code(self):
        self.assertEqual(fr.input_source_name("zz", {"zz": "Zed"}), "Zed")


class TheStepOrder(unittest.TestCase):
    """Each arrow goes to the step after it, and nothing is skipped.

    Run 384's languages-step frame is the network page: the region step's arrow
    went straight to the network check, so the written and spoken languages step
    sat in the stack and could not be reached from the wizard at all.
    """

    def setUp(self):
        self.source = (ROOT / "mkosi.extra/usr/lib/zient/firstrun/zient-firstrun").read_text(encoding="utf-8")

    def test_the_region_step_goes_on_to_the_languages_step(self):
        body = self.source.split("def on_region_chosen", 1)[1].split("def page_languages", 1)[0]
        self.assertIn('set_visible_child_name("languages")', body)
        self.assertNotIn('set_visible_child_name("network")', body)

    def test_the_languages_step_goes_on_to_the_network_check(self):
        body = self.source.split("def page_languages", 1)[1].split("def page_network", 1)[0]
        self.assertIn('set_visible_child_name("network")', body)

    def test_the_network_and_hardware_steps_wear_the_shared_chrome(self):
        # The reference has no step counter and no footer strip anywhere, so the
        # last two steps lose "2 of 3", Back and Continue and get the card, the
        # centred column and the one arrow at the bottom right.
        self.assertNotIn("%d of %d", self.source)
        self.assertNotIn("zient-page-footer", self.source)
        self.assertNotIn("self._page(", self.source)
        self.assertNotIn("_next_button", self.source)
        for page, target in (("page_network", "network"), ("page_hardware", "hardware")):
            body = self.source.split("def %s(" % page, 1)[1]
            body = body.split("\n    def ", 1)[0]
            self.assertIn('add_css_class("zient-language-next")', body)
            self.assertIn('self._focus_on_map("%s", arrow)' % target, body)
            self.assertNotIn("zient-page-footer", body)
            self.assertNotIn("zient-step\"", body)

    def test_the_two_new_steps_are_photographed(self):
        capture = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        order = (ROOT / "mkosi.extra/usr/lib/zient/capture/stage-order.txt").read_text(encoding="utf-8")
        for stage in ("click-network-arrow", "network-step", "click-hardware-arrow", "hardware-step"):
            self.assertIn('stage "%s"' % stage, capture)
            self.assertIn(stage, order)
        self.assertIn("network-step-page.txt", capture)
        self.assertIn("hardware-step-page.txt", capture)

    def test_the_group_rows_share_one_column(self):
        # Each row used to be centred on itself: the keyboard icon sat 26px right
        # of the globe and the labels started 23px apart. One column, centred
        # once, with the rows left-aligned inside it.
        body = self.source.split("def page_languages(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn("column.set_halign(Gtk.Align.CENTER)", body)
        self.assertIn("row.set_halign(Gtk.Align.START)", body)
        self.assertNotIn("row.set_halign(Gtk.Align.CENTER)", body)
        self.assertIn("spacing=24", body)

    def test_the_group_label_is_bold_and_its_values_are_not(self):
        body = self.source.split("def page_languages(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn('title_label.add_css_class("zient-group-title")', body)
        self.assertIn('value_label.add_css_class("zient-group-value")', body)
        self.assertIn(".zient-group-title { font-size: 14px; font-weight: 700; }", self.source)
        self.assertIn(".zient-group-value { font-size: 14px; font-weight: 400; }", self.source)

    def test_the_small_globe_is_drawn_on_its_own_grid(self):
        # A 48-unit globe inside a 28-unit viewBox is clipped, and the quarter
        # that survived read as an "A" in run 385's frame.
        self.assertIn("GLOBE_SMALL = (", self.source)
        body = self.source.split("def page_languages(", 1)[1].split("\n    def ", 1)[0]
        self.assertIn('(GLOBE_SMALL, _("Preferred Languages")', body)
        self.assertIn('svg_texture(28, 28, icon_svg)', body)

    def test_the_note_says_this_computer_not_this_mac(self):
        # It is Zient, not macOS, and the copy is deliberately about the language
        # chosen in step one rather than about a region.
        self.assertNotIn("this Mac", self.source)
        self.assertIn("These are the languages this computer will use.", self.source)

    def test_the_window_says_which_page_it_is_on(self):
        # A photograph cannot say which page it is, and a frame named for a step
        # is read as proof of that step. The window announces the page and the
        # capture checks the answer against the stage's name.
        self.assertIn('print("ZIENT-PAGE %s" % name', self.source)
        capture = (ROOT / "mkosi.extra/usr/lib/zient/capture/zient-capture-run").read_text(encoding="utf-8")
        self.assertIn("languages-step-page.txt", capture)
        self.assertIn("region-step-page.txt", capture)
        host = (ROOT / "tools/capture-screenshots.sh").read_text(encoding="utf-8")
        self.assertIn("*-step-page.txt", host)
        self.assertIn("was photographed on the", host)
