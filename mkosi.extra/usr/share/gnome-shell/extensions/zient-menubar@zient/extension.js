/* The menu bar: what the top of the screen shows.
 *
 * macOS puts the active application's name and its menus at the left, and the
 * clock and the status items at the right. GNOME puts a workspace pill at the
 * left and the clock in the middle, which is the first thing anyone notices
 * when they are told this desktop should feel like a Mac.
 *
 * So this extension does two things and adds no new furniture: it hides the
 * workspace pill and puts the application's name in that corner with a menu,
 * and it moves the clock to the right of the bar, in front of the status
 * items. Everything it touches is put back when it is disabled, including the
 * position the clock came from.
 *
 * The menus after File are the application's own. A GTK 4 window publishes its
 * actions over D-Bus (org.gtk.Actions), so the bar asks what the focused window
 * actually has and offers that: Edit from the standard text actions, View from
 * the view actions our applications publish. An application that publishes
 * neither gets neither menu, because a menu item that does nothing is worse
 * than a menu that is not there.
 */

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const ROLE = 'zient-appmenu';

/* The standard actions every GTK 4 text widget publishes on its window. */
const EDIT_ACTIONS = [
    ['Undo', 'text.undo'],
    ['Redo', 'text.redo'],
    ['Cut', 'clipboard.cut'],
    ['Copy', 'clipboard.copy'],
    ['Paste', 'clipboard.paste'],
    ['Select All', 'selection.select-all'],
];

/* The view actions our own windows publish, so View is their commands. */
const VIEW_ACTIONS = [
    ['All apps', 'view-all'],
    ['Installed', 'view-installed'],
    ['Updates', 'view-updates'],
    ['Search', 'focus-search'],
];


export default class ZientMenubarExtension extends Extension {
    enable() {
        this._tracker = Shell.WindowTracker.get_default();
        this._app = null;
        this._focusId = 0;

        Main.panel.add_style_class_name('zient-menubar');
        /* The material, inline. The stylesheet has asked for a transparent bar
         * since 12:15 and run 238's frame is still an opaque black slab: the
         * shell theme's own rule for #panel outranks an extension's stylesheet,
         * exactly as it did for the buttons. An actor's own style is the one
         * thing a theme cannot outrank. */
        this._panelStyle = Main.panel.get_style();
        /* And the height, for the same reason. The stylesheet has asked for
         * 24px since it was written and the extension's stylesheet was never
         * loaded, so the bar has been the shell theme's 40px all along: rows 0
         * to 39 of run 321's frame average 34 in brightness and row 40 jumps to
         * 64, which is the wallpaper. Apple's menu bar is 24 pt, and this frame
         * is 1x, so 24px. */
        Main.panel.set_style('background-color: transparent; box-shadow: none; border: none; ' +
            'height: 24px; ' +
            (this._panelStyle ? this._panelStyle : ''));
        /* What the bar is actually made of, said out loud.
         *
         * Run 252's frames show a solid black bar over MacTahoe's photograph,
         * and three things could be painting it: the shell theme's own #panel
         * rule, this inline style, or Blur my Shell's panel effect landing as a
         * dark wash. The frame cannot tell them apart and neither can a guess,
         * so the next journal will: the style this extension set, whether Blur
         * my Shell is active, and the blur's own panel settings. */
        try {
            const blur = Main.extensionManager.lookup('blur-my-shell@aunetx');
            log(`zient-menubar: panel style is "${Main.panel.get_style()}", ` +
                `blur-my-shell ${blur ? blur.state : 'not loaded'}`);
            const settings = blur && blur.stateObj && blur.stateObj._settings;
            if (settings)
                log(`zient-menubar: blur panel blur=${settings.get_boolean('panel.blur')} ` +
                    `brightness=${settings.get_double('panel.brightness')} ` +
                    `sigma=${settings.get_int('panel.sigma')}`);
        } catch (error) {
            log(`zient-menubar: could not read the bar's material: ${error}`);
        }
        this._hideWorkspacePill();
        this._moveClockRight();
        this._addStatusCluster();
        this._removeGnomeIndicators();
        this._addAppMenu();
        this._addApplicationMenus();
        this._addMark();
        this._orderRightBox();
        this._orderLeftBox();

        this._focusId = this._tracker.connect('notify::focus-app', () => this._sync());
        this._sync();
    }

