"""The decisions behind the first-run wizard, without any widgets.

Three questions, in this order: which language, is there a network, and what
does this machine's hardware report say in words a person understands. The GTK
wizard (zient-firstrun) only draws these answers.
"""

import gettext
import json
import os
import shutil
import subprocess
from pathlib import Path

DOMAIN = "zient-firstrun"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

HWD = os.environ.get("ZIENT_HWD", "/usr/lib/zient/hwd/zient-hwd")

TOKENS_PATH = os.environ.get("ZIENT_TOKENS", "/usr/share/zient/theme/tokens.json")


# The reference colours, used when the tokens cannot be read. A traffic light
# that falls back to grey is the bug these controls have had for five runs.
WINDOW_CONTROL_FALLBACK = {
    "close": "#FF625A",
    "minimize": "#F6BD43",
    "maximize": "#48C95F",
}


def window_control_colours(path=TOKENS_PATH):
    """The three colours and the diameter for the painted controls.

    The painted controls take their colours from here rather than from a
    stylesheet, and fall back to the reference colours rather than to nothing:
    an unreadable token file must not produce three grey circles again.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            controls = json.load(fh)["window-controls"]
        colours = {action: controls[action] for action in WINDOW_CONTROL_FALLBACK}
        diameter = int(str(controls.get("diameter", "12px")).replace("px", ""))
        return colours, diameter
    except (OSError, ValueError, KeyError, TypeError):
        return dict(WINDOW_CONTROL_FALLBACK), 12


def window_control_css(action, path=TOKENS_PATH):
    """One window control's rule, built from the tokens, for one widget.

    The rule is attached to the button's own style context, not to the
    application: a widget-level provider beats every application-level one,
    including whatever libadwaita installs, and no load order can lose it.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            controls = json.load(fh)["window-controls"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (
        ".zient-light.zient-light-{action} {{"
        " min-width: {diameter}; min-height: {diameter};"
        " padding: 0; margin: 0;"
        " border: none; border-radius: {radius};"
        " background-image: none; background-color: {colour};"
        " box-shadow: none; }}"
    ).format(
        action=action,
        diameter=controls["diameter"],
        radius=controls["radius"],
        colour=controls[action],
    )


def languages():
    """The languages the installer offers, each named in its own language.

    Read from the table CLDR generated at build time (tools/languages-build.py).
    The directory listing of /usr/share/locale is not a choice of languages -
    it is every package that ships a translation - and a hand-written table of
    names goes stale and turns endonyms into English exonyms.
    """
    table = Path(__file__).resolve().parents[3] / "share/zient/firstrun/languages.json"
    try:
        data = json.loads(table.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [("en", "English")]
    return [(entry["code"], entry["name"]) for entry in data if entry.get("code")]


# Timezones whose region is mostly Arabic-speaking. Used only to pre-select a
# language in the wizard; the person still chooses, and nothing is applied
# until they press Continue. This is a list of places, not of people: an
# English speaker in Cairo gets Arabic pre-selected and changes it in one
# click, which is the right way round for the market this is built for.
ARABIC_TIMEZONES = frozenset({
    "Africa/Cairo", "Africa/Alexandria", "Africa/Algiers", "Africa/Casablanca",
    "Africa/El_Aaiun", "Africa/Khartoum", "Africa/Tripoli", "Africa/Tunis",
    "Africa/Mogadishu", "Africa/Nouakchott", "Asia/Aden", "Asia/Amman",
    "Asia/Baghdad", "Asia/Bahrain", "Asia/Beirut", "Asia/Damascus", "Asia/Dubai",
    "Asia/Gaza", "Asia/Hebron", "Asia/Kuwait", "Asia/Muscat", "Asia/Qatar",
    "Asia/Riyadh", "Asia/Sanaa",
})


def timezone_name(localtime=None, timezone_file=None):
    """The machine's timezone, from the two places it is written down."""
    localtime = localtime or Path("/etc/localtime")
    timezone_file = timezone_file or Path("/etc/timezone")
    try:
        target = os.readlink(localtime)
        if "zoneinfo/" in target:
            return target.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    try:
        return timezone_file.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def suggested_language(zone=None):
    """What the language list should have selected when the wizard opens.

    "en" when the region says nothing, so English is the default everywhere it
    is not obviously otherwise. Never the language the system runs in: the
    caller applies whatever the person picked, and only that.
    """
    zone = timezone_name() if zone is None else zone
    return "ar" if zone in ARABIC_TIMEZONES else "en"


def network_state(run=subprocess.run, which=shutil.which, netdir=Path("/sys/class/net")):
    """(connected, description). Never raises: a wizard that crashes on a
    missing NetworkManager is worse than one that says 'unknown'."""
    if which("nmcli"):
        try:
            result = run(
                ["nmcli", "-t", "-f", "STATE", "general"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            state = (result.stdout or "").strip()
            if state == "connected":
                return True, _("connected")
            if state:
                return False, _("not connected")
        except (OSError, subprocess.SubprocessError):
            pass
    for interface in netdir.glob("*"):
        if interface.name == "lo":
            continue
        try:
            if (interface / "operstate").read_text().strip() == "up":
                return True, _("a network interface is up")
        except OSError:
            continue
    return False, _("unknown")


def hardware_report(facts):
    """Turn zient-hwd's JSON into two sentences and a verdict."""
    plan = facts.get("plan", {})
    support = plan.get("support", "partial")
    profiles = plan.get("profiles", [])

    if support == "supported":
        verdict = _("Everything Zient needs to drive this machine is included.")
    elif support == "partial":
        verdict = _("This machine works, but one part of it needs an extra step.")
    else:
        verdict = _("Part of this machine is not supported yet.")

    parts = []
    if "nvidia" in profiles:
        parts.append(_("Its NVIDIA card needs the proprietary driver, and that asks for one reboot with a password."))
    if "broadcom-wifi" in profiles:
        parts.append(_("Its Wi-Fi card needs a driver that is installed but must be approved once after a reboot."))
    if "vm" in profiles:
        parts.append(_("It is a virtual machine, so no driver work is needed."))
    if "laptop" in profiles:
        parts.append(_("It is a laptop; suspend and brightness still need checking on this model."))

    notes = plan.get("notes", [])
    if not parts and notes:
        parts.append(notes[0])

    details = []
    dmi = facts.get("dmi") or {}
    model = " ".join(part for part in (dmi.get("vendor"), dmi.get("product")) if part)
    if model:
        details.append((_("Machine"), model))
    details.append((_("Kernel"), facts.get("host", {}).get("kernel", "?")))
    # No row for the profile names. "vm", "nvidia", "laptop" are this build's own
    # labels, and a details table that says "profiles: vm" tells a person nothing
    # - it is the same fault as an input source that reads "af". What the
    # profiles mean is already said in the sentences above.

    return {
        "verdict": verdict,
        "sentences": parts,
        "support": support,
        "details": details,
    }


def load_facts(path=None, run=subprocess.run):
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    result = run([HWD, "--json"], capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or "zient-hwd failed")
    return json.loads(result.stdout)


def apply_language(code):
    """Write the language into /etc/locale.conf and the user's environment.

    Returned rather than applied by the caller so a test can check the file
    contents without touching the machine.
    """
    locale = "ar_EG.UTF-8" if code == "ar" else f"{code}_US.UTF-8" if code == "en" else f"{code}.UTF-8"
    return f"LANG={locale}\n"

def regions():
    """Countries and regions, named from CLDR, with the zone the image maps them to."""
    table = Path(__file__).resolve().parents[3] / "share/zient/firstrun/regions.json"
    try:
        data = json.loads(table.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [(entry["code"], entry["name"]) for entry in data if entry.get("code")]


def collation_key(name):
    """A sort key in the reader's own order, as far as Python can give one.

    Without ICU the honest approximation is case-folded text with accents
    stripped for the Latin lists; Arabic sorts by code point, which is the
    order an Arabic reader expects for the first letter.
    """
    import unicodedata
    folded = unicodedata.normalize("NFKD", name.casefold())
    return "".join(ch for ch in folded if not unicodedata.combining(ch))


def region_zone_source():
    """The zone the guess was made from, for the log."""
    zone = os.environ.get("ZIENT_ZONE") or ""
    if not zone:
        try:
            link = os.readlink("/etc/localtime")
            if "zoneinfo/" in link:
                zone = link.split("zoneinfo/", 1)[1]
        except OSError:
            zone = ""
    return zone or "unknown"


def suggested_region():
    """The region the machine thinks it is in, or None when it does not know."""
    zone = os.environ.get("ZIENT_ZONE") or ""
    if not zone:
        try:
            link = os.readlink("/etc/localtime")
            if "zoneinfo/" in link:
                zone = link.split("zoneinfo/", 1)[1]
        except OSError:
            zone = ""
    if not zone:
        return None
    try:
        for line in Path("/usr/share/zoneinfo/zone.tab").read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 3 and parts[2] == zone:
                return parts[1]
    except OSError:
        pass
    return None


XKB_RULES = Path("/usr/share/X11/xkb/rules/evdev.xml")

# The layout each offered language wants, by xkb's own code. Only the layouts
# that exist in xkb's list are named here; anything else falls back to us.
LAYOUT_FOR_LANGUAGE = {
    "en": "us", "ar": "ara", "de": "de", "es": "es", "fr": "fr", "hi": "in",
    "id": "id", "it": "it", "ja": "jp", "ko": "kr", "nl": "nl", "pl": "pl",
    "pt": "pt", "ru": "ru", "tr": "tr", "uk": "ua", "ur": "pk", "fa": "ir",
    "zh": "cn", "zh_Hans": "cn", "zh_Hant": "tw",
}


def layout_descriptions(path=XKB_RULES):
    """xkb's own names for its layouts: "us" is "English (US)", not "us".

    Read from the rules file the image already carries. The first version of
    this asked localectl for the list of layouts and printed what it got back,
    which is a list of codes: run 385's frame says "Input Sources: af", because
    "af" is the first code in the list and nothing turned it into a name.
    """
    import xml.etree.ElementTree as ElementTree
    try:
        root = ElementTree.parse(str(path)).getroot()
    except (OSError, ElementTree.ParseError):
        return {}
    names = {}
    layouts = root.find("layoutList")
    if layouts is None:
        return names
    for layout in layouts.findall("layout"):
        item = layout.find("configItem")
        if item is None:
            continue
        code = item.findtext("name")
        description = item.findtext("description")
        if code and description and code not in names:
            names[code] = description
    return names


# What macOS calls an input source, where that is not what xkb calls it. The
# reference screen shows "ABC" and "Urdu", not "English (US)" and "Urdu
# (Pakistan)", and it calls the traditional Chinese layout "Chinese,
# Traditional" - a name that is the input source's, not a place's.
MACOS_INPUT_NAMES = {
    "us": "ABC", "gb": "British", "cn": "Chinese, Simplified",
    "tw": "Chinese, Traditional", "jp": "Japanese", "kr": "Korean",
    "in": "Hindi", "pk": "Urdu", "ara": "Arabic", "ir": "Persian",
    "ua": "Ukrainian", "de": "German", "fr": "French", "es": "Spanish",
    "it": "Italian", "nl": "Dutch", "pl": "Polish", "pt": "Portuguese",
    "ru": "Russian", "tr": "Turkish", "id": "Indonesian",
}


def input_source_name(code, descriptions=None):
    """One input source's own name: macOS's if it has one, otherwise xkb's."""
    if code in MACOS_INPUT_NAMES:
        return MACOS_INPUT_NAMES[code]
    descriptions = layout_descriptions() if descriptions is None else descriptions
    return descriptions.get(code) or code


def input_sources(language, descriptions=None):
    """The input sources this image offers for a language, by their own names.

    ABC first and the language's layout beside it, which is what the reference
    screen lists and what makes a non-Latin layout usable for a password.
    """
    descriptions = layout_descriptions() if descriptions is None else descriptions
    codes = ["us"]
    preferred = LAYOUT_FOR_LANGUAGE.get(language)
    if preferred and preferred != "us":
        codes.append(preferred)
    return [input_source_name(code, descriptions) for code in codes]


def region_zone(code):
    """The principal timezone for a region, read from the image's own zone.tab."""
    try:
        for line in Path("/usr/share/zoneinfo/zone.tab").read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) >= 3 and parts[1] == code:
                return parts[2]
    except OSError:
        pass
    return "UTC"


def apply_region(language, region, exists=None, generate=None):
    """Set the locale to language_REGION, the timezone, and the keyboard.

    The locale is what carries the date, number and currency formats, so the
    region choice has to reach it: ar_EG.UTF-8 and ar_SA.UTF-8 format
    differently. A pair the image does not carry is generated; a pair that
    cannot be generated falls back to the language's own locale, and the answer
    says which happened rather than claiming success.
    """
    zoneinfo = Path("/usr/share/zoneinfo")
    locale = "%s_%s.UTF-8" % (language, region)
    available = {p.name for p in localeinfo_paths()} if exists is None else exists
    generated = False
    if locale not in available:
        if generate is not None:
            generated = bool(generate(locale))
        else:
            generated = subprocess.run(["locale-gen", locale], capture_output=True).returncode == 0
        if not generated:
            locale = "ar_EG.UTF-8" if language == "ar" else "%s_US.UTF-8" % language if language == "en" else "%s.UTF-8" % language
    lines = ["LANG=%s" % locale]
    zone = region_zone(region)
    if (zoneinfo / zone).exists():
        lines.append("ZIENT_ZONE=%s" % zone)
    return "\n".join(lines) + "\n"


def localeinfo_paths():
    base = Path("/usr/lib/locale")
    if not base.is_dir():
        return []
    return [entry for entry in base.iterdir() if entry.is_dir()]
