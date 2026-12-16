/* The Apps view.
 *
 * macOS 27 has no Launchpad: the app surface is the Apps view in Spotlight, one
 * rounded window with a category header and a tight grid of icons. This is that
 * window, drawn by us rather than the shell's paged grid, and its geometry is
 * docs/apps-view-spec.md's ratios of the icon's own width - window corner 0.47,
 * header 1.17, column pitch 1.83, gap 0.83, window 13.6 icons wide and 9.3 tall.
 *
 * The icon's size is the one number the ratios do not fix, so it is derived from
 * the screen: the reference's window is 0.56 of its screenshot's width, and it
 * is 13.6 icons wide, so one icon is 0.041 of the screen's width - 53px on a
 * 1280-wide display.
 */
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Pango from 'gi://Pango';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

/* The reference's ratios, from docs/apps-view-spec.md. Named once here so every
 * geometry decision below reads as the measurement it came from. */
const WINDOW_OF_SCREEN = 0.56;      /* window width / screenshot width */
const WINDOW_ASPECT = 638 / 438;    /* the measured window's own aspect */
const ICON_OF_WINDOW = 1 / 13.6;    /* one icon / window width */
const PITCH_OF_ICON = 1.83;
const GAP_OF_ICON = 0.83;
const HEADER_OF_ICON = 1.17;
const CORNER_OF_ICON = 0.47;
const COLUMNS = 7;

/* Desktop categories, said the way the reference's header says them. Anything
 * not in this table keeps its own name rather than being guessed at. */
const CATEGORY_NAMES = {
    AudioVideo: 'Entertainment',
    Development: 'Developer Tools',
    Education: 'Education',
    Game: 'Games',
    Graphics: 'Graphics & Design',
    Network: 'Internet',
    Office: 'Productivity & Finance',
    System: 'Utilities',
    Utility: 'Utilities',
    Settings: 'Utilities',
};

