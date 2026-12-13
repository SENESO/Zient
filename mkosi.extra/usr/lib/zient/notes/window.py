"""The Notes window: a list on the left, the note on the right.

Arabic is the reason the editor sets its own direction: a note written in Arabic
reads right to left even when the rest of the window does not.
"""

import gettext
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zientnotes as notes  # noqa: E402
import zienttext as text  # noqa: E402

DOMAIN = "zient-notes"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext


class NotesWindow(Adw.ApplicationWindow):
    def __init__(self, application, database=None):
        super().__init__(application=application)
        self.set_default_size(900, 620)
        self.set_title(_("Notes"))
        self.connection = notes.connect(database)
        self.current = None

        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-selected", self._on_selected)

        self.title_entry = Gtk.Entry()
        self.title_entry.set_placeholder_text(_("Title"))
        self.title_entry.connect("changed", self._on_changed)

        self.body_view = Gtk.TextView()
        self.body_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.body_view.get_buffer().connect("changed", self._on_changed)

        self.meta = Gtk.Label(xalign=0)
        self.meta.add_css_class("dim-label")

        editor = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        editor.set_margin_top(12)
        editor.set_margin_bottom(12)
        editor.set_margin_start(12)
        editor.set_margin_end(12)
        editor.append(self.title_entry)
        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.body_view)
        scroller.set_vexpand(True)
        editor.append(scroller)
        editor.append(self.meta)
        editor.append(self._actions())

        split = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        left = Gtk.ScrolledWindow()
        left.set_child(self.listbox)
        left.set_size_request(260, -1)
        split.set_start_child(left)
        split.set_end_child(editor)
        split.set_position(280)

        header = Adw.HeaderBar()
        new_button = Gtk.Button(icon_name="list-add-symbolic")
        new_button.set_tooltip_text(_("New note"))
        new_button.connect("clicked", self._on_new)
        header.pack_start(new_button)
        self.stack_button = Gtk.ToggleButton(label=_("Reminders"))
        self.stack_button.connect("toggled", self._on_toggle)
        header.pack_end(self.stack_button)

        bar = Adw.ToolbarView()
        bar.add_top_bar(header)
        bar.set_content(split)
        self.set_content(bar)
        self.reload()

    def _actions(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        remind = Gtk.Button(label=_("Turn into a reminder"))
        remind.connect("clicked", self._on_remind)
        delete = Gtk.Button(label=_("Delete"))
        delete.add_css_class("destructive-action")
        delete.connect("clicked", self._on_delete)
        box.append(remind)
        box.append(delete)
        return box

    # --- data --------------------------------------------------------------
    def reload(self):
        while self.listbox.get_first_child():
            self.listbox.remove(self.listbox.get_first_child())
        if self.stack_button.get_active():
            for reminder in notes.list_reminders(self.connection, include_done=True):
                self.listbox.append(self._row(reminder["title"], reminder["due_at"] or "",
                                              reminder["direction"], reminder))
        else:
            for note in notes.list_notes(self.connection):
                self.listbox.append(self._row(note["title"] or _("(no title)"),
                                              note["body"][:60], note["direction"], note))

    def _row(self, title, subtitle, direction, payload):
        row = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(10)
        box.set_margin_end(10)
        label = Gtk.Label(label=title, xalign=0)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_direction(Gtk.TextDirection.RTL if direction == "rtl" else Gtk.TextDirection.LTR)
        box.append(label)
        if subtitle:
            small = Gtk.Label(label=subtitle, xalign=0)
            small.add_css_class("dim-label")
            small.set_ellipsize(Pango.EllipsizeMode.END)
            small.set_direction(Gtk.TextDirection.RTL if direction == "rtl" else Gtk.TextDirection.LTR)
            box.append(small)
        row.set_child(box)
        row.payload = payload
        return row

    def _on_selected(self, _listbox, row):
        if row is None:
            return
        payload = row.payload
        if "body" in payload:
            self.current = payload
            self.title_entry.set_text(payload["title"])
            self.body_view.get_buffer().set_text(payload["body"])
            self._set_direction(payload["direction"])
            linked = notes.reminders_for_note(self.connection, payload["uuid"])
            self.meta.set_text(_("%d reminders") % len(linked) if linked else _("no reminders"))
        else:
            self.current = None
            self.title_entry.set_text(payload["title"])
            body = ""
            if payload.get("note_uuid"):
                note = notes.get_note(self.connection, payload["note_uuid"])
                body = note["body"] if note else ""
            self.body_view.get_buffer().set_text(body)
            self._set_direction(payload["direction"])
            self.meta.set_text(_("due %s") % (payload["due_at"] or _("no date")))

    def _set_direction(self, direction):
        value = Gtk.TextDirection.RTL if direction == "rtl" else Gtk.TextDirection.LTR
        self.body_view.set_direction(value)
        self.title_entry.set_direction(value)

    def _on_changed(self, *_args):
        if not self.current:
            return
        buffer = self.body_view.get_buffer()
        body = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False)
        direction = text.direction_for_body(self.title_entry.get_text() + "\n" + body)
        self._set_direction(direction)
        notes.update_note(self.connection, self.current["uuid"],
                          title=self.title_entry.get_text(), body=body)
        self.current["direction"] = direction

    # --- buttons -----------------------------------------------------------
    def _on_new(self, *_args):
        note = notes.add_note(self.connection, _("New note"), "")
        self.reload()
        self.title_entry.grab_focus()
        self.current = note

    def _on_remind(self, *_args):
        if not self.current or "body" not in self.current:
            return
        notes.note_to_reminder(self.connection, self.current["uuid"])
        self.reload()
        self.meta.set_text(_("a reminder was added"))

    def _on_delete(self, *_args):
        if not self.current:
            return
        if "body" in self.current:
            notes.delete_note(self.connection, self.current["uuid"])
        else:
            notes.delete_reminder(self.connection, self.current["uuid"])
        self.current = None
        self.title_entry.set_text("")
        self.body_view.get_buffer().set_text("")
        self.reload()

    def _on_toggle(self, button):
        self.current = None
        self.reload()
        self.meta.set_text(_("reminders") if button.get_active() else _("notes"))


class NotesApp(Adw.Application):
    def __init__(self, database=None):
        super().__init__(application_id="io.zient.Notes")
        self.database = database

    def do_activate(self):
        NotesWindow(self, self.database).present()


def run(database=None):
    return NotesApp(database).run([sys.argv[0]])
