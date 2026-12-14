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


def window_control_css(path=TOKENS_PATH):
    """The three circles' rules, built from the tokens the theme is built from.

    The window installs these itself, at user priority, because libadwaita adds
    its own stylesheet above the theme's: in run 73 the buttons came out
    Adwaita grey and the maximise glyph drew as a white square, whatever the
    theme said about them. A provider the window owns sits above both.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            controls = json.load(fh)["window-controls"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return "\n".join([
        ".zient-light { min-width: %(d)s; min-height: %(d)s; padding: 0; margin: 0;"
        " border: none; border-radius: %(r)s; background-image: none;"
        " box-shadow: none; }" % {"d": controls["diameter"], "r": controls["radius"]},
        ".zient-light.zient-light-close { background-color: %s; }" % controls["close"],
        ".zient-light.zient-light-minimize { background-color: %s; }" % controls["minimize"],
        ".zient-light.zient-light-maximize { background-color: %s; }" % controls["maximize"],
        ".zient-light image { -gtk-icon-size: 0; opacity: 0; color: %s; }" % controls["glyph"],
        ".zient-light:hover image { -gtk-icon-size: %s; opacity: 1; }" % controls["glyph-size"],
        ".zient-light:active { background-image: none; }",
    ])




def languages():
    """The languages the image actually carries, English always first."""
    found = []
    for base in (Path("/usr/share/locale"),):
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if entry.is_dir() and (entry / "LC_MESSAGES").is_dir():
                found.append(entry.name)
    ordered = ["en"] + [name for name in found if name != "en"]
    names = {
        "en": "English",
        "ar": "العربية",
        "de": "Deutsch",
        "fr": "Français",
        "es": "Español",
    }
    return [(code, names.get(code, code)) for code in ordered]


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
        details.append((_("machine"), model))
    details.append((_("kernel"), facts.get("host", {}).get("kernel", "?")))
    details.append((_("profiles"), ", ".join(profiles) or _("none")))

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
