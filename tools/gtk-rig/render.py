#!/usr/bin/env python3
"""Zient GTK4 render rig.

Real GTK4 widgets, the project's real gtk.css, a real X display, a real X11
screenshot at 2x. Nothing is drawn by hand and no widget state is faked: the
pointer is moved and pressed through XTEST, so :hover and :active come from the
toolkit's own event handling.

    xvfb-run -a -s "-screen 0 2880x1800x24" bash -c 'xcompmgr & python3 render.py light'
"""
import gi, os, pathlib, subprocess, sys, time, json
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, Gdk, GLib, Gio

SCALE = int(os.environ.get("RIG_SCALE", "2"))
W, H = 1440, 900                      # logical, a 13" laptop panel
OUT = os.environ.get("RIG_OUT", "/downloads/shots")
CSS = os.environ.get("RIG_CSS", str(pathlib.Path(__file__).resolve().parents[2] / "mkosi.extra/etc/gtk-4.0/gtk.css"))
os.makedirs(OUT, exist_ok=True)

MODE = sys.argv[1] if len(sys.argv) > 1 else "light"
DARK = MODE == "dark"

# ---------------------------------------------------------------- plumbing
def pump(ms=300):
    ctx = GLib.MainContext.default()
    end = time.time() + ms / 1000.0
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.004)

def rect_xywh(r):
    for get in (lambda: (r.x, r.y, r.width, r.height),
                lambda: (r.origin.x, r.origin.y, r.size.width, r.size.height),
                lambda: (r[0], r[1], r[2], r[3])):
        try:
            return tuple(float(v) for v in get())
        except Exception:
            continue
    raise RuntimeError("unreadable rect: %r" % (r,))

def window_origin():
    tree = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True).stdout
    for line in tree.splitlines():
        if ("%dx%d" % (W * SCALE, H * SCALE)) in line:
            parts = line.split()
            for p in parts:
                if p.startswith("+") and p.count("+") == 1:
                    return int(p.split("+")[1]), int(p.split("+")[2])
    return 0, 0

def phys(widget, win):
    ok, r = widget.compute_bounds(win)
    if not ok:
        return None
    x, y, wd, ht = rect_xywh(r)
    ox, oy = window_origin()
    return (int(ox + (x + wd / 2) * SCALE), int(oy + (y + ht / 2) * SCALE))

def pointer(x, y):
    subprocess.run(["xdotool", "mousemove", "--sync", str(x), str(y)], check=True)
    pump(450)

def shot(name):
    pump(450)
    path = os.path.join(OUT, name)
    subprocess.run(["scrot", "-o", path], check=True)
    print("SHOT", path, os.path.getsize(path), flush=True)

def load_css():
    provider = Gtk.CssProvider()
    provider.load_from_path(CSS)
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

def new_window(title):
    w = Gtk.Window(title=title)
    w.set_default_size(W, H)
    if DARK:
        w.add_css_class("zient-dark")
    ag = Gio.SimpleActionGroup()
    for n in ("new", "folder", "open", "trash", "rename"):
        ag.add_action(Gio.SimpleAction.new(n, None))
    w.insert_action_group("app", ag)
    w.present()
    pump(500)
    return w

def label(text, cls=None, wrap=False):
    l = Gtk.Label(label=text, xalign=0)
    if wrap:
        l.set_wrap(True)
    if cls:
        for c in cls.split():
            l.add_css_class(c)
    return l

def rows(n, prefix="Row"):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    for i in range(n):
        b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        b.set_margin_top(6); b.set_margin_bottom(6)
        b.set_margin_start(10); b.set_margin_end(10)
        t = Gtk.Label(label="%s %02d" % (prefix, i + 1), xalign=0)
        t.add_css_class("zient-body")
        s = Gtk.Label(label="12.4 MB", xalign=1)
        s.add_css_class("zient-caption"); s.add_css_class("zient-dim")
        s.set_hexpand(True); s.set_halign(Gtk.Align.END)
        b.append(t); b.append(s)
        box.append(b)
    return box

geo = {}

# ------------------------------------------------------------------ scenes
def scene_plain():
    w = new_window("plain window")
    w.set_child(Gtk.Box(orientation=Gtk.Orientation.VERTICAL))
    pump(500)
    shot("%s-01-plain-window.png" % MODE)
    w.destroy(); pump(250)

