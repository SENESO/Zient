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
