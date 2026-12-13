"""The apps Zient offers, where they come from, and what is honest about them.

Nothing here decides to install anything: every function returns a plan that a
caller either shows to a person or runs. That keeps the store testable without
a network, a sandbox or root.
"""

import gettext
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

DOMAIN = "zient-store"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

CATALOG_PATH = os.environ.get("ZIENT_STORE_CATALOG", "/usr/share/zient/store/catalog.json")

# The routes we know how to perform, most preferred first. The catalog carries
# its own order; this list only bounds what a caller can ask for.
ROUTES = ("flatpak", "apt", "appimage", "deb")


class Blocked(Exception):
    """An app the catalog lists but cannot install, with the reason it gives."""

STATUS_RANK = {"early alpha": 0, "pre-alpha": 0, "in development": 1, "stable": 2}


def load(path=None):
    """Read the catalog. A broken catalog is an error, not an empty store."""
    path = Path(path or CATALOG_PATH)
    with path.open(encoding="utf-8") as fh:
        catalog = json.load(fh)
    if catalog.get("schema") != 1:
        raise ValueError(_("this catalog is not version 1"))
    if not catalog.get("apps"):
        raise ValueError(_("the catalog lists no apps"))
    return catalog


def source_for(catalog, app):
    """The flatpak source record an app's remote refers to."""
    remote = app["install"]["flatpak"]["remote"]
    for source in catalog.get("sources", {}).values():
        if source.get("remote") == remote:
            return source
    raise KeyError(_("no source is defined for the remote %s") % remote)


def find(catalog, term):
    """Exact id, then exact name, then a unique substring. Ambiguity is an error."""
    term = (term or "").strip().lower()
    if not term:
        return None
    apps = catalog["apps"]
    for app in apps:
        if app["id"] == term:
            return app
    for app in apps:
        if app["name"].lower() == term:
            return app
    hits = [a for a in apps if term in a["id"] or term in a["name"].lower()]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        raise LookupError(_("%s matches more than one app: %s")
                          % (term, ", ".join(a["id"] for a in hits)))
    return None


def _text_module():
    """zienttext folds Arabic so a search matches with or without diacritics."""
    here = Path(__file__).resolve().parent.parent / "text"
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    import zienttext
    return zienttext


def sections(catalog):
    """The fixed sections, with how many apps each one has.

    Empty sections are returned with a count of zero rather than hidden here:
    the completeness check needs to see them, and the screen decides whether to
    draw them.
    """
    counts = {}
    for app in catalog["apps"]:
        counts[app.get("section", "utilities")] = counts.get(app.get("section", "utilities"), 0) + 1
    out = []
    for section in catalog.get("sections", []):
        entry = dict(section)
        entry["count"] = counts.get(section["id"], 0)
        out.append(entry)
    return out


def in_section(catalog, section):
    return [app for app in catalog["apps"] if app.get("section") == section]


def search(catalog, term):
    """Every word in the query has to appear somewhere in the app.

    The words searched are the name, the id, the old category, the summary and
    the keywords someone might type, in English or Arabic, folded so that
    "محرر" and "محرّر" are the same word.
    """
    text = _text_module()
    words = [word for word in text.fold(term or "").split() if word]
    if not words:
        return []
    out = []
    for app in catalog["apps"]:
        haystack = text.fold(" ".join([
            app["id"], app["name"], app.get("category", ""), app.get("summary", ""),
            " ".join(app.get("keywords", [])), app.get("section", ""),
        ]))
        if all(word in haystack for word in words):
            out.append(app)
    return out


def route(catalog, app, prefer=None, have=None):
    """Which install route to use, and why, given what the machine has.

    Returns (route, reason). The reason is shown to a person, so it names the
    missing tool instead of just silently falling back.
    """
    if app.get("blocked"):
        raise Blocked(app["blocked"])
    have = have if have is not None else {
        "flatpak": shutil.which("flatpak") is not None,
        "apt": shutil.which("apt-get") is not None,
    }
    order = list(catalog.get("routes", {}).get("order") or ROUTES)
    if prefer:
        if prefer not in ROUTES:
            raise ValueError(_("unknown install route: %s") % prefer)
        order = [prefer]
    for name in order:
        if name not in app["install"]:
            continue
        if name == "flatpak" and not have.get("flatpak"):
            continue
        if name == "apt" and not have.get("apt"):
            continue
        if name == "flatpak":
            return "flatpak", _("flatpak is installed, so a signed remote keeps it updated")
        if name == "apt":
            return "apt", _("apt installs it from the Ubuntu archive, so it updates with the system")
        if name == "appimage":
            return "appimage", _("flatpak is not installed, so the AppImage is downloaded and checked instead")
        if name == "deb":
            return "deb", _("only the package is available for this app")
    if prefer:
        raise LookupError(_("this app has no %s build") % prefer)
    raise LookupError(_("there is no route this machine can use for %s") % app["name"])


