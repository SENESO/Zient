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
import time
from pathlib import Path

_ = gettext.translation(
    "zient-store",
    localedir=os.environ.get("ZIENT_LOCALEDIR", "/usr/share/locale"),
    fallback=True,
).gettext

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

TOKENS = os.environ.get("ZIENT_TOKENS", "/usr/share/zient/theme/tokens.json")


def tokens(path=None):
    """The theme's numbers, so the window does not carry its own copy of them."""
    import json

    try:
        with open(path or TOKENS, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def pixels(value, fallback):
    """"16px" as 16, and anything unexpected as the fallback."""
    try:
        return int(round(float(str(value).strip().removesuffix("px"))))
    except (TypeError, ValueError):
        return fallback


def control_gap(document):
    """The toolbar's spacing, from the space scale."""
    return pixels((document.get("space") or {}).get("control-gap"), 8)


def work_area(window):
    """The monitor's usable size in window units, or None.

    The dock and the top bar are taken off here for the same reason window_size
    takes them off: a zoomed window that reaches the screen's last row puts its
    content under the dock.
    """
    try:
        display = window.get_display()
        monitor = display.get_monitor_at_surface(window.get_surface())
        geometry = monitor.get_geometry()
        scale = monitor.get_scale_factor() or 1
        return (int(geometry.width / scale), int(geometry.height / scale) - 230)
    except Exception:
        return None


def zoom(window):
    """macOS zoom: grow to the window's own best size, or go back to the size it had.

    The best size is the content's natural request, clamped to the monitor's
    usable area, and never smaller than the window already is. GTK's green
    button maximises instead, which covers the screen and the dock with it.
    """
    if getattr(window, "_zient_zoomed", False):
        width, height = window._zient_zoom_restore
        try:
            if window.is_maximized():
                window.unmaximize()
        except Exception:
            pass
        window.set_default_size(width, height)
        window._zient_zoomed = False
        return
    width, height = window.get_width(), window.get_height()
    try:
        natural = window.get_preferred_size()[1]
        target_width = max(width, natural.width)
        target_height = max(height, natural.height)
    except Exception:
        target_width, target_height = width, height
    area = work_area(window)
    if area is not None:
        target_width = min(target_width, area[0])
        target_height = min(target_height, area[1])
    window._zient_zoom_restore = (width, height)
    window._zient_zoomed = True
    window.set_default_size(target_width, target_height)


def wire_zoom(window, header, Gtk, Gio):
    """The green light and a double-click on the title bar both zoom.

    The button is pointed at an action of ours rather than left with GTK's
    maximise: a handler added afterwards cannot stop the one already connected,
    so the action name is what changes.
    """
    action = Gio.SimpleAction.new("zoom", None)
    action.connect("activate", lambda *_args: zoom(window))
    window.add_action(action)

    gesture = Gtk.GestureClick()
    gesture.set_button(1)

    def on_pressed(_gesture, count, _x, _y):
        if count == 2:
            zoom(window)

    gesture.connect("pressed", on_pressed)
    header.add_controller(gesture)


def window_controls(header):
    """The traffic lights, wherever the toolkit put them inside the header.

    GTK names these by CSS name rather than by class, and the header carries an
    empty one on the trailing side as well, so the one with buttons in it is the
    one that occupies space.
    """
    def walk(widget, found):
        if widget.get_css_name() == "windowcontrols":
            found.append(widget)
        child = widget.get_first_child()
        while child is not None:
            walk(child, found)
            child = child.get_next_sibling()

    found = []
    walk(header, found)
    for candidate in found:
        if candidate.get_first_child() is not None:
            return candidate
    return None


def window_geometry(document):
    """The window's shape, from the tokens, in window units.

    Every number here is measured off the Golden Gate capture and recorded in
    tokens.json with its measurement, so the window does not carry a second
    copy of them and cannot drift from the stylesheet that styles it.
    """
    controls = document.get("window-controls") or {}
    window = document.get("window") or {}
    diameter = pixels(controls.get("diameter"), 14)
    return {
        "light-diameter": diameter,
        "light-gap": pixels(controls.get("gap"), 9),
        # The tokens give the light's centre; a box is placed by its edge, so
        # half a diameter comes off each one.
        "light-inset-start": max(0, pixels(controls.get("inset-start"), 26) - diameter // 2),
        "light-inset-top": max(0, pixels(controls.get("inset-top"), 25) - diameter // 2),
        "sidebar-width": pixels(window.get("sidebar-width"), 158),
        "sidebar-top-inset": pixels(window.get("sidebar-top-inset"), 55),
        "toolbar-height": pixels(window.get("toolbar-height"), 52),
    }


def light_controls(Gtk, window, document):
    """The three lights, in the sidebar's top area.

    Our own buttons rather than Gtk.WindowControls: the theme colours these by
    class, so their size, gap and glyph are ours in every state, and the green
    one zooms instead of maximising.
    """
    geometry = window_geometry(document)
    diameter = geometry["light-diameter"]
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=geometry["light-gap"])
    box.add_css_class("zient-window-controls")

    def button(name, icon, action):
        widget = Gtk.Button()
        widget.add_css_class("zient-light")
        widget.add_css_class("zient-light-%s" % name)
        widget.set_size_request(diameter, diameter)
        widget.set_valign(Gtk.Align.CENTER)
        image = Gtk.Image.new_from_icon_name(icon)
        widget.set_child(image)
        widget.connect("clicked", lambda *_args: action())
        box.append(widget)
        return widget

    button("close", "window-close-symbolic", window.close)
    button("minimize", "window-minimize-symbolic", window.minimize)
    button("maximize", "window-maximize-symbolic", lambda: zoom(window))
    return box


def content_toolbar(Gtk, document):
    """The toolbar row at the top of the content column.

    The reference puts its navigation and the window's name at the leading end
    of the content, on the content's own surface, with the search field at the
    trailing end. No strip behind them and no hairline under them.
    """
    geometry = window_geometry(document)
    gap = control_gap(document)
    toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=gap)
    toolbar.add_css_class("zient-toolbar")
    toolbar.set_size_request(-1, geometry["toolbar-height"])
    toolbar.set_margin_start(12)
    toolbar.set_margin_end(12)

    # The navigation capsule: back and forward together, quiet, the way the
    # reference has it. A single filled button beside the title reads as the
    # loudest thing in the window, which is what run 179's frame showed.
    capsule = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
    capsule.add_css_class("zient-nav-capsule")
    capsule.set_valign(Gtk.Align.CENTER)

    back = Gtk.Button()
    back.add_css_class("zient-toolbar-button")
    back.add_css_class("zient-nav-back")
    back.set_icon_name("go-previous-symbolic")
    back.set_tooltip_text(_("Back"))
    back.set_valign(Gtk.Align.CENTER)
    capsule.append(back)

    forward = Gtk.Button()
    forward.add_css_class("zient-toolbar-button")
    forward.add_css_class("zient-nav-forward")
    forward.set_icon_name("go-next-symbolic")
    forward.set_tooltip_text(_("Forward"))
    forward.set_valign(Gtk.Align.CENTER)
    capsule.append(forward)

    toolbar.append(capsule)

    title = Gtk.Label()
    title.add_css_class("zient-title")
    title.set_xalign(0)
    title.set_valign(Gtk.Align.CENTER)
    toolbar.append(title)

    # A Box has no pack_end; the spacer is what puts the search field at the
    # trailing end. The rig caught this before the build did: a Gtk.Box
    # attribute that only Gtk.HeaderBar has fails at the first frame.
    spacer = Gtk.Box()
    spacer.set_hexpand(True)
    toolbar.append(spacer)

    search = Gtk.Entry()
    search.set_placeholder_text(_("Search"))
    search.set_tooltip_text(_("Search, in Arabic or English"))
    search.set_size_request(200, -1)
    search.add_css_class("zient-search")
    search.set_valign(Gtk.Align.CENTER)
    toolbar.append(search)
    return toolbar, title, search, back, forward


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


def wants_dark(scheme):
    """Whether the session's colour scheme asks for the dark stylesheet.

    Only one value means dark; "default" is the light stylesheet, the same way
    libadwaita reads it.
    """
    return scheme == "prefer-dark"


def apply_session_scheme(Gio, Gtk):
    """Make the store follow the session's colour scheme on its own.

    A plain GTK 4 window goes dark only when gtk-application-prefer-dark-theme
    is set, which a full GNOME session normally does through its settings
    daemon. The store reads the same key libadwaita reads and sets the flag
    itself, so the store and the wizard cannot end up one light and one dark in
    the same session - which is exactly what run 72 showed.
    """
    try:
        scheme = Gio.Settings.new("org.gnome.desktop.interface").get_string("color-scheme")
    except Exception:
        return False
    settings = Gtk.Settings.get_default()
    if settings is None:
        return False
    dark = wants_dark(scheme)
    settings.props.gtk_application_prefer_dark_theme = dark
    return dark


def load_theme_above_everything(Gio, Gtk, Gdk):
    """Load the session's own Zient stylesheet at user priority.

    The rules a window is judged by are the theme's, and the theme normally
    loads at theme priority, where a widget set's own stylesheet can outrank
    it. The store is the window the design is measured on, so it loads the same
    file where nothing outranks it: the sidebar's inset rows, the filled pill
    and the window's edge then apply whatever else is on the display.
    """
    try:
        name = Gio.Settings.new("org.gnome.desktop.interface").get_string("gtk-theme") or "Zient"
        scheme = Gio.Settings.new("org.gnome.desktop.interface").get_string("color-scheme")
    except Exception:
        return False
    display = Gdk.Display.get_default()
    if display is None:
        return False
    variant = "gtk-dark.css" if wants_dark(scheme) else "gtk.css"
    for base in ("/usr/share/themes", str(Path.home() / ".themes")):
        path = Path(base) / name / "gtk-4.0" / variant
        if not path.exists():
            continue
        provider = Gtk.CssProvider()
        provider.load_from_path(str(path))
        Gtk.StyleContext.add_provider_for_display(
            display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        # Our own rules as well, at the same priority and after the theme: the
        # theme's own scrolledwindow rule was outranking .zient-content-pane at
        # theme priority, which is why run 114's grid still showed the window
        # behind it.
        overrides = Path("/etc/gtk-4.0/zient-overrides-%s.css" % ("dark" if wants_dark(scheme) else "light"))
        if overrides.exists():
            ours = Gtk.CssProvider()
            ours.load_from_path(str(overrides))
            Gtk.StyleContext.add_provider_for_display(
                display, ours, Gtk.STYLE_PROVIDER_PRIORITY_USER)
            print("ZIENT-THEME %s at user priority" % overrides, file=sys.stderr)
        print("ZIENT-THEME %s at user priority" % path, file=sys.stderr)
        return True
    print("ZIENT-THEME no stylesheet for %r %r" % (name, variant), file=sys.stderr)
    return False


_INSTALLED = []


def installed_apps(Gio):
    """Every installed application as (desktop id, display name, executable).

    Read once: the list does not change while the store is open, and walking it
    for every card would cost more than the card.
    """
    if _INSTALLED:
        return _INSTALLED
    found = []
    for info in Gio.AppInfo.get_all():
        try:
            desktop_id = info.get_id() or ""
            executable = info.get_executable() or ""
            found.append((desktop_id, info.get_display_name() or "", executable))
        except Exception:
            continue
    _INSTALLED.extend(found)
    return found


def app_icon_name(card, Gio, Gtk, widget, apps=None):
    """A program's own icon: the one its desktop file names, or the placeholder.

    The desktop file is the package's own answer, so the icon cannot drift from
    the one the package installed, and a real program is never shown wearing a
    plate we drew. Our own applications answer the same way. A program that
    ships no icon gets the neutral placeholder and is named in the trace, so the
    gap is visible instead of silent.
    """
    import storeview

    name = card.get("icon") or card["id"]
    candidates = []
    desktop_id = storeview.match_desktop(card, apps if apps is not None else installed_apps(Gio))
    if desktop_id:
        candidates.append(desktop_id)
    try:
        info = Gio.DesktopAppInfo.new("%s.desktop" % name)
    except TypeError:
        # PyGObject turns a NULL constructor into TypeError, and
        # Gio.DesktopAppInfo.new returns NULL when the desktop file is not on
        # this machine. An application that is in the catalogue and not
        # installed is normal, so this is a card with the placeholder icon, not
        # a store that dies: run 179's window showed one row because the
        # featured card's desktop file was absent and the exception escaped
        # into refresh().
        info = None
    if info is not None:
        icon = info.get_icon()
        names = icon.get_names() if icon is not None and hasattr(icon, "get_names") else None
        if names:
            candidates.extend(names)
        elif icon is not None and hasattr(icon, "to_string"):
            candidates.append(icon.to_string())
    candidates.append(name)
    icons = Gtk.IconTheme.get_for_display(widget.get_display())
    for candidate in candidates:
        if candidate and icons.has_icon(candidate):
            return candidate
    _trace("icon missing %s placeholder" % name)
    return storeview.FALLBACK_ICON


def window_size(display, fallback=(1000, 680)):
    """The size the window should open at, in the room it actually has.

    The window used to open at a fixed 1000x680. On the 1280x800 guest the
    dock sits over the bottom of the screen, so a 680-tall window centred in
    800 put its last row of cards underneath the dock, which is what run 109's
    frame shows. The screen's size is the ceiling, not the target: leave room
    for the top bar and the dock.
    """
    try:
        monitors = display.get_monitors()
        count = monitors.get_n_items()
    except Exception:
        count = 0
    if not count:
        return fallback
    try:
        monitor = monitors.get_item(0)
        geometry = monitor.get_geometry()
    except Exception:
        return fallback
    scale = 1.0
    get_scale = getattr(monitor, "get_scale", None)
    if callable(get_scale):
        try:
            scale = float(get_scale() or 1.0)
        except Exception:
            scale = 1.0
    # The screen in the units the window is measured in. A guest at a
    # fractional scale reports its framebuffer as the monitor geometry and
    # draws at a larger scale: run 125 asked for a 1080-wide window, was told
    # the screen was 1280 wide, and the window filled it, which is only
    # arithmetic if 1080 of the window's units are 1268 of the screen's.
    screen_w = geometry.width / scale if scale > 1.0 else geometry.width
    screen_h = geometry.height / scale if scale > 1.0 else geometry.height
    _trace("screen %dx%d scale %.2f -> %dx%d" % (
        geometry.width, geometry.height, scale, screen_w, screen_h))
    width = min(1080, max(760, screen_w - 200))
    # The dock is about 90 tall and the top bar 32: a window that stops 130
    # short of the screen has both clear of it. 190 short was a window with a
    # gap under it and a home page too tall to fit.
    # Centred in the screen, the window's bottom edge is about (screen - h) / 2 + 12
    # from the bottom of the top bar; the dock's top is ~85 above the screen's
    # bottom. 210 short leaves the bottom edge clear of the dock (run 133's 130
    # put the window's last row under it), but 210 measured 10 px of clearance in
    # run 135: window bottom y=706 against a dock material starting at y=716.
    # 10 is the number that breaks when a font metric or a wallpaper changes, so
    # the window is 230 short and the gap is about 30.
    height = min(720, max(520, screen_h - 230))
    return width, height


def _widget_tree(window, tag):
    """Every widget in the window, with its class and where it was put.

    Run 49752777790's store frame carries a dark circle with a white X half
    outside the window's top-left corner. It is not one of our three lights -
    our lights draw no glyph at rest, by CSS - and it appears in no other
    window's frame, so it belongs to this window and has to be named before
    anything is removed. A dump of the widget tree names it: a widget that is a
    Gtk.Button with a windowcontrols ancestor, or one whose allocation puts it
    at that corner, is the answer, and the file is in the share where the
    capture copies it out.
    """
    share = os.environ.get("ZIENT_SHARE", "/run/zient-share")
    lines = [tag]

    def walk(widget, depth, path):
        if depth > 8:
            return
        try:
            classes = " ".join(widget.get_css_classes())
            name = type(widget).__name__
            alloc = ""
            if widget.get_mapped():
                width = widget.get_width()
                height = widget.get_height()
                ok, rect = widget.compute_bounds(window)
                if ok:
                    alloc = " at=%d,%d %dx%d" % (rect.get_x(), rect.get_y(), width, height)
                else:
                    alloc = " %dx%d" % (width, height)
            lines.append("%s%s[%s]%s" % ("  " * depth, name, classes, alloc))
        except Exception:
            return
        child = widget.get_first_child()
        while child is not None:
            walk(child, depth + 1, path)
            child = child.get_next_sibling()

    try:
        walk(window, 0, "")
    except Exception as error:
        lines.append("could not walk: %s" % error)
    try:
        os.makedirs(share, exist_ok=True)
        with open(os.path.join(share, "store-tree.txt"), "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n\n")
    except OSError:
        pass


def _trace(message):
    """One line per startup step, on stderr, where the capture opener keeps it.

    Run 100 and 101 both had two store processes alive, no window and an empty
    log: the process starts, stays running and never draws, and nothing says
    where it stopped. A trace is the difference between that and an answer.
    """
    try:
        print("store: %s" % message, file=sys.stderr, flush=True)
    except Exception:
        pass
    # Into the capture share as well. Run 102's opener log never appeared, so a
    # trace that only exists on stderr can vanish with the redirect that was
    # supposed to keep it.
    share = os.environ.get("ZIENT_SHARE", "/run/zient-share")
    try:
        with open(os.path.join(share, "store-trace.txt"), "a", encoding="utf-8") as fh:
            fh.write("%d %s\n" % (os.getpid(), message))
    except OSError:
        pass


def _ready_marker(text="ready"):
    """Tell the capture the window is on the screen, not merely asked to be.

    "presented" is a request. Run 123's store frame was an empty desktop with
    "window presented" in the trace, because the photograph came before the
    compositor had drawn anything: an 18-second wait had been spent on the
    process starting, not on the window arriving. The capture waits for this
    file now, so the wait ends when the window does. Nothing in a normal
    session has the capture share, so this is an instrument, not a feature.
    """
    share = os.environ.get("ZIENT_SHARE", "/run/zient-share")
    try:
        with open(os.path.join(share, "store-ready"), "w", encoding="utf-8") as fh:
            fh.write("%s %s\n" % (time.strftime("%H:%M:%S"), text))
    except OSError:
        pass


def _geometry_note(window, why):
    """The window's own size, written where the capture can read it.

    Wayland does not tell an application where its window is, so x and y are
    not here; what is here is what the window believes its size is, at a time
    stamp. The capture prints this line before and after every shot, and the
    comparison derives the origin from the frame itself. Two different sizes
    for the same window in one log is the resize fault showing its face; one
    size that disagrees with the picture is the frame being something else.
    """
    share = os.environ.get("ZIENT_SHARE", "/run/zient-share")
    try:
        with open(os.path.join(share, "store-geometry.txt"), "a", encoding="utf-8") as fh:
            fh.write("%s pid %d %s width %d height %d maximized %s scale %d\n" % (
                time.strftime("%H:%M:%S"), os.getpid(), why,
                window.get_width(), window.get_height(),
                window.is_maximized(), window.get_scale_factor()))
    except OSError:
        pass


def run(argv=None, catalog_path=None, page=None):
    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gio, GLib, Gtk, Pango
    except (ImportError, ValueError) as error:
        print(_("the store window needs GTK 4: %s") % error, file=sys.stderr)
        print(_("the command line still works: zient-store list"), file=sys.stderr)
        return 2

    import storeview
    import zientstore as store

    from gi.repository import Gdk

    _trace("run start pid=%d" % os.getpid())
    apply_session_scheme(Gio, Gtk)
    _trace("session scheme applied")
    load_theme_above_everything(Gio, Gtk, Gdk)
    _trace("theme loaded")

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
    _trace("catalog loaded")
    # One store per session, with a name on the session bus. Non-unique meant
    # no well-known name, so the capture could not reach the window it already
    # had ("The name io.zient.Store was not provided by any .service files"),
    # and a second launch put a second store window on the screen instead of
    # raising the first.
    app = Gtk.Application(application_id="io.zient.Store")
    _trace("application created")

    def on_activate(application):
        try:
            _trace("activate")
            # One window per application. A second launch forwards "activate"
            # to this process, and building a fresh window each time is what put
            # two store windows on screen in run 111: one maximized behind the
            # other. The backdrop is not an ApplicationWindow, so it is not the
            # window this returns.
            for open_window in application.get_windows():
                if isinstance(open_window, Gtk.ApplicationWindow):
                    open_window.present()
                    _trace("already open, raised it")
                    return
            window = Gtk.ApplicationWindow(application=application)
            window.set_title(_("Store"))
            window.add_css_class("zient-window")
            # Smaller than a full screen on purpose: the window is translucent, and
            # a window that fills the display shows nothing of what is behind it.
            # The size comes from the room on screen, so the dock does not sit on
            # the last row of cards.
            width, height = window_size(window.get_display())
            window.set_default_size(width, height)
            # The smallest the window may be dragged to: below this the toolbar
            # loses either the capsule or the search field and the sidebar
            # cannot show a name.
            window.set_size_request(560, 360)
            if os.environ.get("ZIENT_MODE") == "dark":
                window.add_css_class("zient-dark")

            _trace("window created")
            # No Gtk.HeaderBar. The reference window has no header strip at
            # all: the sidebar runs to the window's top edge with the lights
            # inside it, and the toolbar's controls float on the content. A
            # headerbar is a widget above the content and cannot be made to
            # look like that, so the window is built as two columns and the
            # lights live in the first one.
            document = tokens()
            geometry = window_geometry(document)

            # An empty titlebar, so the toolkit draws no strip of its own. A
            # window with no titlebar widget gets GTK's default one, which is
            # what put a second set of traffic lights above ours in run 179.
            window.set_titlebar(Gtk.Box())

            root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            root.add_css_class("zient-window-body")
            window.set_child(root)

            split = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
            split.add_css_class("zient-split")
            split.set_position(geometry["sidebar-width"])
            root.append(split)

            # --- the sidebar column, lights at its top ----------------------
            sidebar_column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            sidebar_column.add_css_class("zient-sidebar-column")
            # The pane's width is a number, not a negotiation. Run 49739409165's
            # trace put the three lights at -25, 0 and 25 in the window - the row
            # centred inside a parent only a third of its own width - and the
            # frame shows the sidebar's labels cut at the window's left edge by
            # the same amount. A Paned shrinks its start child to that child's
            # minimum, so the minimum is set here and the pane is not resizable.
            sidebar_column.set_size_request(geometry["sidebar-width"], -1)
            split.set_resize_start_child(False)
            split.set_shrink_start_child(False)
            split.set_start_child(sidebar_column)

            top_area = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
            top_area.add_css_class("zient-sidebar-top")
            # The row starts at the left of the pane. Run 49739409165's trace put
            # the three lights at -25, 0 and 25 in the window: the close light sat
            # a whole light-and-gap outside the left edge, which is why the frame
            # has amber and green and no red. A box inside a WindowHandle takes its
            # own halign, and END put the row's start where its end should be.
            top_area.set_halign(Gtk.Align.START)
            top_area.set_hexpand(False)
            top_area.set_margin_start(geometry["light-inset-start"])
            top_area.set_margin_top(geometry["light-inset-top"])
            # The first row starts at sidebar-top-inset below the window's top
            # edge: the lights' row plus the empty space under it, measured off
            # the reference rather than guessed.
            top_area.set_margin_bottom(max(
                0, geometry["sidebar-top-inset"]
                - geometry["light-inset-top"] - geometry["light-diameter"]))
            controls = light_controls(Gtk, window, document)
            controls.set_halign(Gtk.Align.START)
            top_area.append(controls)
            top_handle = Gtk.WindowHandle()
            top_handle.set_child(top_area)
            sidebar_column.append(top_handle)

            sidebar = Gtk.ListBox()
            sidebar.set_selection_mode(Gtk.SelectionMode.SINGLE)
            # Our own class as well as Adwaita's: the theme styles zient-sidebar, so
            # the window does not depend on an Adwaita class name staying put.
            sidebar.add_css_class("navigation-sidebar")
            sidebar.add_css_class("zient-sidebar")
            scroller = Gtk.ScrolledWindow()
            scroller.add_css_class("zient-sidebar-pane")
            # A vertical Box gives a child its natural height unless it is told
            # to expand, so without this the list is squeezed to the height of
            # its own scrollbars: the sidebar came out 14px tall with a
            # horizontal scrollbar, and that scrollbar's slider is the white
            # dash under the lights in the render. The list never scrolls
            # sideways either - it is a list of names, not a table.
            scroller.set_vexpand(True)
            scroller.set_hexpand(True)
            scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            scroller.set_child(sidebar)
            sidebar_column.append(scroller)

            # --- the content column, toolbar first --------------------------
            content_column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            content_column.add_css_class("zient-content-column")
            split.set_end_child(content_column)

            toolbar, title, search, back, forward = content_toolbar(Gtk, document)
            # A window with no titlebar of the toolkit's own has nothing to
            # drag it by. A WindowHandle makes the toolbar and the sidebar's top
            # area the places a drag moves the window, which is where a Mac's
            # titlebar is; the buttons inside them keep their own clicks.
            toolbar_handle = Gtk.WindowHandle()
            toolbar_handle.set_child(toolbar)
            content_column.append(toolbar_handle)

            # The green light zooms rather than maximises, and so does a
            # double-click on the toolbar.
            wire_zoom(window, toolbar, Gtk, Gio)

            def set_title(text):
                """The window's name in the toolbar. Not window.set_title: the
                capture script finds the window by the name it has now."""
                title.set_text(text)

            _trace("title set")

            # --- cards and detail -------------------------------------------
            stack = Gtk.Stack()
            stack.add_css_class("zient-content-stack")
            stack.set_vexpand(True)
            stack.set_hexpand(True)
            content_column.append(stack)

            # Navigation the window actually has: the pages it has shown, in
            # order. Back and forward walk that list and are insensitive when
            # there is nowhere to go, which is what the capsule's two buttons
            # mean in the reference.
            history = {"entries": [], "index": -1, "walking": False}

            def sync_nav(*_args):
                back.set_sensitive(history["index"] > 0)
                forward.set_sensitive(history["index"] < len(history["entries"]) - 1)

            def record(*_args):
                if history["walking"]:
                    return
                name = stack.get_visible_child_name()
                if not name:
                    return
                if history["index"] >= 0 and history["entries"][history["index"]] == name:
                    return
                del history["entries"][history["index"] + 1:]
                history["entries"].append(name)
                history["index"] = len(history["entries"]) - 1
                sync_nav()

            def walk(step):
                target = history["index"] + step
                if not 0 <= target < len(history["entries"]):
                    return
                history["index"] = target
                history["walking"] = True
                try:
                    stack.set_visible_child_name(history["entries"][target])
                finally:
                    history["walking"] = False
                sync_nav()

            back.connect("clicked", lambda *_a: walk(-1))
            forward.connect("clicked", lambda *_a: walk(1))
            stack.connect("notify::visible-child-name", record)
            record()
            sync_nav()

            # The home page is a shelf, not a grid. Run 120's store was eighteen
            # tiles of identical size and weight under no headings at all, which
            # gives the eye nowhere to land and reads as a list of files. This
            # is one thing put forward, then rows under headings.
            flow = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            flow.set_margin_top(10)
            flow.set_margin_bottom(12)
            flow.set_margin_start(16)
            flow.set_margin_end(16)
            grid_scroll = Gtk.ScrolledWindow()
            grid_scroll.add_css_class("zient-content-pane")
            grid_scroll.set_child(flow)
            stack.add_named(grid_scroll, "cards")

            detail_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            detail_box.set_margin_top(18)
            detail_box.set_margin_bottom(18)
            detail_box.set_margin_start(18)
            detail_box.set_margin_end(18)
            detail_scroll = Gtk.ScrolledWindow()
            detail_scroll.add_css_class("zient-content-pane")
            detail_scroll.set_child(detail_box)
            stack.add_named(detail_scroll, "detail")

            state = {"section": None, "term": ""}

            def show_detail(app_id):
                page = storeview.detail(catalog, app_id)
                if page is None:
                    return
                while (child := detail_box.get_first_child()) is not None:
                    detail_box.remove(child)
                icon = Gtk.Image.new_from_icon_name(
                    app_icon_name(page, Gio, Gtk, detail_box))
                icon.set_pixel_size(64)
                icon.set_halign(Gtk.Align.START)
                detail_box.append(icon)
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
                set_title(page["title"])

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
            extra_scroll.add_css_class("zient-content-pane")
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
                set_title(_("Installed"))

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
                set_title(_("Updates"))

            section_names = {row["id"]: row["name"] for row in storeview.section_rows(catalog)}

            def card_tile(card, size):
                tile = Gtk.Image.new_from_icon_name(
                    app_icon_name(card, Gio, Gtk, detail_box))
                tile.set_pixel_size(size)
                tile.set_halign(Gtk.Align.START)
                return tile

            def card_button(card, role="small"):
                """One card. The hero carries the weight; the rest are quiet.

                A card's shape follows its job: the featured one has room for a
                summary and shows its action, a shelf card is a tile with two
                lines under it, and both give the text the width of the card
                rather than squeezing it beside the icon.
                """
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                if role == "hero":
                    top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                    top.append(card_tile(card, 72))
                    text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                    text.set_valign(Gtk.Align.CENTER)
                    text.set_hexpand(True)
                    name = Gtk.Label(label=card["title"], xalign=0)
                    name.add_css_class("title-3")
                    text.append(name)
                    sub = Gtk.Label(label=card["subtitle"], xalign=0)
                    sub.add_css_class("dim-label")
                    text.append(sub)
                    top.append(text)
                    # The hero's action is a button in its top row, at the
                    # trailing end, in the same weight class as the wizard's
                    # Continue: a link at the foot of the card read as a link.
                    details = Gtk.Button(label=_("Details"))
                    details.add_css_class("suggested-action")
                    details.set_valign(Gtk.Align.CENTER)
                    details.connect(
                        "clicked", lambda _b, app_id=card["id"]: show_detail(app_id))
                    top.append(details)
                    box.append(top)
                    summary = Gtk.Label(label=card["summary"], xalign=0, wrap=True)
                    summary.set_lines(2)
                    summary.set_ellipsize(Pango.EllipsizeMode.END)
                    box.append(summary)
                    # The card is as tall as the column beside it, and the
                    # content is shorter: run 123's hero was a block of text at
                    # the top of a mostly empty card. Centred, the space reads
                    # as room around the app rather than as a hole under it.
                    box.set_valign(Gtk.Align.CENTER)
                else:
                    box.append(card_tile(card, 32))
                    name = Gtk.Label(label=card["title"], xalign=0)
                    name.add_css_class("heading")
                    name.set_ellipsize(Pango.EllipsizeMode.END)
                    box.append(name)
                    sub = Gtk.Label(label=card["subtitle"], xalign=0)
                    sub.add_css_class("dim-label")
                    sub.set_ellipsize(Pango.EllipsizeMode.END)
                    box.append(sub)

                button = Gtk.Button()
                button.add_css_class("zient-card")
                if role == "hero":
                    button.add_css_class("zient-card-hero")
                elif role == "side":
                    button.add_css_class("zient-card-side")
                button.set_child(box)
                button.connect("clicked", lambda _b, app_id=card["id"]: show_detail(app_id))
                return button

            def refresh():
                set_title(section_names.get(state["section"], _("All apps")))
                while (child := flow.get_first_child()) is not None:
                    flow.remove(child)

                featured = []
                featured_ids = set()
                home = not state["section"] and not state["term"]
                if home:
                    featured = storeview.featured(catalog)
                    featured_ids = {card["id"] for card in featured}
                    if featured:
                        shelf = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                        hero = card_button(featured[0], "hero")
                        hero.set_hexpand(True)
                        shelf.append(hero)
                        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
                        side.set_size_request(300, -1)
                        for card in featured[1:3]:
                            side.append(card_button(card, "side"))
                        shelf.append(side)
                        flow.append(shelf)

                # The apps, and no category headings. The sidebar is the
                # navigation: a page that repeated the sidebar's own names as
                # headings put the same list on screen twice, which is what the
                # parent saw and what macOS never does. Choosing a category in
                # the sidebar shows that category alone, and the toolbar carries
                # the name of the view.
                entries = storeview.cards(catalog, state["section"], state["term"])
                entries = [card for card in entries if card["id"] not in featured_ids]
                for start in range(0, len(entries), 4):
                    line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
                    line.set_homogeneous(True)
                    chunk = entries[start:start + 4]
                    for card in chunk:
                        line.append(card_button(card, "small"))
                    # Not "_": that name is gettext in this module, and a loop
                    # variable called "_" makes every _() in refresh a local
                    # reference, which is the UnboundLocalError that emptied
                    # run 126's store window.
                    for filler in range(4 - len(chunk)):
                        line.append(Gtk.Box())
                    flow.append(line)

            def on_search(entry):
                state["term"] = entry.get_text()
                stack.set_visible_child_name("cards")
                refresh()

            search.connect("changed", on_search)

            icons = Gtk.IconTheme.get_for_display(window.get_display())

            def sidebar_row(label_text, candidates):
                """A row is a symbol and a label, the way every row in the study is.

                The first name the icon theme has wins, and the console says which
                one that was: a name that does not exist is a blank space in a
                photograph and nothing else.
                """
                icon_name, fell_back = storeview.pick_icon(candidates, icons.has_icon)
                row = Gtk.ListBoxRow()
                line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                line.add_css_class("zient-sidebar-row")
                symbol = Gtk.Image.new_from_icon_name(icon_name)
                symbol.set_pixel_size(16)
                line.append(symbol)
                label = Gtk.Label(label=label_text, xalign=0)
                label.set_hexpand(True)
                line.append(label)
                row.set_child(line)
                # Through the trace, not only stderr: run 112's photograph shows
                # two icons that read as smudges and no published line saying
                # which names the theme actually gave us.
                _trace("icon %s %s %s" % (
                    label_text, icon_name, "fallback" if fell_back else "ok"))
                return row

            all_row = sidebar_row(_("All apps"), storeview.SECTION_ICONS["all"])
            all_row.section = None
            sidebar.append(all_row)

            def sidebar_header(text):
                """A group heading in the sidebar: a label, not a row.

                macOS separates the sidebar into named groups, and a flat list
                of eleven rows reads as a menu rather than a set of places.
                """
                row = Gtk.ListBoxRow()
                row.set_selectable(False)
                row.set_activatable(False)
                row.add_css_class("zient-sidebar-header-row")
                label = Gtk.Label(label=text, xalign=0)
                label.add_css_class("zient-sidebar-header")
                row.set_child(label)
                return row

            sidebar.append(sidebar_header(_("Store")))
            installed_row = sidebar_row(_("Installed"), storeview.SECTION_ICONS["installed"])
            updates_row = sidebar_row(_("Updates"), storeview.SECTION_ICONS["updates"])
            for row, handler in ((installed_row, show_installed), (updates_row, show_updates)):
                row.section = None
                sidebar.append(row)
                row.handler = handler
            sidebar.append(sidebar_header(_("Categories")))
            for row_data in storeview.section_rows(catalog):
                # No counts: a list of categories with numbers beside them reads
                # as Settings. A store's sidebar is a set of places to go.
                row = sidebar_row(row_data["name"], row_data["icon"])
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
            # The first card is focusable, so the toolkit gives it the focus and
            # the window opens with an accent ring and the word Details on the
            # first app: it reads as a pre-selected item nobody selected (run
            # 116's frame). The sidebar owns the focus instead, which is where a
            # store's attention actually is.
            def focus_sidebar():
                sidebar.grab_focus()
                return False

            GLib.idle_add(focus_sidebar)

            # The window's own view actions. The menu bar reads them over D-Bus
            # (org.gtk.Actions) and offers exactly these, so a View menu exists
            # because the commands do, not because macOS has one.
            for name, row in (("view-all", all_row), ("view-installed", installed_row),
                              ("view-updates", updates_row)):
                action = Gio.SimpleAction.new(name, None)
                action.connect("activate", lambda *_a, target=row: sidebar.select_row(target))
                window.add_action(action)
            search_action = Gio.SimpleAction.new("focus-search", None)
            search_action.connect("activate", lambda *_a: search.grab_focus())
            window.add_action(search_action)
            # Asked for by the window, not by another program: Wayland gives no way
            # to maximize someone else's surface, so the blur stage calls this
            # instead of starting a second store window.
            maximize_action = Gio.SimpleAction.new("maximize", None)
            maximize_action.connect(
                "activate",
                lambda *_a: window.unmaximize() if window.is_maximized() else window.maximize())
            window.add_action(maximize_action)
            fullscreen_action = Gio.SimpleAction.new("fullscreen", None)
            fullscreen_action.connect(
                "activate", lambda *_a: window.unfullscreen() if window.is_fullscreen() else window.fullscreen())
            window.add_action(fullscreen_action)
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

            _trace("window built")
            # Capture affordance, and only that: the blur stage needs a window
            # that reaches the bottom of the screen so the dock floats over it.
            # Wayland gives no way to move or resize another application's
            # window, so the application is asked, through an environment
            # variable that nothing in a normal session sets.
            # The window is as tall as its content, so the home page ends on a
            # row boundary instead of cutting one at the bottom edge, and the
            # dock stays clear of the window. A fixed height was what put the
            # last row under the window's edge in run 124. The ceiling is the
            # room the screen has, and it still applies: a content taller than
            # that scrolls, as it has to.
            try:
                head = toolbar.measure(Gtk.Orientation.VERTICAL, width)[1]
                pane = split.get_position() or 240
                body = flow.measure(Gtk.Orientation.VERTICAL, max(240, width - pane))[1]
                height = int(min(height, max(420, head + body)))
                _trace("content height %d (head %d body %d) -> window %dx%d" % (
                    head + body, head, body, width, height))
            except Exception as error:  # noqa: BLE001 - the trace is the point
                _trace("content height failed: %r" % error)
            window.set_default_size(width, height)

            _trace("presenting the window")
            intended_size = (width, height)

            def on_map(_widget):
                """The window is on the screen: say how big it really is.

                A window that opens at the size it asked for and one the
                compositor had to grow look the same in a photograph until
                something measures them. Run 123's store filled the screen
                while this code asked for 1080x610, and no frame could say
                which of the two had happened.
                """
                _trace("mapped %dx%d asked %dx%d maximized=%s fullscreen=%s" % (
                    window.get_width(), window.get_height(),
                    intended_size[0], intended_size[1],
                    window.is_maximized(), window.is_fullscreen()))
                content = window.get_child()
                try:
                    min_w, nat_w, _a, _b = content.measure(Gtk.Orientation.HORIZONTAL, -1)
                    min_h, nat_h, _c, _d = content.measure(Gtk.Orientation.VERTICAL, -1)
                    _trace("content min %dx%d natural %dx%d" % (min_w, min_h, nat_w, nat_h))
                except Exception as error:  # noqa: BLE001 - the trace is the point
                    _trace("content measure failed: %r" % error)

                # Exactly one set of window controls and no strip of the
                # toolkit's own. Run 179's frame had two sets of lights because
                # the headerbar was removed without telling GTK, and a picture
                # caught it only because someone looked. This counts them, and
                # the capture refuses the store's frame when the count is wrong.
                lights = []
                toolkits = []
                def walk(widget):
                    if isinstance(widget, Gtk.Button) and widget.has_css_class("zient-light"):
                        lights.append(widget)
                    if widget.get_css_name() in ("windowcontrols", "headerbar"):
                        toolkits.append(widget.get_css_name())
                    child = widget.get_first_child()
                    while child is not None:
                        walk(child)
                        child = child.get_next_sibling()
                walk(window)
                _trace("window-controls lights=%d toolkit=%d %s" % (
                    len(lights), len(toolkits), ",".join(toolkits)))
                # Where each light actually is, not only how many there are.
                # Run 192's frame has two coloured lights and no red one, while
                # the same code in the rig draws three; a count of three widgets
                # is true in both cases, so the numbers are what tell them apart.
                for index, light in enumerate(lights):
                    allocation = light.get_allocation()
                    _trace("light %d at %d,%d %dx%d" % (
                        index, allocation.x, allocation.y,
                        allocation.width, allocation.height))
                if len(lights) != 3 or toolkits:
                    _trace("WINDOW-CONTROLS-WRONG lights=%d toolkit=%s" % (
                        len(lights), ",".join(toolkits) or "none"))

                def drawn():
                    _trace("drawn %dx%d" % (window.get_width(), window.get_height()))
                    # The pane's own numbers, so the next run says whether the
                    # column is the width it was asked for rather than leaving it
                    # to be inferred from where the lights landed.
                    try:
                        column = split.get_start_child()
                        allocation = column.get_allocation()
                        _trace("sidebar column at %d,%d %dx%d, paned position %d" % (
                            allocation.x, allocation.y, allocation.width,
                            allocation.height, split.get_position()))
                    except Exception as error:  # noqa: BLE001 - the trace is the point
                        _trace("sidebar column unreadable: %r" % error)
                    # The same lights again, now that the window has been laid
                    # out. The print above happens at map time, when every
                    # allocation is still -1,-1 2x2, so it can say how many
                    # lights exist and nothing about where they went. Run
                    # 49706947612's frame draws two of them and no red one, and a
                    # trace taken before layout cannot tell that apart from three
                    # lights that are all misplaced - which is the difference
                    # between a missing widget and a broken allocation.
                    for index, light in enumerate(lights):
                        allocation = light.get_allocation()
                        # Where the light is inside its own parent says nothing
                        # about where it lands on screen: run 49730943940's trace
                        # has them at 0,25,50 and the frame has two of them left
                        # of the window's edge. The coordinates relative to the
                        # window are the ones that answer that.
                        try:
                            offset = light.translate_coordinates(window, 0, 0)
                            where = "%d,%d in the window" % (offset[0], offset[1]) \
                                if offset else "not in the window's tree"
                        except Exception as error:  # noqa: BLE001 - the trace is the point
                            where = "position unreadable: %r" % error
                        _trace("light %d drawn at %d,%d %dx%d mapped=%s visible=%s %s" % (
                            index, allocation.x, allocation.y,
                            allocation.width, allocation.height,
                            light.get_mapped(), light.get_visible(), where))
                    _geometry_note(window, "drawn")
                    # And the whole widget tree once, so a control nobody can
                    # account for in a frame can be named from the run's own
                    # files instead of guessed at.
                    try:
                        _widget_tree(window, "store drawn %dx%d" % (
                            window.get_width(), window.get_height()))
                    except Exception as error:  # noqa: BLE001 - the trace is the point
                        _trace("widget tree failed: %r" % error)
                    _ready_marker()
                    return False

                # A frame or two after the map is when there is something to
                # photograph; the capture's picture is taken after this marker.
                GLib.timeout_add(1500, drawn)

                # And keep noting it while the run lasts, but only when it
                # changes: a window that is resized between the map and the
                # shot has to leave two numbers in the log, not one.
                last = [window.get_width(), window.get_height()]

                def watch():
                    size = [window.get_width(), window.get_height()]
                    if size != last:
                        last[:] = size
                        _geometry_note(window, "resized")
                    return True

                GLib.timeout_add(1000, watch)
                return False

            window.connect("map", on_map)
            window.present()
            # After present, not before: a maximize request on a window that has
            # not been mapped yet is dropped, which is why run 109's blur frame
            # had no full-screen window in it.
            if os.environ.get("ZIENT_MAXIMIZE") == "1":
                window.maximize()
            _trace("window presented")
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
        except Exception as error:  # noqa: BLE001 - the trace is the point
            _trace("activate failed: %r" % error)
            import traceback as _tb
            _tb_text = _tb.format_exc().replace(chr(10), " | ")
            _trace(_tb_text if len(_tb_text) <= 600 else "... " + _tb_text[-560:])

    # Command, not Control: Super is the Command key on a PC keyboard. These are
    # the two every window has, and they are set on the application so they work
    # wherever the focus is inside it.
    app.set_accels_for_action("app.quit", ["<Super>q"])
    app.set_accels_for_action("window.close", ["<Super>w"])
    app.connect("activate", on_activate)
    _trace("running the application")
    result = app.run(argv or [])
    _trace("application exited %s" % result)
    return result
