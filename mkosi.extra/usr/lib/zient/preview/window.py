"""The Preview window: a page, a toolbar, and an undo list.

Kept apart from the command line so that everything above can be tested with no
display. Nothing here decides what a change means; zientpreview.py does.
"""

import gettext
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk, Pango  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zientpreview as preview  # noqa: E402

DOMAIN = "zient-preview"
LOCALEDIR = os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale")
_ = gettext.translation(DOMAIN, localedir=LOCALEDIR, fallback=True).gettext

ZOOM_STEPS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0)


class PreviewWindow(Adw.ApplicationWindow):
    def __init__(self, application, path):
        super().__init__(application=application)
        self.path = Path(path)
        self.kind = preview.kind_for(self.path)
        self.image = None
        self.page = 1
        self.pages = 1
        self.undo = []
        self.zoom = 1.0
        self.mode = None

        self.set_default_size(1000, 720)
        self.set_title(self.path.name)

        self.picture = Gtk.Picture()
        self.picture.set_can_shrink(True)
        self.picture.set_content_fit(Gtk.ContentFit.CONTAIN)

        scroller = Gtk.ScrolledWindow()
        scroller.set_child(self.picture)
        scroller.set_vexpand(True)

        self.status = Gtk.Label()
        self.status.add_css_class("dim-label")
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.set_margin_top(6)
        self.status.set_margin_bottom(6)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(scroller)
        box.append(self.status)
        self.set_content(box)

        header = Adw.HeaderBar()
        self.set_titlebar(self._titlebar(header))
        self._load()
        self._refresh()

    # --- chrome ------------------------------------------------------------
    def _titlebar(self, header):
        bar = Adw.ToolbarView()
        bar.add_top_bar(header)
        bar.add_top_bar(self._menu_bar())

        open_button = Gtk.Button(icon_name="document-open-symbolic")
        open_button.set_tooltip_text(_("Open another file"))
        open_button.connect("clicked", self._on_open)
        header.pack_start(open_button)

        for icon, tooltip, handler in (
            ("object-rotate-left-symbolic", _("Rotate left"), lambda *_: self._rotate(-90)),
            ("object-rotate-right-symbolic", _("Rotate right"), lambda *_: self._rotate(90)),
            ("object-flip-horizontal-symbolic", _("Flip"), lambda *_: self._flip()),
            ("edit-crop-symbolic", _("Crop to the middle"), lambda *_: self._crop_middle()),
        ):
            button = Gtk.Button(icon_name=icon)
            button.set_tooltip_text(tooltip)
            button.connect("clicked", handler)
            header.pack_start(button)

        annotate = Gtk.MenuButton(icon_name="draw-text-symbolic")
        annotate.set_tooltip_text(_("Annotate"))
        annotate.set_popover(self._annotate_popover())
        header.pack_start(annotate)

        self.save_button = Gtk.Button(label=_("Save a copy"))
        self.save_button.add_css_class("suggested-action")
        self.save_button.connect("clicked", self._on_save)
        header.pack_end(self.save_button)

        self.undo_button = Gtk.Button(icon_name="edit-undo-symbolic")
        self.undo_button.set_tooltip_text(_("Undo"))
        self.undo_button.connect("clicked", self._on_undo)
        header.pack_end(self.undo_button)

        if self.kind == "pdf":
            self.page_label = Gtk.Label()
            back = Gtk.Button(icon_name="go-previous-symbolic")
            back.connect("clicked", lambda *_: self._turn(-1))
            forward = Gtk.Button(icon_name="go-next-symbolic")
            forward.connect("clicked", lambda *_: self._turn(1))
            header.pack_end(forward)
            header.pack_end(self.page_label)
            header.pack_end(back)
        return bar

    def _menu_bar(self):
        """File, Edit, View, Tools, Help, with this machine's shortcuts."""
        builder = Gtk.Builder.new_from_string(_menu_xml(preview.menus()), -1)
        menu_bar = builder.get_object("menubar")
        actions = {
            "open": self._on_open,
            "save-as": self._on_save,
            "close": lambda *_: self.close(),
            "quit": lambda *_: self.get_application().quit(),
            "undo": self._on_undo,
            "redo": lambda *_: self._say(_("Redo is not here yet")),
            "copy": lambda *_: self._say(_("Copy takes the whole image")),
            "paste": lambda *_: self._say(_("Paste needs a clipboard image")),
            "delete": lambda *_: self._say(_("Deleting a page is not here yet")),
            "zoom-in": lambda *_: self._zoom(1),
            "zoom-out": lambda *_: self._zoom(-1),
            "zoom-reset": lambda *_: self._zoom(0),
            "fullscreen": self._toggle_fullscreen,
            "rotate-left": lambda *_: self._rotate(-90),
            "rotate-right": lambda *_: self._rotate(90),
            "crop": lambda *_: self._crop_middle(),
            "annotate": lambda *_: self._annotate("highlight"),
            "sign": self._on_sign,
            "convert": self._on_save,
            "shortcuts": self._show_shortcuts,
            "about": self._show_about,
        }
        for name, handler in actions.items():
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", handler)
            self.add_action(action)
        for menu in preview.menus():
            for item in menu["items"]:
                if item.get("accel"):
                    self.get_application().set_accels_for_action("win.%s" % item["id"], [item["accel"]])
        return menu_bar

    def _zoom(self, step):
        if not self.image:
            return
        if step == 0:
            self.zoom = 1.0
        else:
            index = ZOOM_STEPS.index(self.zoom) if self.zoom in ZOOM_STEPS else 3
            self.zoom = ZOOM_STEPS[min(max(0, index + step), len(ZOOM_STEPS) - 1)]
        self._say(_("zoom: %d%%") % round(self.zoom * 100))

    def _toggle_fullscreen(self, *_args):
        if self.is_fullscreen():
            self.unfullscreen()
        else:
            self.fullscreen()

    def _show_shortcuts(self, *_args):
        import zientkeys

        profile = zientkeys.load()
        lines = ["%-28s %s" % (action, keys) for action, keys in sorted(profile["app"].items())]
        dialog = Adw.MessageDialog(transient_for=self,
                                   heading=_("Keyboard shortcuts (%s)") % profile["profile"],
                                   body="\n".join(lines))
        dialog.add_response("close", _("Close"))
        dialog.present()

    def _show_about(self, *_args):
        about = Adw.AboutDialog(application_name=_("Preview"),
                                application_icon="io.zient.Preview",
                                developer_name="Zient",
                                version="0.1",
                                comments=_("Open a file, then annotate, sign, crop, rotate or convert it."))
        about.present(self)

    def _annotate_popover(self):
        popover = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        box.set_margin_start(8)
        box.set_margin_end(8)
        for label, handler in (
            (_("Highlight the middle"), lambda *_: self._annotate("highlight")),
            (_("Box the middle"), lambda *_: self._annotate("box")),
            (_("Put a signature"), self._on_sign),
        ):
            button = Gtk.Button(label=label)
            button.connect("clicked", handler)
            box.append(button)
        popover.set_child(box)
        return popover

    # --- loading -----------------------------------------------------------
    def _load(self):
        if self.kind == "image":
            self.image = preview.open_image(self.path)
        elif self.kind == "pdf":
            self.pages = preview.pdf_page_count(self.path)
            self._load_page()
        else:
            self._say(_("Preview cannot show this file. It opens images and PDFs."))

    def _load_page(self):
        try:
            self.image = preview.pdf_page_image(self.path, self.page)
        except RuntimeError as error:
            self._say(str(error))

    # --- actions -----------------------------------------------------------
    def _push(self, line):
        self.undo.append(self.image.copy())
        self._say(line)

    def _rotate(self, degrees):
        if not self.image:
            return
        self._push(preview.history_line("rotate", _("%d degrees") % degrees))
        self.image = preview.rotate(self.image, degrees)
        self._refresh()

    def _flip(self):
        if not self.image:
            return
        self._push(preview.history_line("flip"))
        self.image = preview.flip(self.image, "horizontal")
        self._refresh()

    def _crop_middle(self):
        if not self.image:
            return
        width, height = self.image.size
        box = (width // 4, height // 4, width - width // 4, height - height // 4)
        self._push(preview.history_line("crop"))
        self.image = preview.crop(self.image, box)
        self._refresh()

    def _annotate(self, kind):
        if not self.image:
            return
        width, height = self.image.size
        box = (width // 6, height // 6, width - width // 6, height // 3)
        note = preview.Annotation(kind, box=box)
        self._push(preview.history_line("annotate", note.describe()))
        self.image = preview.draw_annotations(self.image, [note])
        self._refresh()

    def _on_sign(self, *_args):
        if not self.image:
            return
        chooser = Gtk.FileDialog(title=_("Choose your signature image"))
        chooser.open(self, None, self._sign_chosen)

    def _sign_chosen(self, dialog, result):
        try:
            chosen = dialog.open_finish(result)
        except Exception:  # the user closed the dialog
            return
        note = preview.Annotation("signature", signature=chosen.get_path())
        self._push(preview.history_line("sign"))
        self.image = preview.draw_annotations(self.image, [note])
        self._refresh()

    def _on_undo(self, *_args):
        if not self.undo:
            self._say(_("Nothing to undo"))
            return
        self.image = self.undo.pop()
        self._refresh()

    def _turn(self, step):
        if self.kind != "pdf":
            return
        target = min(max(1, self.page + step), self.pages)
        if target != self.page:
            self.page = target
            self._load_page()
            self._refresh()

    def _on_open(self, *_args):
        chooser = Gtk.FileDialog(title=_("Open a file"))
        chooser.open(self, None, self._opened)

    def _opened(self, dialog, result):
        try:
            chosen = dialog.open_finish(result)
        except Exception:
            return
        self.path = Path(chosen.get_path())
        self.kind = preview.kind_for(self.path)
        self.page = 1
        self.undo = []
        self.set_title(self.path.name)
        self._load()
        self._refresh()

    def _on_save(self, *_args):
        if not self.image:
            return
        chooser = Gtk.FileDialog(title=_("Save a copy"))
        suggested = self.path.with_name(self.path.stem + _("-edited") + ".png")
        chooser.set_initial_name(suggested.name)
        chooser.save(self, None, self._saved)

    def _saved(self, dialog, result):
        try:
            chosen = dialog.save_finish(result)
        except Exception:
            return
        target = Path(chosen.get_path())
        try:
            preview.export(self.image, target)
        except ValueError as error:
            self._say(str(error))
            return
        self._say(_("Saved %s") % target.name)

    # --- painting ----------------------------------------------------------
    def _refresh(self):
        if not self.image:
            return
        texture = Gdk.Texture.new_from_bytes(_bytes(self.image))
        self.picture.set_paintable(texture)
        width, height = self.image.size
        if self.kind == "pdf":
            self.page_label.set_text(_("page %d of %d") % (self.page, self.pages))
        self._say(_("%s: %d x %d") % (self.path.name, width, height))
        self.undo_button.set_sensitive(bool(self.undo))

    def _say(self, text):
        self.status.set_text(text)


def _menu_xml(menus):
    """Build the GtkBuilder XML for a menu bar from the plain menu data."""
    out = ['<interface><menu id="menubar">']
    for menu in menus:
        out.append('<submenu><attribute name="label">%s</attribute><section>' % _escape(menu["label"]))
        for item in menu["items"]:
            out.append('<item><attribute name="label">%s</attribute><attribute name="action">win.%s</attribute>'
                       % (_escape(item["label"]), item["id"]))
            if item.get("accel"):
                out.append('<attribute name="accel">%s</attribute>' % _escape(item["accel"]))
            out.append("</item>")
        out.append("</section></submenu>")
    out.append("</menu></interface>")
    return "".join(out)


def _escape(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _bytes(image):
    import io

    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


class PreviewApp(Adw.Application):
    def __init__(self, path):
        super().__init__(application_id="io.zient.Preview")
        self.path = path

    def do_activate(self):
        PreviewWindow(self, self.path).present()


def run(path):
    return PreviewApp(path).run([sys.argv[0]])