    disable() {
        if (this._focusId) {
            this._tracker.disconnect(this._focusId);
            this._focusId = 0;
        }

        for (const menu of this._menus ?? [])
            menu.button.destroy();
        this._menus = null;

        this._controlItem = null;
        this._loggedGeometry = false;

        for (const item of this._cluster ?? [])
            item.destroy();
        this._cluster = null;

        const indicators = Main.panel.statusArea.quickSettings?._indicators ?? null;
        for (const [indicator, index] of this._removedIndicators ?? [])
            indicators?.insert_child_at_index(indicator, index);
        this._removedIndicators = null;

        this._mark?.destroy();
        this._mark = null;

        this._appMenu?.destroy();
        this._appMenu = null;
        this._appLabel = null;
        this._newWindowItem = null;
        this._quitItem = null;

        this._restoreClock();
        this._restoreWorkspacePill();

        Main.panel.remove_style_class_name('zient-menubar');
        if (this._panelStyle !== undefined)
            Main.panel.set_style(this._panelStyle);
        this._tracker = null;
        this._app = null;
    }

    /* The pill with the workspace dots in it is the activities button, and on
     * some versions the workspace indicator is its own item. Both are found by
     * role rather than assumed, and each one hidden is remembered so it can be
     * shown again. macOS has nothing in that corner; the hot corner still opens
     * the overview. */
    _hideWorkspacePill() {
        this._hidden = [];
        for (const [role, item] of Object.entries(Main.panel.statusArea ?? {})) {
            const name = role.toLowerCase();
            if (role !== 'activities' && !name.includes('workspace'))
                continue;
            if (item?.visible) {
                item.hide();
                this._hidden.push(item);
            }
        }
    }

    _restoreWorkspacePill() {
        for (const item of this._hidden ?? [])
            item.show();
        this._hidden = [];
    }

    _moveClockRight() {
        const dateMenu = Main.panel.statusArea.dateMenu ?? null;
        const container = dateMenu?.container ?? null;
        if (!container)
            return;

        this._dateMenu = dateMenu;
        this._dateParent = container.get_parent();
        this._dateIndex = this._dateParent
            ? this._dateParent.get_children().indexOf(container)
            : -1;

        this._dateParent?.remove_child(container);
        // The end, not the front: the quick settings pill is the control
        // centre, and macOS puts the clock to its right, with search and the
        // notification list beyond it.
        Main.panel._rightBox.add_child(container);
    }

    _restoreClock() {
        const container = this._dateMenu?.container ?? null;
        if (!container)
            return;

        Main.panel._rightBox.remove_child(container);
        if (this._dateParent)
            this._dateParent.insert_child_at_index(container, Math.max(0, this._dateIndex));

        this._dateMenu = null;
        this._dateParent = null;
    }



