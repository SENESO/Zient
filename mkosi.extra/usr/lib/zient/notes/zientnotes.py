"""Notes and reminders in one local store.

There is no server here and no account. Sync means two machines exchanging a
bundle file: every record carries a uuid, a revision and the time it last
changed, so merging two bundles is a decision per record, not a guess. Anything
either side deleted stays as a tombstone, so a delete does not come back the
next time the other machine syncs.
"""

import gettext
import json
import os
import re
import sqlite3
import sys
import uuid as uuid_module
from datetime import datetime, timedelta, timezone
from pathlib import Path

DOMAIN = "zient-notes"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

_text_dir = Path(__file__).resolve().parent.parent / "text"
if str(_text_dir) not in sys.path:
    sys.path.insert(0, str(_text_dir))
import zienttext as text  # noqa: E402
sys.modules.setdefault("zienttext", text)

DB_PATH = Path(os.environ.get("ZIENT_NOTES_DB",
                              Path.home() / ".local/share/zient/notes/notes.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    uuid TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    rev INTEGER NOT NULL DEFAULT 1,
    deleted INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS reminders (
    uuid TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    due_at TEXT,
    done INTEGER NOT NULL DEFAULT 0,
    note_uuid TEXT,
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    rev INTEGER NOT NULL DEFAULT 1,
    deleted INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS reminders_note ON reminders(note_uuid);
CREATE INDEX IF NOT EXISTS reminders_due ON reminders(due_at);
"""


def now():
    """One clock, in UTC, sortable as a string."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def connect(path=None):
    path = Path(path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    connection.commit()
    return connection


def _row_to_note(row):
    note = dict(row)
    note["deleted"] = bool(note["deleted"])
    note["direction"] = text.direction_for_body(note["title"] + "\n" + note["body"])
    return note


def _row_to_reminder(row):
    reminder = dict(row)
    reminder["done"] = bool(reminder["done"])
    reminder["deleted"] = bool(reminder["deleted"])
    reminder["direction"] = text.direction_for_body(reminder["title"])
    return reminder


# --- notes ------------------------------------------------------------------
def add_note(connection, title, body="", when=None):
    if not (title or "").strip() and not (body or "").strip():
        raise ValueError(_("a note needs a title or a body"))
    stamp = when or now()
    note_uuid = str(uuid_module.uuid4())
    connection.execute(
        "INSERT INTO notes (uuid, title, body, created, updated, rev, deleted) VALUES (?,?,?,?,?,1,0)",
        (note_uuid, title or "", body or "", stamp, stamp))
    connection.commit()
    return get_note(connection, note_uuid)


def get_note(connection, note_uuid):
    row = connection.execute("SELECT * FROM notes WHERE uuid = ?", (note_uuid,)).fetchone()
    return _row_to_note(row) if row else None


def update_note(connection, note_uuid, title=None, body=None, when=None):
    note = get_note(connection, note_uuid)
    if not note or note["deleted"]:
        raise KeyError(_("no note with that id"))
    stamp = when or now()
    connection.execute(
        "UPDATE notes SET title = ?, body = ?, updated = ?, rev = rev + 1 WHERE uuid = ?",
        (note["title"] if title is None else title,
         note["body"] if body is None else body, stamp, note_uuid))
    connection.commit()
    return get_note(connection, note_uuid)


def delete_note(connection, note_uuid, when=None):
    """A delete is a tombstone, so it survives a sync from another machine."""
    stamp = when or now()
    connection.execute(
        "UPDATE notes SET deleted = 1, updated = ?, rev = rev + 1 WHERE uuid = ?",
        (stamp, note_uuid))
    connection.execute(
        "UPDATE reminders SET deleted = 1, updated = ?, rev = rev + 1 WHERE note_uuid = ?",
        (stamp, note_uuid))
    connection.commit()
    return True


def list_notes(connection, query=None, include_deleted=False):
    rows = connection.execute(
        "SELECT * FROM notes WHERE deleted = 0 OR ? ORDER BY updated DESC", (1 if include_deleted else 0,)
    ).fetchall()
    notes = [_row_to_note(row) for row in rows]
    if query:
        folded = text.fold(query)
        notes = [note for note in notes
                 if folded in text.fold(note["title"]) or folded in text.fold(note["body"])]
    return notes


# --- reminders --------------------------------------------------------------
DUE_FORMATS = ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d")
RELATIVE = re.compile(r"^\+(?P<count>\d+)\s*(?P<unit>m|min|h|hour|d|day|w|week)$", re.IGNORECASE)
RELATIVE_UNITS = {"m": "minutes", "min": "minutes", "h": "hours", "hour": "hours",
                  "d": "days", "day": "days", "w": "weeks", "week": "weeks"}


def parse_due(value, when=None):
    """'2026-12-14 09:00', '2026-12-14', or '+2h'. Empty means no due date."""
    if not value:
        return None
    value = value.strip()
    match = RELATIVE.match(value)
    base = when or datetime.now(timezone.utc)
    if match:
        count = int(match.group("count"))
        unit = RELATIVE_UNITS[match.group("unit").lower()]
        return (base + timedelta(**{unit: count})).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for pattern in DUE_FORMATS:
        try:
            parsed = datetime.strptime(value, pattern)
        except ValueError:
            continue
        return parsed.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
    raise ValueError(_("I could not read that time: %s") % value)


def add_reminder(connection, title, due_at=None, note_uuid=None, when=None):
    if not (title or "").strip() and not note_uuid:
        raise ValueError(_("a reminder needs a title or a note"))
    if note_uuid and not get_note(connection, note_uuid):
        raise KeyError(_("no note with that id"))
    stamp = when or now()
    reminder_uuid = str(uuid_module.uuid4())
    connection.execute(
        "INSERT INTO reminders (uuid, title, due_at, done, note_uuid, created, updated, rev, deleted)"
        " VALUES (?,?,?,0,?,?,?,1,0)",
        (reminder_uuid, title or "", parse_due(due_at, when=when and datetime.fromisoformat(when.replace("Z", "+00:00"))),
         note_uuid, stamp, stamp))
    connection.commit()
    return get_reminder(connection, reminder_uuid)


def get_reminder(connection, reminder_uuid):
    row = connection.execute("SELECT * FROM reminders WHERE uuid = ?", (reminder_uuid,)).fetchone()
    return _row_to_reminder(row) if row else None


def update_reminder(connection, reminder_uuid, title=None, due_at=None, when=None):
    reminder = get_reminder(connection, reminder_uuid)
    if not reminder or reminder["deleted"]:
        raise KeyError(_("no reminder with that id"))
    stamp = when or now()
    connection.execute(
        "UPDATE reminders SET title = ?, due_at = ?, updated = ?, rev = rev + 1 WHERE uuid = ?",
        (reminder["title"] if title is None else title,
         reminder["due_at"] if due_at is None else parse_due(due_at), stamp, reminder_uuid))
    connection.commit()
    return get_reminder(connection, reminder_uuid)


def complete_reminder(connection, reminder_uuid, done=True, when=None):
    reminder = get_reminder(connection, reminder_uuid)
    if not reminder or reminder["deleted"]:
        raise KeyError(_("no reminder with that id"))
    connection.execute(
        "UPDATE reminders SET done = ?, updated = ?, rev = rev + 1 WHERE uuid = ?",
        (1 if done else 0, when or now(), reminder_uuid))
    connection.commit()
    return get_reminder(connection, reminder_uuid)


def delete_reminder(connection, reminder_uuid, when=None):
    connection.execute(
        "UPDATE reminders SET deleted = 1, updated = ?, rev = rev + 1 WHERE uuid = ?",
        (when or now(), reminder_uuid))
    connection.commit()
    return True


def note_to_reminder(connection, note_uuid, due_at=None, when=None):
    """Turn a note into a reminder that still points at the note."""
    note = get_note(connection, note_uuid)
    if not note or note["deleted"]:
        raise KeyError(_("no note with that id"))
    title = note["title"] or (note["body"].strip().splitlines() or [""])[0][:60]
    return add_reminder(connection, title, due_at=due_at, note_uuid=note_uuid, when=when)


def reminders_for_note(connection, note_uuid):
    rows = connection.execute(
        "SELECT * FROM reminders WHERE note_uuid = ? AND deleted = 0 ORDER BY due_at IS NULL, due_at",
        (note_uuid,)).fetchall()
    return [_row_to_reminder(row) for row in rows]


def list_reminders(connection, include_done=False, note_uuid=None):
    sql = "SELECT * FROM reminders WHERE deleted = 0"
    params = []
    if not include_done:
        sql += " AND done = 0"
    if note_uuid:
        sql += " AND note_uuid = ?"
        params.append(note_uuid)
    sql += " ORDER BY due_at IS NULL, due_at, updated DESC"
    return [_row_to_reminder(row) for row in connection.execute(sql, params).fetchall()]


def due_now(connection, at=None):
    """What is due at or before now, earliest first, and not done."""
    moment = at or now()
    rows = connection.execute(
        "SELECT * FROM reminders WHERE deleted = 0 AND done = 0 AND due_at IS NOT NULL"
        " AND due_at <= ? ORDER BY due_at", (moment,)).fetchall()
    return [_row_to_reminder(row) for row in rows]


def search(connection, query):
    """Notes and reminders together, matching either spelling of a word."""
    folded = text.fold(query)
    if not folded:
        return []
    hits = []
    for note in list_notes(connection):
        haystack = text.fold(note["title"] + " " + note["body"])
        if folded in haystack:
            hits.append({"kind": "note", "uuid": note["uuid"], "title": note["title"],
                         "direction": note["direction"]})
    for reminder in list_reminders(connection, include_done=True):
        if folded in text.fold(reminder["title"]):
            hits.append({"kind": "reminder", "uuid": reminder["uuid"],
                         "title": reminder["title"], "direction": reminder["direction"]})
    return hits


# --- sync -------------------------------------------------------------------
def _all_records(connection):
    records = []
    for row in connection.execute("SELECT * FROM notes").fetchall():
        note = dict(row)
        note["kind"] = "note"
        records.append(note)
    for row in connection.execute("SELECT * FROM reminders").fetchall():
        reminder = dict(row)
        reminder["kind"] = "reminder"
        records.append(reminder)
    return records


def export_bundle(connection, device="zient", exported=None):
    return {"schema": 1, "device": device, "exported": exported or now(),
            "records": _all_records(connection)}


def winner(local, remote):
    """Which version of one record survives a merge.

    Newest change wins; equal timestamps fall back to the higher revision, then
    to the uuid, so two machines always reach the same answer without talking.
    """
    local_key = (local.get("updated") or "", local.get("rev") or 0, local.get("uuid") or "")
    remote_key = (remote.get("updated") or "", remote.get("rev") or 0, remote.get("uuid") or "")
    return "remote" if remote_key > local_key else "local"


def _write_record(connection, record):
    kind = record.get("kind")
    if kind == "note":
        connection.execute(
            "INSERT INTO notes (uuid, title, body, created, updated, rev, deleted) VALUES (?,?,?,?,?,?,?)"
            " ON CONFLICT(uuid) DO UPDATE SET title=excluded.title, body=excluded.body,"
            " updated=excluded.updated, rev=excluded.rev, deleted=excluded.deleted",
            (record["uuid"], record.get("title", ""), record.get("body", ""),
             record.get("created") or now(), record.get("updated") or now(),
             int(record.get("rev") or 1), int(bool(record.get("deleted")))))
    elif kind == "reminder":
        connection.execute(
            "INSERT INTO reminders (uuid, title, due_at, done, note_uuid, created, updated, rev, deleted)"
            " VALUES (?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(uuid) DO UPDATE SET title=excluded.title, due_at=excluded.due_at,"
            " done=excluded.done, note_uuid=excluded.note_uuid, updated=excluded.updated,"
            " rev=excluded.rev, deleted=excluded.deleted",
            (record["uuid"], record.get("title", ""), record.get("due_at"),
             1 if record.get("done") else 0, record.get("note_uuid"),
             record.get("created") or now(), record.get("updated") or now(),
             int(record.get("rev") or 1), int(bool(record.get("deleted")))))
    else:
        raise ValueError(_("a bundle record is a note or a reminder, not %s") % kind)


def import_bundle(connection, bundle):
    """Merge a bundle in. Same input twice changes nothing the second time."""
    if bundle.get("schema") != 1:
        raise ValueError(_("this bundle is not version 1"))
    added = updated = kept = 0
    for record in bundle.get("records", []):
        kind = record.get("kind")
        if kind not in ("note", "reminder"):
            raise ValueError(_("a bundle record is a note or a reminder, not %s") % kind)
        table = "notes" if kind == "note" else "reminders"
        row = connection.execute("SELECT * FROM %s WHERE uuid = ?" % table, (record["uuid"],)).fetchone()
        if row is None:
            _write_record(connection, record)
            added += 1
            continue
        local = dict(row)
        local["kind"] = kind
        if winner(local, record) == "remote":
            _write_record(connection, record)
            updated += 1
        else:
            kept += 1
    connection.commit()
    return {"added": added, "updated": updated, "kept": kept}


def sync_folder(connection, directory, device="zient"):
    """Exchange bundles through a folder. No server, works offline.

    Every bundle in the folder is merged in, then this machine writes its own.
    Bundles are never deleted: the next machine merges them again, which is safe
    because merging is idempotent.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    totals = {"added": 0, "updated": 0, "kept": 0, "bundles": 0}
    for path in sorted(directory.glob("*.json")):
        try:
            bundle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if bundle.get("device") == device:
            continue
        stats = import_bundle(connection, bundle)
        totals["bundles"] += 1
        for key in ("added", "updated", "kept"):
            totals[key] += stats[key]
    target = directory / ("%s.json" % device)
    target.write_text(json.dumps(export_bundle(connection, device=device), ensure_ascii=False, indent=2),
                      encoding="utf-8")
    totals["wrote"] = str(target)
    return totals
