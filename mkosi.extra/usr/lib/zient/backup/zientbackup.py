"""Checkpoints in words a person who has never heard of a snapshot can act on.

The snapshot machinery is in zientsnapshot.py. This module answers the three
questions someone actually asks: what is this, when is it from, and what do I
lose if I go back. Everything here is a pure function of the snapshot list, the
clock and the files on disk, so it can be tested without btrfs.
"""

import gettext
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DOMAIN = "zient-backup"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

_update_dir = Path(__file__).resolve().parent.parent / "update"
if str(_update_dir) not in sys.path:
    sys.path.insert(0, str(_update_dir))
import zientsnapshot as snapshot  # noqa: E402

STATE_FILE = Path(os.environ.get("ZIENT_BACKUP_STATE", "/var/lib/zient/last-restore"))
USER_ROOTS = ["~/Documents", "~/Desktop", "~/Downloads", "~/Pictures", "~/Videos", "~/Music"]
SKIP_NAMES = {".cache", "node_modules", "__pycache__", ".git", "Trash"}

# The trash, read directly rather than through gio: the freedesktop spec is
# three files and a directory, and a person who deleted something an hour ago
# wants it back in the same number of steps as on Windows. The snapshots are
# for everything older than the trash.
TRASH_INFO = "[Trash Info]"


def trash_directory(directory=None):
    if directory:
        return Path(directory)
    override = os.environ.get("ZIENT_TRASH")
    if override:
        return Path(override)
    data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(data_home) if data_home else Path.home() / ".local" / "share"
    return base / "Trash"


def parse_trashinfo(text):
    """Path= and DeletionDate= out of a .trashinfo file."""
    fields = {}
    if TRASH_INFO not in text:
        return fields
    for line in text.splitlines():
        if "=" in line and not line.startswith("["):
            key, _, value = line.partition("=")
            fields[key.strip()] = value.strip()
    return fields


def trash_entries(directory=None, now=None):
    """What is in the trash, newest first, with the name it used to have."""
    trash = trash_directory(directory)
    info_dir = trash / "info"
    files_dir = trash / "files"
    entries = []
    if not info_dir.is_dir():
        return entries
    for info in sorted(info_dir.glob("*.trashinfo")):
        fields = parse_trashinfo(info.read_text(encoding="utf-8", errors="replace"))
        original = fields.get("Path", "")
        name = info.name[: -len(".trashinfo")]
        stored = files_dir / name
        entries.append({
            "name": name,
            "original": original,
            "deleted": fields.get("DeletionDate", ""),
            "present": stored.exists(),
            "size": _tree_size(stored) if stored.exists() else 0,
        })
    entries.sort(key=lambda entry: entry["deleted"], reverse=True)
    return entries


def _tree_size(path):
    if path.is_file():
        return path.stat().st_size
    total = 0
    for child in path.rglob("*"):
        if child.is_file():
            total += child.stat().st_size
    return total


def restore_from_trash(name, directory=None, dry_run=False):
    """Put one entry back where it came from. Returns where it went."""
    trash = trash_directory(directory)
    info = trash / "info" / ("%s.trashinfo" % name)
    stored = trash / "files" / name
    if not info.is_file():
        raise FileNotFoundError(_("nothing called %s is in the trash") % name)
    original = parse_trashinfo(info.read_text(encoding="utf-8", errors="replace")).get("Path", "")
    if not original or not original.startswith("/"):
        raise ValueError(_("%s does not say where it came from") % name)
    if not stored.exists():
        raise FileNotFoundError(_("%s is listed but its contents are gone") % name)
    target = Path(original)
    if target.exists():
        raise FileExistsError(_("something is already at %s; move it first") % original)
    if dry_run:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    stored.rename(target)
    info.unlink()
    return target


ID_STAMP = re.compile(r"^(?P<stamp>\d{8}T\d{6}Z)-(?P<reason>.*)$")


