"""The launcher window: one field, a list, and the keyboard.

Everything about what a query means is in zientlauncher.py. This file shows the
results and runs the thing that was picked.
"""

import gettext
import os
import shutil
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk, Pango  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zientlauncher as launcher  # noqa: E402

DOMAIN = "zient-launcher"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext


class LauncherWindow(Adw.ApplicationWindow):
    def __init__(self, application, text=""):
        super().__init__(application=application)
        self.set_default_size(680, 460)
        self.set_title(_("Search"))

        self.entry = Gtk.SearchEntry()
        self.entry.set_placeholder_text(_("Search apps and files, calculate, convert"))
        self.entry.set_margin_top(12)
        self.entry.set_margin_start(12)
        self.entry.set_margin_end(12)
        self.entry.connect("search-changed", self._on_search)
        self.entry.connect("activate", self._on_activate)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.connect("row-activated", self._on_row)

        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.listbox)
        scroller.set_vexpand(True)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.append(self.entry)
        box.append(scroller)
        self.set_content(box)

        self.results = []
        if text:
            self.entry.set_text(text)
        self._on_search(self.entry)

    def _on_search(self, entry):
        text = entry.get_text()
        self.results = launcher.query(text) if text.strip() else []
        while self.listbox.get_first_child():
            self.listbox.remove(self.listbox.get_first_child())
        for result in self.results:
            self.listbox.append(self._row(result))

    def _row(self, result):
        row = Gtk.ListBoxRow()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_margin_top(6)
        box.set_margin_bottom(6)
        box.set_margin_start(8)
        box.set_margin_end(8)

        title = Gtk.Label(label=result["line"], xalign=0)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        # Arabic has to read right to left even inside a left-to-right window.
        title.set_direction(Gtk.TextDirection.RTL if result.get("direction") == "rtl"
                            else Gtk.TextDirection.LTR)
        title.add_css_class("title-4")
        box.append(title)

        if result.get("detail"):
            detail = Gtk.Label(label=result["detail"], xalign=0)
            detail.add_css_class("dim-label")
            detail.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            box.append(detail)

        row.set_child(box)
        row.result = result
        return row

    def _on_activate(self, _entry):
        row = self.listbox.get_row_at_index(0)
        if row is not None:
            self._on_row(self.listbox, row)

    def _on_row(self, _listbox, row):
        result = getattr(row, "result", None)
        if not result:
            return
        kind = result["kind"]
        if kind == "app":
            subprocess.Popen(result["detail"].split())
        elif kind == "file":
            subprocess.Popen(["zient-preview", result["detail"]])
        else:
            self._copy(result["line"])
        self.close()

    def _copy(self, text):
        self.get_clipboard().set(text)


class LauncherApp(Adw.Application):
    def __init__(self, text=""):
        super().__init__(application_id="io.zient.Launcher")
        self.text = text

    def do_activate(self):
        window = LauncherWindow(self, self.text)
        window.present()


def run(text=""):
    return LauncherApp(text).run([sys.argv[0]])
