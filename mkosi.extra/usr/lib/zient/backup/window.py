"""The backup window: a list of moments, and one button that goes back.

No jargon on this screen. Each row says when the checkpoint is from and why it
exists; choosing one shows exactly what changes before anything happens.
"""

import gettext
import os
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk, Pango  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zientbackup as backup  # noqa: E402

DOMAIN = "zient-backup"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext


class BackupWindow(Adw.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application)
        self.set_default_size(720, 560)
        self.set_title(_("Backups"))

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.connect("row-activated", self._on_row)

        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.listbox)
        scroller.set_vexpand(True)

        header = Adw.HeaderBar()
        save = Gtk.Button(label=_("Save a checkpoint now"))
        save.connect("clicked", self._on_save)
        header.pack_start(save)

        undo = Gtk.Button(label=_("Undo the last restore"))
        undo.connect("clicked", self._on_undo)
        header.pack_end(undo)

        bar = Adw.ToolbarView()
        bar.add_top_bar(header)
        bar.set_content(scroller)
        self.set_content(bar)
        self.reload()

    def reload(self):
        while self.listbox.get_first_child():
            self.listbox.remove(self.listbox.get_first_child())
        checkpoints = backup.list_checkpoints()
        if not checkpoints:
            row = Gtk.ListBoxRow()
            label = Gtk.Label(label=_("There are no checkpoints yet. Save one now, and "
                                      "updates make one on their own."), wrap=True)
            label.set_margin_top(24)
            label.set_margin_bottom(24)
            row.set_child(label)
            self.listbox.append(row)
            return
        for checkpoint in checkpoints:
            self.listbox.append(self._row(checkpoint))

    def _row(self, checkpoint):
        row = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(14)
        box.set_margin_end(14)
        title = Gtk.Label(label=checkpoint["line"], xalign=0)
        title.add_css_class("title-4")
        title.set_ellipsize(Pango.EllipsizeMode.END)
        box.append(title)
        detail = Gtk.Label(label=checkpoint["id"], xalign=0)
        detail.add_css_class("dim-label")
        box.append(detail)
        row.set_child(box)
        row.checkpoint = checkpoint
        return row

    def _on_row(self, _listbox, row):
        checkpoint = getattr(row, "checkpoint", None)
        if not checkpoint:
            return
        safety = backup.safety_name()
        lines = backup.what_you_lose(checkpoint["id"], safety_name=safety)
        dialog = Adw.MessageDialog(transient_for=self, heading=_("Go back to this?"),
                                   body="\n".join(lines))
        dialog.add_response("cancel", _("Keep things as they are"))
        dialog.add_response("go", _("Go back and restart"))
        dialog.set_response_appearance("go", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", self._on_answer, checkpoint["id"])
        dialog.present()

    def _on_answer(self, _dialog, response, snapshot_id):
        if response != "go":
            return
        plan = backup.restore_plan(snapshot_id)
        backup.remember_restore(snapshot_id, plan["safety"])
        for step in plan["steps"]:
            if "argv" not in step:
                continue
            command = step["argv"]
            if command[0] == "zient-snapshot":
                subprocess.Popen(["pkexec"] + command)
            elif command[0] == "systemctl":
                subprocess.Popen(command)

    def _on_save(self, *_args):
        subprocess.Popen(["pkexec", "zient-snapshot", "--auto", "--reason", "manual"])
        self.reload()

    def _on_undo(self, *_args):
        last = backup.last_restore()
        if not last:
            dialog = Adw.MessageDialog(transient_for=self, heading=_("Nothing to undo"),
                                       body=_("You have not gone back to a checkpoint on this machine."))
            dialog.add_response("close", _("Close"))
            dialog.present()
            return
        dialog = Adw.MessageDialog(transient_for=self, heading=_("Undo the last restore?"),
                                   body=_("This restarts and starts the state you had before you went back: %s") % last["safety"])
        dialog.add_response("cancel", _("Keep things as they are"))
        dialog.add_response("go", _("Undo and restart"))
        dialog.set_response_appearance("go", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", self._on_undo_answer, last)
        dialog.present()

    def _on_undo_answer(self, _dialog, response, last):
        if response != "go":
            return
        subprocess.Popen(["pkexec", "zient-backup", "undo", "--yes", "--reboot"])


class BackupApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.zient.Backup")

    def do_activate(self):
        BackupWindow(self).present()


def run():
    return BackupApp().run([sys.argv[0]])