def parse_id(snapshot_id):
    match = ID_STAMP.match(snapshot_id or "")
    if not match:
        raise ValueError(_("this does not look like a checkpoint name: %s") % snapshot_id)
    moment = datetime.strptime(match.group("stamp"), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    return moment, match.group("reason") or "manual"


def clock_words(moment, now=None):
    """'9:15 in the morning' rather than '09:15:00Z'."""
    now = now or datetime.now(timezone.utc)
    local = moment.astimezone(now.tzinfo)
    hour = local.hour
    if 4 <= hour < 12:
        part = _("in the morning")
    elif 12 <= hour < 17:
        part = _("in the afternoon")
    elif 17 <= hour < 22:
        part = _("in the evening")
    else:
        part = _("at night")
    return "%d:%02d %s" % (hour, local.minute, part)


def when_words(moment, now=None):
    """The day, in the words someone would use about their own week."""
    now = now or datetime.now(timezone.utc)
    local, today = moment.astimezone(now.tzinfo), now.astimezone(now.tzinfo)
    days = (today.date() - local.date()).days
    clock = clock_words(moment, now)
    if days == 0:
        return _("today at %s") % clock
    if days == 1:
        return _("yesterday at %s") % clock
    if days < 7:
        return _("%(days)d days ago, %(date)s at %(clock)s") % {
            "days": days, "date": local.strftime("%d %B"), "clock": clock}
    return "%s at %s" % (local.strftime("%d %B %Y"), clock)


REASONS = (
    ("before-upgrade", _("before an update")),
    ("before-restore", _("saved automatically before going back")),
    ("before-restore-safety", _("the state you left when you went back")),
    ("auto", _("saved automatically")),
    ("manual", _("saved by you")),
)


def reason_words(reason):
    for key, words in REASONS:
        if reason == key or reason.startswith(key):
            return words
    return reason.replace("-", " ")


def describe(snapshot_id, now=None):
    moment, reason = parse_id(snapshot_id)
    return {"id": snapshot_id, "moment": moment, "when": when_words(moment, now),
            "reason": reason_words(reason),
            "line": _("%(when)s, %(reason)s") % {"when": when_words(moment, now),
                                                 "reason": reason_words(reason)}}


def list_checkpoints(directory=None, now=None):
    return [describe(name, now) for name in snapshot.list_snapshots(directory)]


# --- what changes if you go back -------------------------------------------
def _roots(roots=None):
    return [Path(os.path.expanduser(root)) for root in (roots or USER_ROOTS)]


def changed_since(snapshot_id, roots=None, now=None, limit=5, max_files=20000):
    """Files in your folders that changed after this checkpoint.

    Counted from modification times, which is an estimate: a copy that keeps an
    old timestamp is missed, and a touched file that did not really change is
    counted. The wording says so rather than pretending this is a btrfs diff.
    """
    moment, _reason = parse_id(snapshot_id)
    cutoff = moment.timestamp()
    changed = []
    seen = 0
    for root in _roots(roots):
        if not root.is_dir():
            continue
        for path in _walk(root, max_depth=6):
            seen += 1
            if seen > max_files:
                break
            try:
                if path.stat().st_mtime > cutoff:
                    changed.append(path)
            except OSError:
                continue
    changed.sort(key=lambda item: item.stat().st_mtime, reverse=True)
    return {"count": len(changed), "examples": [str(p) for p in changed[:limit]]}


def _walk(root, max_depth):
    stack = [(root, 0)]
    while stack:
        directory, depth = stack.pop()
        try:
            entries = list(directory.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.name in SKIP_NAMES or entry.name.startswith("."):
                continue
            try:
                if entry.is_dir():
                    if depth < max_depth:
                        stack.append((entry, depth + 1))
                else:
                    yield entry
            except OSError:
                continue


def what_you_lose(snapshot_id, now=None, roots=None, safety_name=None):
    """The sentences shown before anyone presses the button."""
    info = describe(snapshot_id, now)
    changes = changed_since(snapshot_id, roots=roots, now=now)
    safety = safety_name or _("the state you are in now")
    lines = [
        _("You are going back to %(when)s, %(reason)s.") % {"when": info["when"],
                                                            "reason": info["reason"]},
        _("Your files are not deleted. Everything you have now is kept as a separate copy you can start instead: %s.") % safety,
    ]
    if changes["count"]:
        lines.append(_("%d files in your folders changed after that point, so they will look the way they did then.") % changes["count"])
        for example in changes["examples"][:3]:
            lines.append("  " + example)
        lines.append(_("That count comes from file times, not from a full comparison, so it is close rather than exact."))
    else:
        lines.append(_("Nothing in your folders changed after that point."))
    lines.append(_("Programs you installed after that point will not be there until you install them again."))
    lines.append(_("The machine restarts to finish. Nothing is changed until you confirm."))
    return lines


def confirm_question(snapshot_id, now=None, roots=None, safety_name=None):
    return "\n".join(what_you_lose(snapshot_id, now=now, roots=roots, safety_name=safety_name))


# --- going back -------------------------------------------------------------
def safety_name(when=None):
    stamp = (when or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    return "%s-before-restore-safety" % stamp


def restore_plan(snapshot_id, now=None):
    """The steps that make the next start use this checkpoint.

    Nothing is deleted and nothing is overwritten: a safety checkpoint of the
    current state is taken first, then grub is pointed at the older one.
    """
    parse_id(snapshot_id)
    name = safety_name(now)
    return {
        "snapshot": snapshot_id,
        "safety": name,
        "steps": [
            {"what": _("save your current state as a safety copy"),
             "argv": ["zient-snapshot", "--auto", "--reason", "before-restore"]},
            {"what": _("point the next start at the checkpoint"),
             "grubenv": {"zient_default": snapshot_id}},
            {"what": _("restart the machine"), "argv": ["systemctl", "reboot"]},
        ],
        "reboot": True,
    }


def plan_lines(plan):
    return [_("Step %d: %s") % (index, step["what"]) for index, step in enumerate(plan["steps"], 1)]


def undo_plan(now=None):
    """After going back, the safety copy is how you change your mind."""
    name = safety_name(now)
    return {"snapshot": name, "safety": safety_name(now), "steps": [
        {"what": _("point the next start back at the state you left"), "grubenv": {"zient_default": name}},
        {"what": _("restart the machine"), "argv": ["systemctl", "reboot"]},
    ], "reboot": True}


def remember_restore(snapshot_id, safety, path=None):
    path = Path(path or STATE_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("%s\n%s\n" % (snapshot_id, safety), encoding="utf-8")


def last_restore(path=None):
    path = Path(path or STATE_FILE)
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").split()
    if len(lines) < 2:
        return None
    return {"snapshot": lines[0], "safety": lines[1]}
