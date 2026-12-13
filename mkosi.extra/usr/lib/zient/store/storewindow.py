"""The store window: sections, cards, search, and one detail page.

GTK is imported inside run() rather than at the top, so the rest of the store
works, and is tested, on a machine with no display and no GTK at all. Every
line the window shows comes from storeview.py, which is where the words are
decided.
"""

import gettext
import os
import subprocess
import sys

_ = gettext.translation(
    "zient-store",
    localedir=os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale"),
    fallback=True,
).gettext

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def run(argv=None):
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gio, GLib, Gtk
    except (ImportError, ValueError) as error:
        print(_("the store window needs GTK 4: %s") % error, file=sys.stderr)
        print(_("the command line still works: zient-store list"), file=sys.stderr)
        return 2

    import storeview
    import zientstore as store

    catalog = store.load(None)
    app = Gtk.Application(application_id="io.zient.Store", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def on_activate(application):
        window = Gtk.ApplicationWindow(application=application)
        window.set_title(_("Store"))
        window.set_default_size(1100, 720)

        header = Gtk.HeaderBar()
        search = Gtk.SearchEntry()
        search.set_placeholder_text(_("Search, in Arabic or English"))
        search.set_hexpand(True)
        header.set_title_widget(search)
        window.set_titlebar(header)

        split = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        split.set_position(240)
        window.set_child(split)

        # --- sections ---------------------------------------------------
        sidebar = Gtk.ListBox()
        sidebar.set_selection_mode(Gtk.SelectionMode.SINGLE)
        sidebar.add_css_class("navigation-sidebar")
        scroller = Gtk.ScrolledWindow()
        scroller.set_child(sidebar)
        split.set_start_child(scroller)

        # --- cards and detail -------------------------------------------
        stack = Gtk.Stack()
        split.set_end_child(stack)

        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_max_children_per_line(4)
        flow.set_min_children_per_line(2)
        flow.set_row_spacing(12)
        flow.set_column_spacing(12)
        grid_scroll = Gtk.ScrolledWindow()
        grid_scroll.set_child(flow)
        stack.add_named(grid_scroll, "cards")

        detail_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        detail_box.set_margin_top(18)
        detail_box.set_margin_bottom(18)
        detail_box.set_margin_start(18)
        detail_box.set_margin_end(18)
        detail_scroll = Gtk.ScrolledWindow()
        detail_scroll.set_child(detail_box)
        stack.add_named(detail_scroll, "detail")

        state = {"section": None, "term": ""}

        def show_detail(app_id):
            page = storeview.detail(catalog, app_id)
            if page is None:
                return
            while (child := detail_box.get_first_child()) is not None:
                detail_box.remove(child)
            title = Gtk.Label(label=page["title"], xalign=0)
            title.add_css_class("title-1")
            detail_box.append(title)
            subtitle = Gtk.Label(label=page["subtitle"], xalign=0)
            subtitle.add_css_class("dim-label")
            detail_box.append(subtitle)
            for block in page["blocks"]:
                heading = Gtk.Label(label=block["heading"], xalign=0)
                heading.add_css_class("heading")
                detail_box.append(heading)
                for line in block["lines"]:
                    body = Gtk.Label(label=line, xalign=0, wrap=True)
                    detail_box.append(body)
            button = Gtk.Button(label=_("Install"))
            button.add_css_class("suggested-action")
            button.set_sensitive(page["installable"])
            if not page["installable"]:
                button.set_tooltip_text(_("This app cannot be installed on Zient yet"))
            button.connect("clicked", lambda _b: start_install(app_id, button))
            detail_box.append(button)
            stack.set_visible_child_name("detail")

        output = Gtk.Label(xalign=0, wrap=True)
        output.add_css_class("dim-label")
        detail_box.append(output)

        def start_install(app_id, button):
            """Run the command line tool we already have and show what it says.

            The window does not reimplement installing: the queue, the routes and
            the checksum handling live in one place, and the window drives them.
            """
            button.set_sensitive(False)
            button.set_label(_("Installing..."))
            process = subprocess.Popen(
                ["zient-store", "install", app_id, "--yes"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )

            def pump():
                line = process.stdout.readline()
                if line:
                    output.set_text((output.get_text() + "\n" + line).strip())
                    return True
                process.wait()
                button.set_label(_("Install") if process.returncode else _("Installed"))
                button.set_sensitive(process.returncode != 0)
                return False

            GLib.timeout_add(200, pump)

        def refresh():
            while (child := flow.get_first_child()) is not None:
                flow.remove(child)
            for card in storeview.cards(catalog, state["section"], state["term"] or None):
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                box.set_size_request(220, -1)
                box.add_css_class("zient-card")
                name = Gtk.Label(label=card["title"], xalign=0, wrap=True)
                name.add_css_class("heading")
                box.append(name)
                sub = Gtk.Label(label=card["subtitle"], xalign=0, wrap=True)
                sub.add_css_class("dim-label")
                box.append(sub)
                if card["status"]:
                    chip = Gtk.Label(label=card["status"], xalign=0)
                    chip.add_css_class("caption")
                    box.append(chip)
                button = Gtk.Button(label=_("Details"))
                button.connect("clicked", lambda _b, app_id=card["id"]: show_detail(app_id))
                box.append(button)
                flow.append(box)

        def on_search(entry):
            state["term"] = entry.get_text()
            stack.set_visible_child_name("cards")
            refresh()

        search.connect("search-changed", on_search)

        for row_data in storeview.section_rows(catalog):
            label = _("%s (%d)") % (row_data["name"], row_data["count"])
            row = Gtk.ListBoxRow()
            row.set_child(Gtk.Label(label=label, xalign=0, margin_start=6, margin_end=6))
            row.section = row_data["id"]
            sidebar.append(row)

        def on_section(_listbox, row):
            if row is None:
                return
            state["section"] = row.section
            stack.set_visible_child_name("cards")
            refresh()

        sidebar.connect("row-selected", on_section)
        refresh()
        window.present()

    app.connect("activate", on_activate)
    return app.run(argv or [])