    /* The right side of the bar, in the reference's order: the input source,
     * the volume, the network, the battery when the machine has one, and the
     * control centre. GNOME 50 keeps all of that inside one pill with a menu,
     * which is why run 159's frame showed a dot, a crossed-out wireless glyph
     * and a triangle where a Mac shows five items.
     *
     * Each item is a plain button carrying a symbolic glyph from our own icon
     * theme, and each one opens the shell's quick settings rather than a menu
     * of our own: the state behind them stays the shell's, and nothing here
     * copies a switch that already exists. */
    _addStatusCluster() {
        this._cluster = [];

        /* The reference's set, measured on the Golden Gate capture: battery
         * when the machine has one, then the network, then the control centre,
         * then the clock. There is no volume item on a Mac - it lives inside
         * Control Centre - and no input source unless more than one layout is
         * enabled. Both were here and both are gone. */
        if (this._hasBattery())
            this._cluster.push(this._statusItem('zient-battery', 'battery-symbolic', () => this._openQuickSettings()));

        this._cluster.push(this._statusItem('zient-wifi', 'network-wireless-symbolic', () => this._openQuickSettings()));

        this._controlItem = this._statusItem('zient-control', 'io.zient.ControlCentre-symbolic', () => this._openQuickSettings());
        this._cluster.push(this._controlItem);

        /* Where the control centre ended up. A still frame of the desktop
         * proves the bar draws; only a frame of an open menu proves the button
         * opens one, and a menu that never opened looks exactly like a menu
         * nobody clicked. The capture reads this line from the journal and
         * clicks the button itself. */
        this._controlItem.connect('notify::allocation', () => {
            if (this._loggedGeometry || !this._controlItem.mapped)
                return;
            this._loggedGeometry = true;
            const [x, y] = this._controlItem.get_transformed_position();
            /* The centre, not the corner: a panel button's top edge is the top
             * of the screen, and a click on y=0 lands on the screen's edge. */
            const centreX = Math.round(x + this._controlItem.width / 2);
            const centreY = Math.round(y + this._controlItem.height / 2);
            log(`zient-menubar: control-centre at ${centreX},${centreY} ` +
                `size ${this._controlItem.width}x${this._controlItem.height}`);
        });
    }

    /* A glyph when the content is an icon name, text when it is a name like
     * "EN". Both are drawn on the bar itself, with no pill behind them, and the
     * press is ours: an item with an empty menu of its own would open a blank
     * box, so the menu is not created at all. */
    _statusItem(role, content, onPress) {
        const button = new PanelMenu.Button(0.0, role, true);
        button.add_style_class_name('zient-menubar-status');
        button.set_style('background-color: transparent; border: none; box-shadow: none;');

        if (content.includes('-symbolic'))
            button.add_child(new St.Icon({
                icon_name: content,
                style_class: 'zient-menubar-status-icon',
                icon_size: 16,
            }));
        else
            button.add_child(new St.Label({
                text: content,
                style_class: 'zient-menubar-status-label',
                y_align: Clutter.ActorAlign.CENTER,
            }));

        button.connect('button-press-event', () => {
            onPress();
            return Clutter.EVENT_STOP;
        });
        Main.panel.addToStatusArea(role, button, 0, 'right');
        return button;
    }



    /* A battery item only where there is a battery. A desktop has none, and an
     * empty battery outline on a machine that cannot have one is a lie. */
    _hasBattery() {
        for (const name of ['BAT0', 'BAT1', 'BAT2']) {
            if (GLib.file_test(`/sys/class/power_supply/${name}`, GLib.FileTest.EXISTS))
                return true;
        }
        return false;
    }

    _openQuickSettings() {
        const quickSettings = Main.panel.statusArea.quickSettings ?? null;
        if (quickSettings?.menu)
            quickSettings.menu.toggle();
    }

    /* GNOME's own three icons - do not disturb, volume and the power/battery
     * indicator - are separate actors inside the quick settings button, and run
     * 160's frame showed them beside ours: the volume and the network twice, in
     * two different shapes. Hiding the whole pill would be the wrong fix - it
     * leaves a button nobody can see opening a menu nobody can check - so the
     * three are taken out of the bar by the names the shell gives them and put
     * back when this is disabled. The quick settings menu is untouched: it is
     * what our control centre opens, and it is still GNOME's own menu rather
     * than a copy of ours. */
    _removeGnomeIndicators() {
        const quickSettings = Main.panel.statusArea.quickSettings ?? null;
        const indicators = quickSettings?._indicators ?? null;
        if (!indicators)
            return;

        this._removedIndicators = [];
        for (const name of ['_doNotDisturb', '_volumeOutput', '_system']) {
            const indicator = quickSettings[name] ?? null;
            if (!indicator || indicator.get_parent() !== indicators)
                continue;

            const index = indicators.get_children().indexOf(indicator);
            indicators.remove_child(indicator);
            this._removedIndicators.push([indicator, index]);
            log(`zient-menubar: took GNOME's ${name} indicator off the bar`);
        }
    }