def scene_widgets():
    w = new_window("widgets at rest")
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
    outer.set_margin_top(36); outer.set_margin_bottom(36)
    outer.set_margin_start(48); outer.set_margin_end(48)
    w.set_child(outer)

    head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    head.append(label("Zient — GTK4 render rig", "zient-large-title"))
    head.append(label("1440×900 logical at 2x · GTK 4.6.9 · gtk.css loaded as the application provider",
                      "zient-caption zient-dim"))
    outer.append(head)

    glass = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    glass.add_css_class("zient-glass")
    glass.append(label("Glass panel (.zient-glass)", "zient-title-3"))
    glass.append(label("material-tint background, 12px radius, 1px border, inner glow + coloured shadow.",
                       "zient-body zient-dim", wrap=True))
    outer.append(glass)

    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
    card.add_css_class("zient-card")
    card.append(label("Card (.zient-card)", "zient-title-3"))
    card.append(label("raised surface, 10px radius, coloured shadow, 2px lift on hover.",
                      "zient-body zient-dim", wrap=True))
    row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    b1 = Gtk.Button(label="Save changes"); b1.add_css_class("zient"); b1.add_css_class("suggested-action")
    b2 = Gtk.Button(label="Cancel"); b2.add_css_class("zient")
    b3 = Gtk.Button(label="Delete"); b3.add_css_class("zient"); b3.add_css_class("destructive-action")
    for b in (b1, b2, b3):
        row1.append(b)
    card.append(row1)
    outer.append(card)

    plain = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
    plain.append(label("buttons without .zient:", "zient-caption zient-dim"))
    plain.append(Gtk.Button(label="Default"))
    plain.append(Gtk.Button(label="Default too"))
    plain.append(label("danger text", "zient-caption zient-danger"))
    plain.append(label("dim text", "zient-caption zient-dim"))
    outer.append(plain)

    entry = Gtk.Entry()
    entry.set_text("Search your files")
    outer.append(label("entry, focused:", "zient-caption zient-dim"))
    outer.append(entry)

    mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=64)
    swbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    swbox.append(label("switch", "zient-caption zient-dim"))
    r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    sw_on = Gtk.Switch(); sw_on.set_active(True)
    r1.append(sw_on); r1.append(label("Wi-Fi", "zient-body"))
    r2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    sw_off = Gtk.Switch(); sw_off.set_active(False)
    r2.append(sw_off); r2.append(label("Bluetooth", "zient-body"))
    swbox.append(r1); swbox.append(r2)
    mid.append(swbox)

    cbx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    cbx.append(label("checkbox", "zient-caption zient-dim"))
    c1 = Gtk.CheckButton(label="Remember this device"); c1.set_active(True)
    c2 = Gtk.CheckButton(label="Send usage data"); c2.set_active(False)
    cbx.append(c1); cbx.append(c2)
    mid.append(cbx)
    outer.append(mid)

    outer.append(label("scrolled area — scrollbar at rest", "zient-caption zient-dim"))
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_child(rows(40, "Item"))
    sw.set_size_request(-1, 230)
    outer.append(sw)

    pump(700)
    w.set_focus(entry)
    entry.grab_focus()
    pump(400)
    pointer(30, 1760)
    shot("%s-02-widgets-at-rest.png" % MODE)
    named = {"glass": glass, "card": card, "save_button": b1, "cancel_button": b2,
             "delete_button": b3, "default_button": plain.get_first_child().get_next_sibling(),
             "entry": entry, "switch_on": sw_on, "switch_off": sw_off,
             "check_on": c1, "check_off": c2, "scrolled": sw}
    bounds = {}
    for k, widget in named.items():
        try:
            bounds[k] = [round(v, 1) for v in rect_xywh(widget.compute_bounds(w)[1])]
        except Exception as exc:
            bounds[k] = str(exc)
    geo["widgets"] = {
        "focus_widget": str(w.get_focus().__class__.__name__) if w.get_focus() else None,
        "window_active": bool(w.is_active()),
        "bounds": bounds,
    }
    w.destroy(); pump(250)

