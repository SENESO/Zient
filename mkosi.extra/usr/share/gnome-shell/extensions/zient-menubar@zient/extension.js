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
 * What it does not do: it does not read the application's own menus over
 * D-Bus. Those are the menus each toolkit exports (org.gtk.Menus), and an
 * application that exports nothing would show an empty bar section; the two
 * items here are the ones the shell can act on for any application.
 */

import Clutter from 'gi://Clutter';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

const ROLE = 'zient-appmenu';

export default class ZientMenubarExtension extends Extension {
    enable() {
        this._tracker = Shell.WindowTracker.get_default();
        this._app = null;
        this._focusId = 0;

        Main.panel.add_style_class_name('zient-menubar');
        this._hideWorkspacePill();
        this._moveClockRight();
        this._addAppMenu();

        this._focusId = this._tracker.connect('notify::focus-app', () => this._sync());
        this._sync();
    }

    disable() {
        if (this._focusId) {
            this._tracker.disconnect(this._focusId);
            this._focusId = 0;
        }

        this._appMenu?.destroy();
        this._appMenu = null;
        this._appLabel = null;
        this._newWindowItem = null;
        this._quitItem = null;

        this._restoreClock();
        this._restoreWorkspacePill();

        Main.panel.remove_style_class_name('zient-menubar');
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
        Main.panel._rightBox.insert_child_at_index(container, 0);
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

    _addAppMenu() {
        this._appMenu = new PanelMenu.Button(0.0, _('Application menu'), false);
        this._appMenu.add_style_class_name('zient-appmenu');
        // The fill is removed inline as well as in the stylesheet. The theme's
        // rule for .panel-button won against the extension's stylesheet in run
        // 51 - the name still sat in a grey pill - and an actor's own style is
        // the one thing a theme cannot outrank.
        this._appMenu.set_style('background-color: transparent; border: none; box-shadow: none;');

        const box = new St.BoxLayout({style_class: 'zient-appmenu-box'});
        this._appLabel = new St.Label({
            text: '',
            style_class: 'zient-appmenu-name',
            y_align: Clutter.ActorAlign.CENTER,
        });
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
    }

    /* The application the menu bar is about: the one whose window has focus, or
     * the desktop itself, which macOS calls Finder and we call Zient. */
    _sync() {
        this._app = this._tracker?.focus_app ?? null;

        const name = this._app ? this._app.get_name() : 'Zient';
        this._appLabel?.set_text(name);
        this._appMenu?.set_accessible_name(name);

        this._newWindowItem.sensitive = Boolean(this._app?.can_open_new_window());
        this._quitItem.sensitive = Boolean(this._app);
    }
}