const AppsView = GObject.registerClass(
class AppsView extends St.Widget {
    _init() {
        super._init({
            style_class: 'zient-appsview-dim',
            reactive: true,
            can_focus: true,
            visible: false,
            x: 0,
            y: 0,
        });
        this._open = false;
        this._filter = '';
        this._category = null;
        this._build();
        this.connect('button-press-event', () => {
            this.close();
            return Clutter.EVENT_STOP;
        });
        /* Escape closes it, which is how the reference's window closes too. */
        this.connect('key-press-event', (actor, event) => {
            if (event.get_key_symbol() === Clutter.KEY_Escape) {
                this.close();
                return Clutter.EVENT_STOP;
            }
            return Clutter.EVENT_PROPAGATE;
        });
    }

    /* Everything the window's geometry needs, recomputed when the screen changes:
     * the icon's size, and from it the pitch, the gap, the header and the corner. */
    _geometry() {
        const monitor = Main.layoutManager.primaryMonitor;
        const width = monitor.width;
        const windowWidth = Math.round(width * WINDOW_OF_SCREEN);
        const icon = Math.round(windowWidth * ICON_OF_WINDOW);
        const pad = Math.round(icon * GAP_OF_ICON / 2);
        /* The cell is what the grid actually lays out: seven of them plus the
         * window's padding is the window's width, and the pitch the reference
         * gives (1.83 icons) is what that cell comes to. Laying out at the pitch
         * and spacing by the gap as well would count the gap twice. */
        const cell = Math.floor((windowWidth - 2 * pad) / COLUMNS);
        return {
            icon,
            pad,
            cell,
            windowWidth,
            windowHeight: Math.round(windowWidth / WINDOW_ASPECT),
            pitch: Math.round(icon * PITCH_OF_ICON),
            gap: Math.round(icon * GAP_OF_ICON),
            header: Math.round(icon * HEADER_OF_ICON),
            corner: Math.round(icon * CORNER_OF_ICON),
        };
    }

    /* The window's box, as min and max: an actor's width and height are
     * read-only in Clutter, and a style that says `width` is not a property St
     * applies. Two runs drew nothing and this is the second suspect. */
    _windowStyle(g) {
        return `border-radius: ${g.corner}px; ` +
            `min-width: ${g.windowWidth}px; max-width: ${g.windowWidth}px; ` +
            `min-height: ${g.windowHeight}px; max-height: ${g.windowHeight}px; ` +
            `padding: ${g.pad}px;`;
    }

    _build() {
        this._geometryNow = this._geometry();
        const g = this._geometryNow;

        this._window = new St.BoxLayout({
            style_class: 'zient-appsview-window',
            vertical: true,
            reactive: true,
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._window.set_style(this._windowStyle(g));
        this.add_child(this._window);

        /* The row at the top is a search field, not a title: a glyph, then a
         * rounded chip holding the active category, then the cursor where you
         * type, then a "..." menu at the right. Measured in docs/apps-view-spec.md
         * - chip 0.49 of an icon tall and 0.98 in from the window's edge. */
        const header = new St.BoxLayout({
            vertical: false,
            x_expand: true,
            height: g.header,
            style: 'spacing: 8px;',
        });

        const bar = new St.BoxLayout({
            vertical: false,
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
            style: `spacing: 8px; padding: 0 10px; ` +
                `height: ${Math.round(g.icon * 0.49) + 12}px; ` +
                `border-radius: ${Math.round(g.icon * 0.245) + 6}px;`,
            style_class: 'zient-appsview-searchbar',
        });

        bar.add_child(new St.Icon({
            icon_name: 'system-search-symbolic',
            icon_size: Math.round(g.icon * 0.36),
            y_align: Clutter.ActorAlign.CENTER,
            style: 'color: rgba(255,255,255,0.55);',
        }));

        /* The chip is the category filter: clicking it moves to the next
         * category, which is the one part of the reference's header we can act
         * on before its own popover exists. */
        this._chipButton = new St.Button({
            style_class: 'zient-appsview-chip',
            y_align: Clutter.ActorAlign.CENTER,
            can_focus: false,
        });
        this._title = new St.Label({
            style_class: 'zient-appsview-header-title',
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._chipButton.set_child(this._title);
        this._chipButton.connect('clicked', () => this.nextCategory());
        bar.add_child(this._chipButton);

        this._entry = new St.Entry({
            style_class: 'zient-appsview-entry',
            can_focus: true,
            hint_text: _('Search'),
            x_expand: true,
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._entry.clutter_text.connect('text-changed', () => {
            this._filter = this._entry.get_text().trim().toLowerCase();
            this._fill();
        });
        bar.add_child(this._entry);
        header.add_child(bar);

        this._count = new St.Label({
            style_class: 'zient-appsview-header-count',
            y_align: Clutter.ActorAlign.CENTER,
        });
        header.add_child(this._count);
        this._window.add_child(header);

        this._grid = new St.BoxLayout({
            vertical: true,
            x_expand: true,
            y_expand: true,
            style: `spacing: ${g.gap}px; padding-top: ${Math.round(g.gap / 2)}px;`,
        });
        this._window.add_child(this._grid);

        this._apps = [];
        this._items = [];
    }

    /* The shell's own app list, which is what the grid was built from: every
     * installed application that should show, in the order the shell sorts it. */
    _loadApps() {
        const appSystem = Shell.AppSystem.get_default();
        const all = typeof appSystem.get_installed === 'function'
            ? appSystem.get_installed()
            : appSystem.get_all();
        this._apps = all
            .filter(app => {
                try {
                    return app.should_show();
                } catch (error) {
                    return false;
                }
            })
            .sort((a, b) => a.get_name().localeCompare(b.get_name()));
    }

    _categoryOf(app) {
        try {
            const categories = app.get_app_info().get_categories() ?? '';
            const first = categories.split(';').filter(Boolean)[0];
            if (!first)
                return 'Applications';
            return CATEGORY_NAMES[first] ?? first;
        } catch (error) {
            return 'Applications';
        }
    }

    _categories() {
        const names = new Set();
        for (const app of this._apps)
            names.add(this._categoryOf(app));
        return ['All Applications', ...[...names].sort()];
    }

    _visibleApps() {
        return this._apps.filter(app => {
            if (this._category && this._category !== 'All Applications' &&
                this._categoryOf(app) !== this._category)
                return false;
            if (!this._filter)
                return true;
            return app.get_name().toLowerCase().includes(this._filter);
        });
    }

    _fill() {
        const g = this._geometryNow;
        this._grid.destroy_all_children();
        this._items = [];

        const apps = this._visibleApps();
        this._title.text = this._category ?? 'All Applications';
        this._count.text = `${apps.length}`;

        let row = null;
        apps.forEach((app, index) => {
            if (index % COLUMNS === 0) {
                row = new St.BoxLayout({
                    vertical: false,
                    x_expand: true,
                    style: 'spacing: 0px;',
                });
                this._grid.add_child(row);
            }
            row.add_child(this._item(app, g));
        });
    }

    _item(app, g) {
        /* The cell's width is a style rather than the actor's `width`, which is
         * read-only on a Clutter actor: min and max together pin it. */
        const button = new St.Button({
            style_class: 'zient-appsview-item',
            can_focus: true,
            style: `border-radius: ${Math.round(g.icon * 0.22)}px; padding: 4px 0; ` +
                `min-width: ${g.cell}px; max-width: ${g.cell}px;`,
        });
        const box = new St.BoxLayout({vertical: true, style: `spacing: 4px;`});
        const icon = new St.Icon({
            gicon: app.get_icon(),
            icon_size: g.icon,
            x_align: Clutter.ActorAlign.CENTER,
        });
        /* One line, and as wide as the cell: the reference lets a name use the
         * icon's width before anything is cut, and the cell is 1.83 icons. */
        const label = new St.Label({
            text: app.get_name(),
            style_class: 'zient-appsview-label',
            x_align: Clutter.ActorAlign.CENTER,
            style: `min-width: ${g.cell - 8}px; max-width: ${g.cell - 8}px;`,
        });
        label.clutter_text.set_ellipsize(Pango.EllipsizeMode.END);
        box.add_child(icon);
        box.add_child(label);
        button.set_child(box);
        button.connect('clicked', () => {
            this.close();
            try {
                app.open_new_window(-1);
            } catch (error) {
                log(`zient-appsview: could not open ${app.get_id()}: ${error}`);
            }
        });
        this._items.push(button);
        return button;
    }

    /* The header cycles the categories, which is the one part of the reference's
     * header we can act on today: its own category picker is a popover we have
     * not drawn. */
    nextCategory() {
        const names = this._categories();
        const at = names.indexOf(this._category ?? 'All Applications');
        this._category = names[(at + 1) % names.length];
        this._fill();
    }

    toggle() {
        this._open ? this.close() : this.show();
    }

    show() {
        if (this._open)
            return;
        this._open = true;
        this._geometryNow = this._geometry();
        this._window.set_style(this._windowStyle(this._geometryNow));
        this._loadApps();
        this._category = null;
        this._entry.set_text('');
        this._filter = '';
        this._fill();
        /* The screen's size, explicitly. An actor added to the shell's uiGroup is
         * not laid out by anything, so x_expand alone leaves it zero-sized and
         * the window inside it invisible: run 237's launcher click changed 0.6%
         * of the screen because there was nothing to draw. */
        const monitor = Main.layoutManager.primaryMonitor;
        this.set_position(monitor.x, monitor.y);
        this.set_size(monitor.width, monitor.height);
        this.visible = true;
        log(`zient-appsview: opened ${this._geometryNow.windowWidth}x` +
            `${this._geometryNow.windowHeight} at ${monitor.width}x${monitor.height}, ` +
            `${this._apps.length} apps, ${this._items.length} items, ` +
            `visible=${this.visible} size=${this.width}x${this.height}`);
        this.grab_key_focus();
        this._entry.grab_key_focus();
    }

    close() {
        if (!this._open)
            return;
        this._open = false;
        this.visible = false;
    }
});

export default class ZientAppsViewExtension extends Extension {
    enable() {
        this._view = new AppsView();
        Main.layoutManager.uiGroup.add_child(this._view);
        this._id = Main.layoutManager.connect('monitors-changed', () => {
            if (this._view?._open) {
                this._view.close();
                this._view.show();
            }
        });
    }

    disable() {
        if (this._id) {
            Main.layoutManager.disconnect(this._id);
            this._id = 0;
        }
        this._view?.destroy();
        this._view = null;
    }

    /* What the dock's launcher calls. Kept a method rather than an import so the
     * dock does not depend on this extension's internals. */
    toggle() {
        this._view?.toggle();
    }

    close() {
        this._view?.close();
    }
}