    /* The order the bar reads in, left to right, set once as one list: the
     * quick settings pill stays where GNOME put it, then our cluster, then the
     * clock, then search. addToStatusArea inserts at an index, so an order that
     * matters is written here rather than depended on from each insert. */
    _orderRightBox() {
        const box = Main.panel._rightBox;
        if (!box)
            return;

        const order = [
            Main.panel.statusArea.quickSettings?.container,
            ...(this._cluster ?? []).map(item => item.container),
            this._dateMenu?.container,
        ].filter(child => child && child.get_parent() === box);

        order.forEach((child, index) => box.set_child_at_index(child, index));
    }

    /* The mark at the far left, where a Mac has the Apple menu. Our Z at the
     * reference's size and position - 12.5 by 15 points with its left edge 21
     * from the screen's edge, measured on the Sonoma capture - and the same
     * menu in the same order with our names: About This Computer, System
     * Settings, Sleep, Restart, Shut Down.
     *
     * The icon is drawn at 24 and reads as 15: the SVG's own artwork fills ten
     * of its sixteen units, so the box has to be larger than the mark for the
     * mark to come out at the reference's height. */
    _addMark() {
        this._mark = new PanelMenu.Button(0.0, _('Zient'), false);
        this._mark.add_style_class_name('zient-mark');
        // The insets are inline for the same reason the fill is: the theme's
        // .panel-button rule outranks this extension's stylesheet, and run 233's
        // frame put the mark at 17 from the screen's edge when the stylesheet
        // asked for 21.
        this._mark.set_style('background-color: transparent; border: none; box-shadow: none; ' +
            // Run 236 measured the ink 12 wide at 21 - the width and the inset
            // right - but 44 from the mark to the application's name where the
            // reference has 22. The panel's own spacing is 8 and the bearings are
            // about 2, so the margin carries the rest: 0 rather than 12.
            'margin-left: 3px; margin-right: 0; padding: 0; min-width: 0;');

        const path = '/usr/share/pixmaps/zient-mark.svg';
        const icon = new St.Icon({
            style_class: 'zient-mark-icon',
            // 24, not 15: the artwork's ink fills ten of the pixmap's sixteen
            // units, so a 24 box draws ink at 15. Run 234 measured a 9 x 9 mark
            // after this said 15, which is the box being read as the ink.
            icon_size: 24,
        });
        if (GLib.file_test(path, GLib.FileTest.EXISTS))
            icon.gicon = Gio.FileIcon.new(Gio.File.new_for_path(path));
        else
            icon.icon_name = 'io.zient.Launchpad';
        /* The reference's mark is 12 wide by 15 tall and the artwork's ink is
         * square, so it is squeezed across and not down. Squeezing the actor
         * rather than redrawing the letter keeps the mark the same Z as the
         * application icon, which tests/test_mark_surfaces.py pins. */
        icon.set_pivot_point(0.5, 0.5);
        icon.set_scale(0.8, 1.0);
        this._mark.add_child(icon);

        this._mark.menu.addAction(_('About This Computer'),
            () => this._run(['gnome-control-center', 'info-overview']));
        this._mark.menu.addAction(_('System Settings'),
            () => this._run(['gnome-control-center']));
        this._mark.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._mark.menu.addAction(_('Sleep'), () => this._run(['systemctl', 'suspend']));
        this._mark.menu.addAction(_('Restart'),
            () => this._run(['gnome-session-quit', '--reboot', '--no-prompt']));
        this._mark.menu.addAction(_('Shut Down'),
            () => this._run(['gnome-session-quit', '--power-off', '--no-prompt']));

        Main.panel.addToStatusArea('zient-mark', this._mark, 0, 'left');
    }

