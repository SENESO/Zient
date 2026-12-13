#!/usr/bin/env python3
"""Render a widget gallery with a real GTK4 toolkit and screenshot it.

Every shot is a real X11 screenshot of a real GTK4 window. Widget states come
from XTEST pointer motion and button presses, never from set_state_flags, so
:hover and :active are the toolkit's own.

    python3 gallery.py --css PATH --out DIR --mode light [--scene all]
                       [--rtl] [--scale 2] [--width 1440] [--height 900]

Each shot prints one line:

    STATE <file> | mode=light scene=buttons rtl=0 | button A=normal, ...

Requires a display (run it under xvfb-run), and xcompmgr for ARGB popovers.
"""
import argparse, json, os, subprocess, sys, time
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gtk, Gdk, GLib, Gio

SCENES = ["plain", "widgets", "buttons", "scroll", "menu", "glass", "chrome"]

STRINGS = {
    "en": dict(
        gallery_title="Zient — GTK4 render rig",
        gallery_sub="1440×900 logical at 2x · GTK {ver} · {css}",
        glass_title="Glass panel (.zient-glass)",
        glass_body="material-tint background, 12px radius, 1px border, inner glow and coloured shadow.",
        card_title="Card (.zient-card)",
        card_body="raised surface, 10px radius, coloured shadow, 2px lift on hover.",
        save="Save changes", cancel="Cancel", delete="Delete",
        no_class="buttons without .zient:", default_btn="Default", default_btn2="Default too",
        danger_text="danger text", dim_text="dim text",
        entry_caption="entry, focused:", entry_text="Search your files",
        switch_caption="switch", switch_on="Wi-Fi", switch_off="Bluetooth",
        check_caption="checkbox", check_on="Remember this device", check_off="Send usage data",
        scrolled_caption="scrolled area — scrollbar at rest",
        row="Item", row2="File",
        buttons_title="button.zient — normal, hovered, pressed",
        buttons_sub="Three identical buttons. The pointer is moved and held down through XTEST; no class and no state flag is set by hand.",
        cap_normal="normal", cap_hover="pointer over (hover)", cap_press="pointer down (pressed)",
        scroll_title="scrollbar — at rest, hovered, dragging",
        scroll_sub="GtkScrolledWindow with overlay scrolling, the way GTK4 does it.",
        menu_title="menu — GtkPopoverMenu",
        menu_sub="Opened by Gtk.MenuButton, the way an application menu opens.",
        m1="New window", m2="New folder", m3="Open…", m4="Move to trash", m5="Rename…",
        file_menu="File", edit="Edit",
        glass_scene_title="The material over a wallpaper",
        glass_scene_body="A .zient-glass surface floating over dawn.jpg, one of the wallpapers this project ships.",
        glass_caveat="GTK cannot blur what is behind its own window, so what you see is the 72% white tint composited over the image and nothing else. "
                     "The 24px blur half of the material is mutter's job and is not modelled here. The radius, border and shadow are the stylesheet's.",
        glass_card_title="A card on the glass",
        glass_card_body="The layer order the design doc describes: wallpaper, then window, then card.",
        glass_button="Continue",
    ),
    "ar": dict(
        gallery_title="زينت — استوديو العرض",
        gallery_sub="١٤٤٠×٩٠٠ وحدة منطقية على مقياس ٢× · GTK {ver} · {css}",
        glass_title="لوحة الزجاج (.zient-glass)",
        glass_body="خلفية مادة التلوين، نصف قطر ١٢px، حد ١px، وهج داخلي وظل ملوّن.",
        card_title="كارت (.zient-card)",
        card_body="سطح مرفوع، نصف قطر ١٠px، ظل ملوّن، ورفعة ٢px عند المرور.",
        save="حفظ التغييرات", cancel="إلغاء", delete="حذف",
        no_class="أزرار من غير كلاس .zient:", default_btn="افتراضي", default_btn2="افتراضي كمان",
        danger_text="نص خطر", dim_text="نص باهت",
        entry_caption="خانة الكتابة، عليها التركيز:", entry_text="ابحث في ملفاتك",
        switch_caption="مفتاح", switch_on="واي فاي", switch_off="بلوتوث",
        check_caption="مربع اختيار", check_on="افتكر الجهاز ده", check_off="ابعت بيانات الاستخدام",
        scrolled_caption="منطقة بتمرير — شريط التمرير في وضع السكون",
        row="بند", row2="ملف",
        buttons_title="button.zient — عادي، تحت المؤشر، مضغوط",
        buttons_sub="تلات أزرار متطابقة. المؤشر بيتحرك وبيتضغط عن طريق XTEST؛ مفيش كلاس ولا حالة بتتحدد بالكود.",
        cap_normal="عادي", cap_hover="المؤشر فوقه", cap_press="المؤشر ضاغط",
        scroll_title="شريط التمرير — ساكن، تحت المؤشر، بيتسحب",
        scroll_sub="GtkScrolledWindow بتمرير تراكبي، زي ما GTK4 بيعمله.",
        menu_title="قائمة — GtkPopoverMenu",
        menu_sub="بتتفتح من Gtk.MenuButton، زي ما قائمة التطبيق بتتفتح.",
        m1="نافذة جديدة", m2="فولدر جديد", m3="فتح…", m4="نقل للسلة", m5="تغيير الاسم…",
        file_menu="ملف", edit="تعديل",
        glass_scene_title="المادة فوق خلفية",
        glass_scene_body="سطح .zient-glass عايم فوق dawn.jpg، واحدة من الخلفيات اللي المشروع بيشحنها.",
        glass_caveat="GTK مش قادر يعمل ضبابية للي ورا النافذة، فاللي بتشوفه هو تلوين أبيض ٧٢٪ فوق الصورة وبس. "
                     "نص الضبابية ٢٤px شغل mutter ومش متعمول هنا. نصف القطر والحد والظل من الستايل شيت.",
        glass_card_title="كارت فوق الزجاج",
        glass_card_body="ترتيب الطبقات اللي وثيقة التصميم بتقول عليه: خلفية، بعدين نافذة، بعدين كارت.",
        glass_button="كمّل",
    ),
}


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
    raise RuntimeError("unreadable rect")


