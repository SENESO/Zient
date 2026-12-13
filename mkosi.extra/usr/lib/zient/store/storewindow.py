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


def system_installed(catalog):
    """Which catalog apps are actually on this machine.

    Asked of dpkg and flatpak, not guessed from the catalog. An app whose route
    is an AppImage has no package to ask about, so it never appears here: we do
    not keep a list of things we think we installed.
    """
    import zientstore as store

    def output(argv):
        try:
            return subprocess.run(argv, capture_output=True, text=True).stdout
        except OSError:
            return ""

    packages = set(output(["dpkg-query", "-W", "-f=${Package}\n"]).split())
    flatpaks = set(output(["flatpak", "list", "--app", "--columns=application"]).split())
    found = set()
    for app in catalog["apps"]:
        install = app.get("install") or {}
        app_id = (install.get("flatpak") or {}).get("app_id")
        package = (install.get("apt") or {}).get("package") or app.get("package")
        if (app_id and app_id in flatpaks) or (package and package in packages):
            found.add(app["id"])
    return found


def run(argv=None, catalog_path=None, page=None):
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

    # The theme is loaded explicitly when asked, because a screenshot taken from
    # a checkout has no /etc/gtk-4.0 to read. In the image it is the session's
    # own stylesheet and this does nothing.
    css = os.environ.get("ZIENT_CSS")
    if css and os.path.exists(css):
        provider = Gtk.CssProvider()
        provider.load_from_path(css)
        from gi.repository import Gdk

        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    catalog = store.load(catalog_path)
    app = Gtk.Application(application_id="io.zient.Store", flags=Gio.ApplicationFlags.NON_UNIQUE)

    def on_activate(application):
        window = Gtk.ApplicationWindow(application=application)
        window.set_title(_("Store"))
        window.add_css_class("zient-window")
        # Smaller than a full screen on purpose: the window is translucent, and
        # a window that fills the display shows nothing of what is behind it.
        window.set_default_size(1000, 680)
        if os.environ.get("ZIENT_MODE") == "dark":
            window.add_css_class("zient-dark")

        header = Gtk.HeaderBar()
        header.add_css_class("zient-header")
        header.set_decoration_layout("close,minimize,maximize:")
        # Gtk.Entry rather than Gtk.SearchEntry: the placeholder setter on
        # SearchEntry only exists from GTK 4.8, and 4.6 is what the rig and
        # Ubuntu's own apps may be built against.
        search = Gtk.Entry()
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
        # Our own class as well as Adwaita's: the theme styles zient-sidebar, so
        # the window does not depend on an Adwaita class name staying put.
        sidebar.add_css_class("navigation-sidebar")
        sidebar.add_css_class("zient-sidebar")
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

        # --- installed and updates ---------------------------------------
        extra = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        extra.set_margin_top(18)
        extra.set_margin_start(18)
        extra.set_margin_end(18)
        extra_scroll = Gtk.ScrolledWindow()
        extra_scroll.set_child(extra)
        stack.add_named(extra_scroll, "extra")

        def clear(box):
            while (child := box.get_first_child()) is not None:
                box.remove(child)

        def show_installed():
            clear(extra)
            installed = storeview.installed_rows(catalog, system_installed(catalog))
            heading = Gtk.Label(label=_("Installed from the store"), xalign=0)
            heading.add_css_class("title-2")
            extra.append(heading)
            if not installed:
                extra.append(Gtk.Label(label=_("Nothing from the store is installed yet."), xalign=0))
            for row in installed:
                line = Gtk.Label(label=_("%s - %s") % (row["title"], row["version"]), xalign=0)
                extra.append(line)
            stack.set_visible_child_name("extra")

        def show_updates():
            clear(extra)
            heading = Gtk.Label(label=_("Updates"), xalign=0)
            heading.add_css_class("title-2")
            extra.append(heading)
            # The updater is the one that knows; the window shows what it says
            # rather than repeating its logic in a second place.
            try:
                report = subprocess.run(["zient-update", "check"], capture_output=True, text=True)
                text = (report.stdout + report.stderr).strip() or _("The updater said nothing.")
            except OSError:
                text = _("zient-update is not installed on this machine.")
            body = Gtk.Label(label=text, xalign=0, wrap=True)
            extra.append(body)
            stack.set_visible_child_name("extra")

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

        search.connect("changed", on_search)

        all_row = Gtk.ListBoxRow()
        all_row.section = None
        all_row.set_child(Gtk.Label(label=_("All apps"), xalign=0, margin_start=6, margin_end=6))
        sidebar.append(all_row)

        for label_text, handler in ((_("Installed"), show_installed), (_("Updates"), show_updates)):
            row = Gtk.ListBoxRow()
            row.section = None
            row.set_child(Gtk.Label(label=label_text, xalign=0, margin_start=6, margin_end=6))
            sidebar.append(row)
            row.handler = handler

        for row_data in storeview.section_rows(catalog):
            label = _("%s (%d)") % (row_data["name"], row_data["count"])
            row = Gtk.ListBoxRow()
            row.set_child(Gtk.Label(label=label, xalign=0, margin_start=6, margin_end=6))
            row.section = row_data["id"]
            sidebar.append(row)

        def on_section(_listbox, row):
            if row is None:
                return
            if getattr(row, "handler", None) is not None:
                row.handler()
                return
            state["section"] = row.section
            stack.set_visible_child_name("cards")
            refresh()

        # The grid opens on every app, and the handler is connected after the
        # first refresh so that building the list does not count as a click.
        refresh()
        sidebar.select_row(all_row)
        sidebar.connect("row-selected", on_section)
        # A screenshot harness, not a feature: with ZIENT_BACKDROP set, a
        # fullscreen window paints the wallpaper behind the store so the
        # translucent surface has something to be translucent over. On a real
        # desktop the compositor and the wallpaper do this.
        backdrop_path = os.environ.get("ZIENT_BACKDROP")
        if backdrop_path and os.path.exists(backdrop_path):
            backdrop = Gtk.Window(application=application)
            backdrop.set_decorated(False)
            picture = Gtk.Picture.new_for_filename(backdrop_path)
            # GTK 4.6 has neither set_content_fit nor a content-fit property,
            # so the wallpaper keeps Picture's default fit. For a screenshot
            # that is enough; it is not a feature anyone uses.
            backdrop.set_child(picture)
            backdrop.fullscreen()
            backdrop.present()

        window.present()
        if page:
            # Not "_" for the separator: that name is gettext here, and binding
            # it locally turns every later _() into an UnboundLocalError.
            kind, separator, value = page.partition(":")

            # Switched after the window is mapped and on the next main-loop
            # turn: a stack that changes its visible child before the window is
            # mapped keeps drawing the page it started on.
            def later(callback):
                def run_once():
                    callback()
                    return False

                GLib.timeout_add(300, run_once)

            if kind == "detail" and value:
                later(lambda: show_detail(value))
            elif kind == "installed":
                later(show_installed)
            elif kind == "updates":
                later(show_updates)

    app.connect("activate", on_activate)
    return app.run(argv or [])