    /* A command from a menu item. A failure is logged with the command that
     * failed, because a menu item that does nothing and says nothing is the
     * same fault as an extension that does not load. */
    _run(argv) {
        try {
            Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_SILENCE |
                                     Gio.SubprocessFlags.STDERR_SILENCE);
        } catch (error) {
            logError(error, `zient-menubar: could not run ${argv.join(' ')}`);
        }
    }

    /* The left side reads mark, application name, then the application's own
     * menus, whatever order they were inserted in. */
    _orderLeftBox() {
        const box = Main.panel._leftBox;
        if (!box)
            return;

        const order = [
            this._mark?.container,
            this._appMenu?.container,
            ...(this._menus ?? []).map(menu => menu.button.container),
        ].filter(child => child && child.get_parent() === box);

        order.forEach((child, index) => box.set_child_at_index(child, index));
    }

    _addAppMenu() {
        this._appMenu = new PanelMenu.Button(0.0, _('Application menu'), false);
        this._appMenu.add_style_class_name('zient-appmenu');
        // The fill is removed inline as well as in the stylesheet. The theme's
        // rule for .panel-button won against the extension's stylesheet in run
        // 51 - the name still sat in a grey pill - and an actor's own style is
        // the one thing a theme cannot outrank.
        // min-width as well as padding: run 234's app-menu button measured 74
        // wide around a 27-wide name, so the theme's minimum was setting its
        // size and no amount of padding on our side could have narrowed it.
        this._appMenu.set_style('background-color: transparent; border: none; box-shadow: none; ' +
            'padding: 0; margin: 0; min-width: 0;');

        const box = new St.BoxLayout({style_class: 'zient-appmenu-box'});
        this._appLabel = new St.Label({
            text: '',
            style_class: 'zient-appmenu-name',
            y_align: Clutter.ActorAlign.CENTER,
        });
        // 12px is the size whose cap height is the reference's 10.5 on a 24px
        // bar with this font; the bold face is the reference's too.
        this._appLabel.set_style('font-size: 12px; font-weight: 700;');
        box.add_child(this._appLabel);
        this._appMenu.add_child(box);

        this._newWindowItem = this._appMenu.menu.addAction(_('New Window'), () => {
            if (this._app)
                this._app.open_new_window(-1);
        });
        this._quitItem = this._appMenu.menu.addAction(_('Quit'), () => {
            if (this._app)
                this._app.request_quit();
        });

        Main.panel.addToStatusArea(ROLE, this._appMenu, 0, 'left');

        /* Where the application menu ended up, for the same reason the control
         * centre logs its own: a still frame of the desktop proves the bar
         * draws, and only a frame of an open menu proves the button opens one.
         * The capture reads this line from the journal and clicks the button
         * itself, because the guest cannot move a Wayland pointer. */
        this._appMenu.connect('notify::allocation', () => {
            if (this._loggedMenuGeometry || !this._appMenu.mapped)
                return;
            this._loggedMenuGeometry = true;
            const [x, y] = this._appMenu.get_transformed_position();
            const centreX = Math.round(x + this._appMenu.width / 2);
            const centreY = Math.round(y + this._appMenu.height / 2);
            log(`zient-menubar: app-menu at ${centreX},${centreY} ` +
                `size ${this._appMenu.width}x${this._appMenu.height}`);
        });
    }

    /* The bar's menus, beside the application's name.
     *
     * Only the commands that do something are here. macOS shows File, Edit,
     * View, Window and Help because every Mac application exports its own menu
     * tree over D-Bus; ours do not, and a menu item that does nothing is worse
     * than a menu that is not there. So File and Window hold the commands the
     * shell can perform on any window, and Edit and View are absent until the
     * applications publish menus the shell can read.
     */
    _addApplicationMenus() {
        this._menus = [
            this._addMenu(_('File'), [
                [_('New Window'), () => this._app?.open_new_window(-1)],
                [_('Close Window'), () => this._window()?.delete(global.get_current_time())],
            ], 1),
            this._addMenu(_('Window'), [
                [_('Minimize'), () => this._window()?.minimize()],
                [_('Zoom'), () => this._toggleMaximize()],
                [_('Full Screen'), () => this._toggleFullscreen()],
            ], 4),
        ];
        this._addActionMenus();
    }

    /* Where the focused window's actions live, or null when the application
     * does not name itself the way GTK names it on the bus. */
    _actionTarget() {
        const appId = this._app?.get_id?.() ?? null;
        if (!appId)
            return null;
        const name = appId.replace(/\.desktop$/, '');
        return {name, path: '/' + name.replace(/\./g, '/') + '/window/1'};
    }

    _describeActions(target, callback) {
        Gio.DBus.session.call(target.name, target.path, 'org.gtk.Actions', 'DescribeAll',
            null, new GLib.VariantType('(asa{sv})'), Gio.DBusCallFlags.NONE, 500, null,
            (connection, result) => {
                try {
                    const [names] = connection.call_finish(result).deepUnpack();
                    callback(names ?? []);
                } catch (error) {
                    // No actions exported: no Edit and no View, which is the
                    // honest answer rather than two menus of dead items.
                    callback([]);
                }
            });
    }

    _activate(target, action) {
        Gio.DBus.session.call(target.name, target.path, 'org.gtk.Actions', 'Activate',
            new GLib.Variant('(sava{sv})', [action, [], {}]), null,
            Gio.DBusCallFlags.NONE, 500, null, null);
    }

    _addActionMenus() {
        const target = this._actionTarget();
        if (!target)
            return;
        const app = this._app;
        this._describeActions(target, names => {
            // The focus may have moved while the answer was in flight.
            if (this._app !== app || !this._menus)
                return;
            const offered = wanted => wanted.filter(([, action]) => names.includes(action));
            const edit = offered(EDIT_ACTIONS);
            const view = offered(VIEW_ACTIONS);
            if (edit.length) {
                this._menus.push(this._addMenu(_('Edit'), edit.map(([label, action]) =>
                    [_(label), () => this._activate(target, action)]), 2));
            }
            if (view.length) {
                this._menus.push(this._addMenu(_('View'), view.map(([label, action]) =>
                    [_(label), () => this._activate(target, action)]), 3));
            }
        });
    }

    _addMenu(name, entries, position) {
        const button = new PanelMenu.Button(0.0, name, false);
        button.add_style_class_name('zient-appmenu');
        button.add_style_class_name('zient-bar-menu');
        // The same inline clearing as the application's name: the theme's
        // .panel-button fill wins against a stylesheet rule. The padding is here
        // for the same reason - 11 each side is the reference's 22 between two
        // titles, and the stylesheet's rule for it named a class this button
        // never had, so the gaps measured 32 and 27 instead.
        button.set_style('background-color: transparent; border: none; box-shadow: none; ' +
            // 6, not 8: run 236 measured 26 and 27 between titles with 8, and
            // the panel's own spacing is 8 with about 2 of bearings, so 6 each
            // side is the reference's 22.
            'padding: 0 6px; margin: 0; min-width: 0;');

        const label = new St.Label({
            text: name,
            y_align: Clutter.ActorAlign.CENTER,
            style_class: 'zient-bar-menu-name',
        });
        // Regular weight: the reference's menus are 13-point regular and only
        // the application's own name carries the bold face. Ours inherited the
        // theme's semibold and every title read heavy.
        label.set_style('font-size: 12px; font-weight: 400;');
        button.add_child(label);

        const items = entries.map(([text, handler]) => button.menu.addAction(text, handler));
        Main.panel.addToStatusArea(`zient-menu-${name}`, button, position, 'left');
        return {button, items};
    }

    _window() {
        return this._tracker?.focus_window ?? null;
    }

    /* The name the bar shows for the focused application.
     *
     * Shell.App.get_name() is the desktop entry's Name, but only when the shell
     * matched the window to an installed entry. A toolkit that reports an
     * application id with no matching file leaves a window-backed app whose
     * name is that id, and the raw id in the bar - io.calamares.calamares - is
     * that fallback showing. So when the name is the id, resolve the entry the
     * way the desktop does: by the application id, then by StartupWMClass, then
     * by the executable. Every third-party window goes through this, not one.
     */
    _displayName() {
        const app = this._app;
        if (!app)
            return _('Zient');

        const name = app.get_name();
        const id = app.get_id() ?? '';
        if (name && name !== id && name !== `${id}.desktop`)
            return name;

        const window = this._window();
        const entry = this._desktopEntry(window, id);
        if (entry)
            return entry.get_name();

        // Nothing matched: say so, with the ids involved, because a build log
        // is the only place anyone will see this before a person does.
        console.warn(`zient-menubar: no desktop entry for ` +
                     `app id "${id}" or class "${window?.get_wm_class() ?? ''}"`);
        return name || id || _('Zient');
    }

    _desktopEntry(window, id) {
        const candidates = [];
        if (id)
            candidates.push(id);
        const applicationId = window?.get_gtk_application_id?.();
        if (applicationId)
            candidates.push(applicationId);
        // The window's own class is the application id a Wayland client
        // reports, and it is the only one of the three that is always there:
        // get_gtk_application_id() is set from an X11 property GTK never sends
        // on Wayland, and a window-backed app has no id at all. Without this
        // the entry was never looked up, and the bar showed
        // "io.zient.Settings" over a window whose entry says "Settings".
        const windowClass = window?.get_wm_class?.();
        if (windowClass && !candidates.includes(windowClass))
            candidates.push(windowClass);
        for (const candidate of candidates) {
            const info = Gio.DesktopAppInfo.new(`${candidate}.desktop`);
            if (info)
                return info;
        }

        // StartupWMClass is the entry's own statement of the class its toolkit
        // reports, which is how an entry named one thing serves a window that
        // calls itself another.
        const wmClass = window?.get_wm_class?.()?.toLowerCase() ?? '';
        if (!wmClass)
            return null;
        for (const info of Gio.AppInfo.get_all()) {
            if (!(info instanceof Gio.DesktopAppInfo))
                continue;
            if ((info.get_startup_wm_class() ?? '').toLowerCase() === wmClass)
                return info;
            if ((info.get_executable() ?? '').toLowerCase() === wmClass)
                return info;
        }
        return null;
    }

    _toggleMaximize() {
        const window = this._window();
        if (!window)
            return;
        if (window.get_maximized())
            window.unmaximize(Meta.MaximizeFlags.BOTH);
        else
            window.maximize(Meta.MaximizeFlags.BOTH);
    }

    _toggleFullscreen() {
        const window = this._window();
        if (!window)
            return;
        if (window.is_fullscreen())
            window.unmake_fullscreen();
        else
            window.make_fullscreen();
    }

    /* The application the menu bar is about: the one whose window has focus, or
     * the desktop itself, which macOS calls Finder and we call Zient. */
    _sync() {
        this._app = this._tracker?.focus_app ?? null;

        const name = this._displayName();
        this._appLabel?.set_text(name);
        this._appMenu?.set_accessible_name(name);

        this._newWindowItem.sensitive = Boolean(this._app?.can_open_new_window());
        this._quitItem.sensitive = Boolean(this._app);

        // A menu with nothing to act on is disabled rather than hidden, so the
        // bar does not change width as windows come and go.
        const window = Boolean(this._window());
        for (const menu of this._menus ?? []) {
            for (const item of menu.items)
                item.sensitive = window || menu.button === this._menus[0]?.button;
        }
    }
}