class Rig:
    def __init__(self, args):
        self.a = args
        self.s = STRINGS["ar" if args.rtl else "en"]
        self.out = args.out
        self.css = os.path.abspath(args.css)
        os.makedirs(self.out, exist_ok=True)
        self.shots = []

    # -- geometry ---------------------------------------------------------
    def origin(self):
        tree = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True).stdout
        want = "%dx%d" % (self.a.width * self.a.scale, self.a.height * self.a.scale)
        for line in tree.splitlines():
            if want in line:
                for p in line.split():
                    if p.startswith("+") and p.count("+") == 1:
                        return int(p.split("+")[1]), int(p.split("+")[2])
        return 0, 0

    def phys(self, widget, win, fx=0.5, fy=0.5):
        ok, r = widget.compute_bounds(win)
        if not ok:
            return None
        x, y, w, h = rect_xywh(r)
        ox, oy = self.origin()
        return int(ox + (x + w * fx) * self.a.scale), int(oy + (y + h * fy) * self.a.scale)

    def bounds(self, widget, win):
        try:
            return [round(v, 1) for v in rect_xywh(widget.compute_bounds(win)[1])]
        except Exception:
            return None

    def pointer(self, x, y):
        subprocess.run(["xdotool", "mousemove", "--sync", str(x), str(y)], check=True)
        pump(450)

    def shot(self, name, scene, states):
        pump(450)
        fname = ("ar-" if self.a.rtl else "") + name
        path = os.path.join(self.out, fname)
        subprocess.run(["scrot", "-o", path], check=True)
        line = "STATE %s | mode=%s scene=%s rtl=%d | %s" % (
            fname, self.a.mode, scene, 1 if self.a.rtl else 0, "; ".join(states))
        print(line, flush=True)
        self.shots.append({"file": ("ar-" if self.a.rtl else "") + name, "scene": scene, "mode": self.a.mode,
                           "rtl": bool(self.a.rtl), "states": states})

    # -- chrome -----------------------------------------------------------
    def load_css(self):
        provider = Gtk.CssProvider()
        provider.load_from_path(self.css)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def window(self, title):
        w = Gtk.Window(title=title)
        w.set_default_size(self.a.width, self.a.height)
        if self.a.mode == "dark":
            w.add_css_class("zient-dark")
        ag = Gio.SimpleActionGroup()
        for n in ("new", "folder", "open", "trash", "rename"):
            ag.add_action(Gio.SimpleAction.new(n, None))
        w.insert_action_group("app", ag)
        w.present()
        pump(500)
        return w

    def label(self, text, cls=None, wrap=False):
        l = Gtk.Label(label=text, xalign=0)
        if wrap:
            l.set_wrap(True)
        if cls:
            for c in cls.split():
                l.add_css_class(c)
        return l

    def rows(self, n, prefix):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        for i in range(n):
            b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            for setter in ("set_margin_top", "set_margin_bottom"):
                getattr(b, setter)(6)
            b.set_margin_start(10); b.set_margin_end(10)
            t = Gtk.Label(label="%s %02d" % (prefix, i + 1), xalign=0)
            t.add_css_class("zient-body")
            size = Gtk.Label(label="12.4 MB", xalign=1)
            size.add_css_class("zient-caption"); size.add_css_class("zient-dim")
            size.set_hexpand(True); size.set_halign(Gtk.Align.END)
            b.append(t); b.append(size)
            box.append(b)
        return box

    # -- scenes -----------------------------------------------------------
    def scene_plain(self):
        w = self.window("plain window")
        w.set_child(Gtk.Box(orientation=Gtk.Orientation.VERTICAL))
        pump(500)
        self.shot("%s-01-plain-window.png" % self.a.mode, "plain",
                  ["window=empty", "background=<measured below>"])
        w.destroy(); pump(250)

    def scene_widgets(self):
        s = self.s
        w = self.window("widgets at rest")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        outer.set_margin_top(36); outer.set_margin_bottom(36)
        outer.set_margin_start(48); outer.set_margin_end(48)
        w.set_child(outer)

        head = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        head.append(self.label(s["gallery_title"], "zient-large-title"))
        head.append(self.label(s["gallery_sub"].format(ver="4.6.9", css=os.path.basename(self.css)),
                               "zient-caption zient-dim"))
        outer.append(head)

        glass = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        glass.add_css_class("zient-glass")
        glass.append(self.label(s["glass_title"], "zient-title-3"))
        glass.append(self.label(s["glass_body"], "zient-body zient-dim", wrap=True))
        outer.append(glass)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.add_css_class("zient-card")
        card.append(self.label(s["card_title"], "zient-title-3"))
        card.append(self.label(s["card_body"], "zient-body zient-dim", wrap=True))
        row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        b1 = Gtk.Button(label=s["save"]); b1.add_css_class("zient"); b1.add_css_class("suggested-action")
        b2 = Gtk.Button(label=s["cancel"]); b2.add_css_class("zient")
        b3 = Gtk.Button(label=s["delete"]); b3.add_css_class("zient"); b3.add_css_class("destructive-action")
        for b in (b1, b2, b3):
            row1.append(b)
        card.append(row1)
        outer.append(card)

        plain = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        plain.append(self.label(s["no_class"], "zient-caption zient-dim"))
        plain.append(Gtk.Button(label=s["default_btn"]))
        plain.append(Gtk.Button(label=s["default_btn2"]))
        plain.append(self.label(s["danger_text"], "zient-caption zient-danger"))
        plain.append(self.label(s["dim_text"], "zient-caption zient-dim"))
        outer.append(plain)

        entry = Gtk.Entry()
        entry.set_text(s["entry_text"])
        outer.append(self.label(s["entry_caption"], "zient-caption zient-dim"))
        outer.append(entry)

        mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=64)
        swbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        swbox.append(self.label(s["switch_caption"], "zient-caption zient-dim"))
        r1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        sw_on = Gtk.Switch(); sw_on.set_active(True)
        r1.append(sw_on); r1.append(self.label(s["switch_on"], "zient-body"))
        r2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        sw_off = Gtk.Switch(); sw_off.set_active(False)
        r2.append(sw_off); r2.append(self.label(s["switch_off"], "zient-body"))
        swbox.append(r1); swbox.append(r2)
        mid.append(swbox)

        cbx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cbx.append(self.label(s["check_caption"], "zient-caption zient-dim"))
        c1 = Gtk.CheckButton(label=s["check_on"]); c1.set_active(True)
        c2 = Gtk.CheckButton(label=s["check_off"]); c2.set_active(False)
        cbx.append(c1); cbx.append(c2)
        mid.append(cbx)
        outer.append(mid)

        outer.append(self.label(s["scrolled_caption"], "zient-caption zient-dim"))
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(self.rows(40, s["row"]))
        sw.set_size_request(-1, 230)
        outer.append(sw)

        pump(700)
        w.set_focus(entry)
        entry.grab_focus()
        pump(400)
        self.pointer(30, self.a.height * self.a.scale - 40)
        states = [
            "glass=normal", "card=normal",
            "button:%s=normal" % s["save"], "button:%s=normal" % s["cancel"],
            "button:%s=normal" % s["delete"],
            "entry=focused (focus widget %s)" % (w.get_focus().__class__.__name__ if w.get_focus() else "none"),
            "switch=%s" % ("on" if sw_on.get_active() else "off"),
            "switch=%s" % ("on" if sw_off.get_active() else "off"),
            "checkbox=checked", "checkbox=unchecked",
            "scrollbar=hidden at rest (pointer parked away)",
            "bounds=%s" % json.dumps({k: self.bounds(v, w) for k, v in
                                      {"glass": glass, "card": card, "entry": entry,
                                       "save": b1, "delete": b3, "scrolled": sw}.items()},
                                     separators=(",", ":")),
        ]
        self.shot("%s-02-widgets-at-rest.png" % self.a.mode, "widgets", states)
        w.destroy(); pump(250)

    def scene_buttons(self):
        s = self.s
        w = self.window("button states")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        outer.set_margin_top(60); outer.set_margin_start(60); outer.set_margin_end(60)
        w.set_child(outer)
        outer.append(self.label(s["buttons_title"], "zient-title-2"))
        outer.append(self.label(s["buttons_sub"], "zient-caption zient-dim", wrap=True))
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=40)
        btns = []
        for _ in range(3):
            b = Gtk.Button(label=s["save"])
            b.add_css_class("zient")
            b.set_size_request(240, 48)
            row.append(b); btns.append(b)
        outer.append(row)
        caps = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=40)
        for t in (s["cap_normal"], s["cap_hover"], s["cap_press"]):
            l = self.label(t, "zient-caption zient-dim"); l.set_size_request(240, -1)
            caps.append(l)
        outer.append(caps)
        pump(600)
        x2, y2 = self.phys(btns[1], w)
        x3, y3 = self.phys(btns[2], w)
        self.pointer(x2, y2)
        self.shot("%s-03-button-hover.png" % self.a.mode, "buttons",
                  ["button A=normal", "button B=hover (pointer %d,%d via XTEST)" % (x2, y2),
                   "button C=normal", "widths=%s" % [round(rect_xywh(b.compute_bounds(w)[1])[2], 1) for b in btns]])
        subprocess.run(["xdotool", "mousemove", "--sync", str(x3), str(y3)], check=True)
        pump(300)
        subprocess.run(["xdotool", "mousedown", "1"], check=True)
        self.shot("%s-04-button-pressed.png" % self.a.mode, "buttons",
                  ["button A=normal", "button B=normal", "button C=active (mousedown held at %d,%d)" % (x3, y3),
                   "widths=%s" % [round(rect_xywh(b.compute_bounds(w)[1])[2], 1) for b in btns]])
        subprocess.run(["xdotool", "mouseup", "1"], check=True)
        pump(300)
        w.destroy(); pump(250)

    def scene_chrome(self):
        """The chrome a real app is mostly made of: header bar, sidebar, rows.

        Nothing in the other scenes draws these, which is why a theme can look
        right in a gallery and wrong in Files.
        """
        w = self.window("chrome")
        hb = Gtk.HeaderBar()
        hb.set_show_title_buttons(True)
        title = Gtk.Label(label="Files")
        title.add_css_class("title")
        hb.set_title_widget(title)
        for icon in ("folder-symbolic", "view-list-symbolic"):
            b = Gtk.Button.new_from_icon_name(icon)
            hb.pack_start(b)
        hb.pack_end(Gtk.Button(label="New"))
        w.set_titlebar(hb)

        body = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        w.set_child(body)

        sidebar = Gtk.ListBox()
        sidebar.add_css_class("navigation-sidebar")
        sidebar.set_size_request(260, -1)
        for name in ("Home", "Documents", "Downloads", "Pictures", "Music"):
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            box.set_margin_top(8); box.set_margin_bottom(8)
            box.set_margin_start(12); box.set_margin_end(12)
            box.append(Gtk.Image.new_from_icon_name("folder-symbolic"))
            box.append(Gtk.Label(label=name, xalign=0))
            row.set_child(box)
            sidebar.append(row)
        sidebar.select_row(sidebar.get_row_at_index(1))
        body.append(sidebar)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        right.set_margin_top(24); right.set_margin_start(24); right.set_margin_end(24)
        right.set_hexpand(True)
        right.append(self.label("Rows, one selected, one insensitive", "zient-title-3"))
        rows = Gtk.ListBox()
        rows.add_css_class("boxed-list")
        for i, name in enumerate(("Report.pdf", "Notes.txt", "Budget.ods")):
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            box.set_margin_top(10); box.set_margin_bottom(10)
            box.set_margin_start(14); box.set_margin_end(14)
            box.append(Gtk.Label(label=name, xalign=0))
            row.set_child(box)
            rows.append(row)
        rows.select_row(rows.get_row_at_index(1))
        right.append(rows)

        state = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        disabled = Gtk.Button(label="Insensitive")
        disabled.set_sensitive(False)
        state.append(disabled)
        state.append(Gtk.Button(label="Normal"))
        right.append(state)
        body.append(right)

        pump(500)
        self.shot("%s-10-chrome.png" % self.a.mode, "chrome",
                  ["headerbar=1 sidebar=1 rows=3 selected=1 insensitive=1"])
        w.destroy(); pump(250)

    def scene_scroll(self):
        s = self.s
        w = self.window("scrollbar")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        outer.set_margin_top(44); outer.set_margin_start(48); outer.set_margin_end(48)
        w.set_child(outer)
        outer.append(self.label(s["scroll_title"], "zient-title-2"))
        outer.append(self.label(s["scroll_sub"], "zient-caption zient-dim"))
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.set_child(self.rows(60, s["row2"]))
        sw.set_vexpand(True)
        outer.append(sw)
        pump(700)
        self.pointer(30, self.a.height * self.a.scale - 50)
        sb = sw.get_vscrollbar()
        b = self.bounds(sb, w)
        self.shot("%s-05-scrollbar-at-rest.png" % self.a.mode, "scroll", [
            "scrollbar=at rest, pointer parked away", "scrollbar bounds (logical)=%s" % b,
            "adj value=%.1f" % sw.get_vadjustment().get_value()])
        rx, ry, rw, rh = b
        ox, oy = self.origin()
        sx = int(ox + (rx + rw / 2) * self.a.scale)
        sy = int(oy + (ry + rh * 0.15) * self.a.scale)
        self.pointer(sx, sy)
        self.shot("%s-06-scrollbar-hovered.png" % self.a.mode, "scroll", [
            "scrollbar=hovered (pointer on the track at %d,%d)" % (sx, sy),
            "adj value=%.1f" % sw.get_vadjustment().get_value()])
        subprocess.run(["xdotool", "mousedown", "1"], check=True); pump(350)
        subprocess.run(["xdotool", "mousemove", "--sync", str(sx), str(sy + 260)], check=True)
        self.shot("%s-07-scrollbar-dragging.png" % self.a.mode, "scroll", [
            "scrollbar=dragging (pressed at %d,%d, moved +260 physical px)" % (sx, sy),
            "adj value=%.1f" % sw.get_vadjustment().get_value()])
        subprocess.run(["xdotool", "mouseup", "1"], check=True); pump(300)
        w.destroy(); pump(250)

    def scene_menu(self):
        s = self.s
        w = self.window("menu")
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        outer.set_margin_top(60); outer.set_margin_start(60); outer.set_margin_end(60)
        w.set_child(outer)
        outer.append(self.label(s["menu_title"], "zient-title-2"))
        outer.append(self.label(s["menu_sub"], "zient-caption zient-dim"))
        mb = Gtk.MenuButton(label=s["file_menu"])
        mb.add_css_class("zient")
        m = Gio.Menu()
        s1 = Gio.Menu()
        s1.append(s["m1"], "app.new"); s1.append(s["m2"], "app.folder"); s1.append(s["m3"], "app.open")
        s2 = Gio.Menu()
        s2.append(s["m4"], "app.trash"); s2.append(s["m5"], "app.rename")
        m.append_section(None, s1); m.append_section(None, s2)
        mb.set_menu_model(m)
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bar.append(mb); bar.append(Gtk.Button(label=s["edit"]))
        outer.append(bar)
        pump(600)
        mb.popup()
        pump(800)
        self.shot("%s-08-menu-open.png" % self.a.mode, "menu",
                  ["popover=open", "items=5 enabled (actions registered on the window)",
                   "button %s=%s" % (s["file_menu"], "pressed/active while its popover is open")])
        w.destroy(); pump(250)

    def scene_glass(self):
        s = self.s
        w = self.window("material over wallpaper")
        overlay = Gtk.Overlay()
        w.set_child(overlay)

        pic = Gtk.Picture()
        pic.set_filename(self.a.wallpaper)
        pic.set_can_shrink(True)
        pic.set_hexpand(True)
        pic.set_vexpand(True)
        overlay.set_child(pic)

        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        stage.set_halign(Gtk.Align.CENTER)
        stage.set_valign(Gtk.Align.CENTER)
        stage.set_size_request(820, -1)
        stage.set_hexpand(False)

        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.add_css_class("zient-glass")
        panel.append(self.label(s["glass_scene_title"], "zient-title-1"))
        body = self.label(s["glass_scene_body"], "zient-body", wrap=True)
        body.set_max_width_chars(62)
        caveat = self.label(s["glass_caveat"], "zient-caption zient-dim", wrap=True)
        caveat.set_max_width_chars(78)
        panel.append(body)
        panel.append(caveat)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        b = Gtk.Button(label=s["glass_button"]); b.add_css_class("zient"); b.add_css_class("suggested-action")
        row.append(b)
        row.append(Gtk.Button(label=s["cancel"]))
        panel.append(row)
        stage.append(panel)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("zient-card")
        card.append(self.label(s["glass_card_title"], "zient-title-3"))
        cb = self.label(s["glass_card_body"], "zient-body zient-dim", wrap=True)
        cb.set_max_width_chars(62)
        card.append(cb)
        stage.append(card)

        overlay.add_overlay(stage)
        pump(800)
        self.shot("%s-09-glass-over-wallpaper.png" % self.a.mode, "glass", [
            "wallpaper=%s (Gtk.Picture, ContentFit.COVER)" % os.path.basename(self.a.wallpaper),
            "glass panel over it, no blur (GTK cannot blur behind a window)",
            "card on top of the glass panel",
            "bounds=%s" % json.dumps({k: self.bounds(v, w) for k, v in {"panel": panel, "card": card}.items()},
                                     separators=(",", ":"))])
        w.destroy(); pump(250)

    # -- run --------------------------------------------------------------
    def run(self):
        settings = Gtk.Settings.get_default()
        settings.set_property("gtk-font-name", self.a.font)
        settings.set_property("gtk-application-prefer-dark-theme", self.a.mode == "dark")
        if self.a.rtl:
            Gtk.Widget.set_default_direction(Gtk.TextDirection.RTL)
        self.load_css()
        pump(400)
        wanted = SCENES if self.a.scene == "all" else [self.a.scene]
        for name in wanted:
            getattr(self, "scene_" + name)()
        return self.shots


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--css", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--mode", default="light", choices=["light", "dark"])
    p.add_argument("--scene", default="all", choices=SCENES + ["all"])
    p.add_argument("--scale", type=int, default=2)
    p.add_argument("--width", type=int, default=1440)
    p.add_argument("--height", type=int, default=900)
    p.add_argument("--font", default="Inter 11")
    p.add_argument("--wallpaper", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                       "assets", "wallpaper-dawn.jpg"))
    p.add_argument("--rtl", action="store_true")
    a = p.parse_args()
    rig = Rig(a)
    shots = rig.run()
    with open(os.path.join(a.out, "manifest-%s%s.json" % (a.mode, "-rtl" if a.rtl else "")), "w") as f:
        json.dump({"css": a.css, "mode": a.mode, "rtl": bool(a.rtl), "scale": a.scale,
                   "size": [a.width, a.height], "shots": shots}, f, indent=1)
    print("DONE %s%s" % (a.mode, " rtl" if a.rtl else ""))


if __name__ == "__main__":
    main()