def flatpak_commands(catalog, app):
    """The flatpak calls that install one app, in order.

    The remote is added first (idempotent), then the runtime repository,
    because an OCI remote carries the app but not the freedesktop runtime.
    """
    source = source_for(catalog, app)
    commands = [["flatpak", "remote-add", "--user", "--if-not-exists",
                 source["remote"], source["descriptor"]]]
    runtime = source.get("runtime_repo")
    if runtime and runtime.get("name") != source.get("remote"):
        commands.append(["flatpak", "remote-add", "--user", "--if-not-exists",
                         runtime["name"], runtime["url"]])
    commands.append(["flatpak", "install", "--user", "--noninteractive", "--assumeyes",
                     source["remote"], app["install"]["flatpak"]["app_id"]])
    return commands


def apt_commands(app):
    """The apt call that installs one app, through pkexec so it can ask.

    No --no-install-recommends: a GNOME utility without its recommendations is
    a utility with pieces missing.
    """
    packages = app["install"]["apt"]["packages"]
    return [["pkexec", "apt-get", "install", "--yes", *packages]]


def appimage_plan(app, directory):
    """Where an AppImage would be put, and what it must hash to."""
    image = app["install"]["appimage"]
    directory = Path(directory)
    return {
        "url": image["url"],
        "filename": image["filename"],
        "size": image["size"],
        "sha256": image["sha256"],
        "path": str(directory / image["filename"]),
        "commands": [["curl", "-fL", "--retry", "3", "-o", str(directory / image["filename"]), image["url"]]],
    }


def space_check(directory, need_bytes):
    """Is there room for a download before it starts?

    Checked against the nearest directory that exists, because the download
    directory itself is created on the way in.
    """
    probe = Path(directory)
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    return free >= need_bytes, free, _("not enough space: %s needed, %s free in %s") % (
        _size(need_bytes), _size(free), probe)


def _size(count):
    for unit in ("B", "kB", "MB", "GB"):
        if count < 1024 or unit == "GB":
            return ("%d %s" % (count, unit)) if unit == "B" else ("%.1f %s" % (count, unit))
        count /= 1024.0
    return "%d B" % count


FAILURE_HINTS = {
    "apt": {
        100: _("apt could not satisfy the dependencies, so nothing was installed"),
        1: _("apt stopped before it changed anything"),
    },
    "flatpak": {
        1: _("flatpak stopped; the message above says why"),
    },
    "appimage": {
        6: _("the download could not reach the server; check the connection"),
        22: _("the server refused the download; the file may have moved"),
        23: _("the download could not be written; the disk may be full"),
        28: _("the download timed out"),
    },
}


def explain_failure(route, returncode):
    """One line a person can act on, after a tool has already said its piece."""
    hints = FAILURE_HINTS.get(route, {})
    return hints.get(returncode) or _("the %s step stopped with code %d") % (route, returncode)


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify(path, expected):
    """True only when the file on disk is the file the catalog named."""
    if not Path(path).exists():
        return False
    return sha256_of(path) == expected.lower()


def desktop_id(app):
    """The desktop file a Flatpak app exports, and what xdg-mime wants."""
    return app["install"]["flatpak"]["app_id"] + ".desktop"


def handler_plan(catalog, installed):
    """Default handlers for the apps that are actually installed.

    installed is a set of app ids. Nothing is claimed for an app that is not
    there: a default handler pointing at a missing program makes files fail to
    open, which is worse than the stock handler.
    """
    plan = []
    for entry in catalog.get("handlers", []):
        if entry["app"] not in installed:
            continue
        app = next((a for a in catalog["apps"] if a["id"] == entry["app"]), None)
        if app is None:
            continue
        for mime in entry["mime"]:
            plan.append((mime, desktop_id(app), app["id"]))
    return plan


def handler_commands(plan):
    return [["xdg-mime", "default", desktop, mime] for mime, desktop, _app in plan]


def describe(app, locale=None):
    """The lines shown for one app: what it is, and what it does not do yet."""
    lines = ["%s (%s) %s" % (app["name"], app["id"], app["version"]),
             "  %s - %s" % (app["category"], app["summary"]),
             "  " + (("%s, %s" % (_("status: %s") % app["status"],
                                  _("upstream says: %s") % app["upstream_badge"]))
                     if app.get("upstream_badge") else _("status: %s") % app["status"]),
             "  " + _("good for: %s") % app["compat"]["usable_for"]]
    if app.get("blocked"):
        lines.append("  " + _("blocked: %s") % app["blocked"])
    for gap in app["compat"]["gaps"]:
        lines.append("  " + _("not ready: %s") % gap)
    for item in app["compat"]["not_tested"]:
        lines.append("  " + _("untested: %s") % item)
    lines.append("  " + _("source: %s") % (app["upstream"].get("repo") or app["upstream"]["site"]))
    return lines


def version_of(app):
    """The version, or why there is not one.

    A Flatpak's version lives in the remote, not in our catalog, so it is not
    known until the remote has been added. Saying "unknown" is the truth; a
    made-up number would be a lie in a column people compare.
    """
    return app.get("version") or _("unknown until installed")


def summary_line(app):
    if app.get("blocked"):
        return "%-30s %-14s %-15s %s" % (app["id"], app["version"], _("blocked"), app["category"])
    return "%-30s %-14s %-15s %s" % (app["id"], version_of(app), app["status"], app["category"])