def scene_buttons():
    w = new_window("button states")
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
    outer.set_margin_top(60); outer.set_margin_start(60); outer.set_margin_end(60)
    w.set_child(outer)
    outer.append(label("button.zient — normal, hovered, pressed", "zient-title-2"))
    outer.append(label("Three identical buttons. The pointer is moved and held down through XTEST; "
                       "no class and no state flag is set by hand.", "zient-caption zient-dim", wrap=True))
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=40)
    btns = []
    for i in range(3):
        b = Gtk.Button(label="Save changes")
        b.add_css_class("zient")
        b.set_size_request(240, 48)
        row.append(b); btns.append(b)
    outer.append(row)
    caps = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=40)
    for t in ("normal", "pointer over (hover)", "pointer down (pressed)"):
        l = label(t, "zient-caption zient-dim"); l.set_size_request(240, -1)
        caps.append(l)
    outer.append(caps)
    pump(600)
    x2, y2 = phys(btns[1], w)
    x3, y3 = phys(btns[2], w)
    pointer(x2, y2)
    shot("%s-03-button-hover.png" % MODE)
    subprocess.run(["xdotool", "mousemove", "--sync", str(x3), str(y3)], check=True)
    pump(300)
    subprocess.run(["xdotool", "mousedown", "1"], check=True)
    shot("%s-04-button-pressed.png" % MODE)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    pump(300)
    geo["buttons"] = {"hover_at": [x2, y2], "press_at": [x3, y3]}
    w.destroy(); pump(250)

def scene_scroll():
    w = new_window("scrollbar")
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    outer.set_margin_top(44); outer.set_margin_start(48); outer.set_margin_end(48)
    w.set_child(outer)
    outer.append(label("scrollbar — at rest, hovered, dragging", "zient-title-2"))
    outer.append(label("GtkScrolledWindow with overlay scrolling, the way GTK4 does it.",
                       "zient-caption zient-dim"))
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sw.set_child(rows(60, "File"))
    sw.set_vexpand(True)
    outer.append(sw)
    pump(700)
    pointer(30, 1750)
    shot("%s-05-scrollbar-at-rest.png" % MODE)
    sb = sw.get_vscrollbar()
    ok, r = sb.compute_bounds(w)
    rx, ry, rw, rh = rect_xywh(r)
    ox, oy = window_origin()
    sx = int(ox + (rx + rw / 2) * SCALE)
    sy = int(oy + (ry + rh * 0.15) * SCALE)
    pointer(sx, sy)
    shot("%s-06-scrollbar-hovered.png" % MODE)
    subprocess.run(["xdotool", "mousedown", "1"], check=True); pump(350)
    subprocess.run(["xdotool", "mousemove", "--sync", str(sx), str(sy + 260)], check=True)
    shot("%s-07-scrollbar-dragging.png" % MODE)
    subprocess.run(["xdotool", "mouseup", "1"], check=True); pump(300)
    geo["scrollbar"] = {"bounds_logical": [round(v, 1) for v in (rx, ry, rw, rh)]}
    w.destroy(); pump(250)

def scene_menu():
    w = new_window("menu")
    outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
    outer.set_margin_top(60); outer.set_margin_start(60); outer.set_margin_end(60)
    w.set_child(outer)
    outer.append(label("menu — GtkPopoverMenu", "zient-title-2"))
    outer.append(label("Opened by Gtk.MenuButton, the way an application menu opens.",
                       "zient-caption zient-dim"))
    mb = Gtk.MenuButton(label="File")
    mb.add_css_class("zient")
    m = Gio.Menu()
    s1 = Gio.Menu()
    s1.append("New window", "app.new"); s1.append("New folder", "app.folder")
    s1.append("Open…", "app.open")
    s2 = Gio.Menu()
    s2.append("Move to trash", "app.trash"); s2.append("Rename…", "app.rename")
    m.append_section(None, s1); m.append_section(None, s2)
    mb.set_menu_model(m)
    bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
    bar.append(mb)
    bar.append(Gtk.Button(label="Edit"))
    outer.append(bar)
    pump(600)
    mb.popup()
    pump(800)
    shot("%s-08-menu-open.png" % MODE)
    w.destroy(); pump(250)

# ------------------------------------------------------------------- run
settings = Gtk.Settings.get_default()
settings.set_property("gtk-font-name", "Inter 11")
settings.set_property("gtk-application-prefer-dark-theme", DARK)
load_css()
pump(400)

scene_plain()
scene_widgets()
scene_buttons()
scene_scroll()
scene_menu()

with open(os.path.join(OUT, "geometry-%s.json" % MODE), "w") as f:
    json.dump(geo, f, indent=1)
print("DONE", MODE)
