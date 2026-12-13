"""The store's install queue: one operation at a time, written down.

The queue is a file, not a process. That is the whole design: a person presses
install, closes the store, and the operation is still there when it comes back;
the machine reboots mid-install and the queue says what was happening. Progress
is a number the tool itself printed, never a timer counting up.

States: waiting, running, done, failed, cancelled. A failed operation stays in
the queue with its reason, and retrying adds a new entry rather than erasing the
old one, so a person can see that something was tried and what came back.
"""
import json
import os
import re
import uuid

QUEUE_PATH = "/var/lib/zient/store/queue.json"
STATES = ("waiting", "running", "done", "failed", "cancelled")

# apt and flatpak both print a percentage; both are read the same way.
PERCENT = re.compile(r"(\d{1,3})\s*%")


def _(message):
    return message


def parse_percent(line):
    """The percentage a tool printed on this line, as a fraction, or None.

    Real output, both shapes:
        Get:12 http://... 45%
        Progress: 12%
    A line with no number is not progress, and the queue does not invent one.
    """
    found = PERCENT.search(line or "")
    if not found:
        return None
    value = int(found.group(1))
    if value < 0 or value > 100:
        return None
    return value / 100.0


def parse_step(line):
    """What the tool is doing now, in the tool's own words, or None."""
    line = (line or "").strip()
    if not line:
        return None
    for prefix in ("Unpacking ", "Setting up ", "Preparing ", "Installing ", "Downloading "):
        if line.startswith(prefix):
            return line
    return None


class Queue:
    def __init__(self, path=QUEUE_PATH):
        self.path = path
        self.entries = []
        self.load()

    # -- storage ---------------------------------------------------------
    def load(self):
        try:
            with open(self.path, encoding="utf-8") as handle:
                document = json.load(handle)
        except (FileNotFoundError, ValueError):
            self.entries = []
            return self.entries
        self.entries = [entry for entry in document.get("entries", [])
                        if entry.get("state") in STATES]
        return self.entries

    def save(self):
        """Write the whole queue, atomically.

        A half-written queue is worse than no queue: the next start would read
        it and believe it. os.replace is one rename, so a reader sees the old
        file or the new one.
        """
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        temporary = self.path + ".new"
        with open(temporary, "w", encoding="utf-8") as handle:
            json.dump({"schema": 1, "entries": self.entries}, handle, ensure_ascii=False, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)
        return self.path

    # -- entries ---------------------------------------------------------
    def add(self, app_id, name, route):
        entry = {
            "id": uuid.uuid4().hex[:12],
            "app": app_id,
            "name": name,
            "route": route,
            "state": "waiting",
            "progress": 0.0,
            "message": "",
            "error": "",
            "cancel_requested": False,
        }
        self.entries.append(entry)
        self.save()
        return entry

    def get(self, entry_id):
        for entry in self.entries:
            if entry["id"] == entry_id:
                return entry
        raise KeyError(entry_id)

    def next(self):
        """The next thing to run: the oldest entry still waiting."""
        for entry in self.entries:
            if entry["state"] == "waiting":
                return entry
        return None

    def start(self, entry_id):
        entry = self.get(entry_id)
        entry["state"] = "running"
        entry["message"] = _("starting")
        self.save()
        return entry

    def progress(self, entry_id, fraction=None, message=None):
        entry = self.get(entry_id)
        if fraction is not None:
            fraction = max(0.0, min(1.0, float(fraction)))
            # Never let the bar go backwards: a second tool reporting its own
            # 0% would otherwise undo the work the first one finished.
            entry["progress"] = max(entry.get("progress", 0.0), fraction)
        if message:
            entry["message"] = message
        self.save()
        return entry

    def done(self, entry_id):
        entry = self.get(entry_id)
        entry["state"] = "done"
        entry["progress"] = 1.0
        entry["message"] = _("installed")
        self.save()
        return entry

    def fail(self, entry_id, reason):
        entry = self.get(entry_id)
        entry["state"] = "failed"
        entry["error"] = reason
        entry["message"] = _("failed")
        self.save()
        return entry

    def cancel(self, entry_id):
        """Stop it now if it has not started; ask it to stop if it has.

        A running operation is not killed: dpkg in the middle of a write cannot
        be interrupted without leaving the machine broken. The request is
        recorded and the runner stops between steps.
        """
        entry = self.get(entry_id)
        if entry["state"] == "waiting":
            entry["state"] = "cancelled"
            entry["message"] = _("cancelled")
        elif entry["state"] == "running":
            entry["cancel_requested"] = True
            entry["message"] = _("stopping after this step")
        self.save()
        return entry

    def cancelled(self, entry_id):
        return bool(self.get(entry_id).get("cancel_requested"))

    def retry(self, entry_id):
        original = self.get(entry_id)
        entry = self.add(original["app"], original["name"], original["route"])
        original["message"] = _("failed")
        self.save()
        return entry

    def clear_finished(self):
        before = len(self.entries)
        self.entries = [entry for entry in self.entries if entry["state"] not in ("done", "cancelled")]
        if len(self.entries) != before:
            self.save()
        return before - len(self.entries)

    def running(self):
        return [entry for entry in self.entries if entry["state"] == "running"]

    def pending(self):
        return [entry for entry in self.entries if entry["state"] == "waiting"]

    def summary(self):
        """What the queue screen shows when it opens."""
        counts = {state: 0 for state in STATES}
        for entry in self.entries:
            counts[entry["state"]] = counts.get(entry["state"], 0) + 1
        return counts
