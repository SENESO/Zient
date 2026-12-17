/* The right-hand end of the bar.
 *
 * The reference's cluster, left to right, is Control Center, Wi-Fi, battery,
 * sound, Spotlight's magnifier, then the date and time. GNOME draws something
 * else there - a bell with a slash, a speaker and a power glyph - and MacTahoe's
 * shell theme restyles the panel without restyling those, so the cluster is
 * wiring rather than drawing: every glyph below is one the vendored MacTahoe
 * icon theme already carries by name, and this file only places them and
 * removes the two the reference does not have.
 *
 * The names are the theme's own, checked against the vendored tree rather than
 * assumed: status/symbolic carries switch-on/off, network-wireless, battery and
 * audio-volume-high; actions/symbolic carries the magnifier as
 * category-search-symbolic, because the theme has no system-search-symbolic and
 * asking for that name drew the shell's own icon instead (run 277's frame).
 *
 * Nothing here draws an icon. If a name is missing from the theme the icon
 * falls back to the stock symbolic and the frame shows a gap rather than a
 * shape of ours - which is the report the design asks for.
 */

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

/* Left to right, as the reference has them. `action` is null for the ones that
 * are only a state readout: the reference's Wi-Fi, battery and sound show the
 * state and open the control centre when clicked, which the first button does,
 * so they are readouts here and the centre is the door. */
const ITEMS = [
    {name: 'zient-control-centre', icon: 'io.zient.ControlCentre-symbolic', action: 'control-centre'},
    {name: 'zient-wifi', icon: 'network-wireless-symbolic', action: null},
    {name: 'zient-battery', icon: 'battery-symbolic', action: null},
    {name: 'zient-sound', icon: 'audio-volume-high-symbolic', action: null},
    {name: 'zient-spotlight', icon: 'category-search-symbolic', action: 'apps-view'},
];

export default class ZientStatusExtension extends Extension {
    enable() {
        try {
            this._enable();
        } catch (error) {
            logError(error, 'zient-status: could not build the cluster');
        }
    }

    _enable() {
        log('zient-status: building the cluster');
        this._buttons = [];
        this._hidden = [];

        this._theme = St.ThemeContext.get_for_stage(global.stage).get_theme();
        this._css = Gio.File.new_for_path(
            `${this.path}/stylesheet.css`);
        this._theme.load_stylesheet(this._css);

        /* The bell and the power glyph live in the quick settings button, and
         * the reference has neither. The whole cluster goes rather than being
         * covered: the control centre button below is the way in. */
        const quick = Main.panel.statusArea.quickSettings?.container ?? null;
        if (quick) {
            this._hidden.push({actor: quick, visible: quick.visible});
            quick.hide();
        }

        for (const item of [...ITEMS].reverse()) {
            const button = new St.Button({
                style_class: 'panel-button zient-status-item',
                can_focus: true,
                child: new St.Icon({icon_name: item.icon, icon_size: 18,
                    style_class: 'system-status-icon'}),
            });
            button.set_accessible_name(item.name);
            if (item.action)
                button.connect('clicked', () => this._act(item.action));
            /* A plain child of the right box, which is what drew in run 277.
             * addToStatusArea was the tidier call and it is the one that made
             * run 278 draw nothing at all: it expects a PanelMenu.Button with a
             * menu, and handing it a St.Button throws while the cluster is being
             * built, which takes all five out at once. The probe read the
             * extension's State as ERROR, which is this throw and nothing else. */
            /* Inserted at index 0 while walking the list backwards. Index 0 is
             * the leftmost slot, so each item lands in front of the one before
             * it and the walk order is reversed: the five end up reading Control
             * Center, Wi-Fi, battery, sound, Spotlight, with the clock - which
             * is never touched - to their right, where the reference has it.
             * Run 284's frame is why the clock is no longer moved: removing and
             * re-adding it put it at the left end of the box. */
            Main.panel._rightBox.insert_child_at_index(button, 0);
            this._buttons.push(button);

            /* Where each glyph is, said out loud, the way the dock says where
             * its launcher is: the capture clicks a position the extension
             * published rather than one read off a photograph. Reading it off
             * the frame got the control centre's click wrong in run 288 - the
             * rightmost ink was the magnifier, so the click opened the Apps view
             * instead of the panel. */
            /* Run 292 is why this listens to mapped as well as allocation: an
             * allocation lands before the button is mapped, the guard below
             * returned, and the capture logged "the guest gave no position" -
             * the publication never happened at all. */
            const report = () => {
                if (!button.mapped || !button.width)
                    return;
                const [x, y] = button.get_transformed_position();
                log(`zient-status: ${item.name} at ${Math.round(x + button.width / 2)},` +
                    `${Math.round(y + button.height / 2)}`);
            };
            button.connect('notify::allocation', report);
            button.connect('notify::mapped', report);
        }

        /* The clock is last in the reference, and run 277's frame showed it
         * first: our buttons landed to its right, so index 0 in the right box is
         * the far end rather than the near one. Rather than guess the box's
         * ordering twice, the date menu is moved to the end after the buttons go
         * in. Run 279's frame shows index -1 is the near end, not the far one:
         * the clock came out leftmost. The box counts from the right, so the
         * clock goes to index 0 and the five sit behind it in the order they
         * were inserted. */
        /* Run 292's frame settles where the clock actually lives: the bar read
         * "Thu Dec 17 4:20 AM" and then the five glyphs to its right, so the
         * clock is not in the right box at all - it is the right end of the
         * centre box, and the buttons went into the box beside it. Appending it
         * to the right box puts it past the five, which is where the reference
         * has it. (Run 277's attempt at index 0 put it at the near end, which is
         * why the clock is not moved again until a frame shows this working.) */
        /* Run 296 refused the move with "child->priv->parent == NULL", which is
         * the whole answer: the date menu's container still had a parent, and an
         * insert is not a reparent. Take it off whatever holds it first, then
         * add it - no index, the append is the point. */
        try {
            const clock = Main.panel.statusArea.dateMenu?.container ?? null;
            const holder = clock ? clock.get_parent() : null;
            if (clock && holder && holder !== Main.panel._rightBox)
                holder.remove_child(clock);
            if (clock && clock.get_parent() !== Main.panel._rightBox)
                Main.panel._rightBox.add_child(clock);
        } catch (error) {
            logError(error, 'zient-status: could not move the clock');
        }
        log('zient-status: the cluster is Control Center, Wi-Fi, battery, sound, Spotlight, clock');

        /* Run 301 settled everything a client can say about the first-run
         * wizard: 638x558, mapped, visible, realized, a surface with a buffer,
         * every child allocated, and eight frame-clock ticks - the compositor is
         * drawing it - while every photograph is byte-identical to the desktop.
         * On Wayland a client does not know where its window is, so the one
         * place that can say is here: each window actor's position, size and
         * workspace, against the active workspace and the monitor. A window on
         * another workspace or outside the output is a different fix from one
         * sitting in plain sight that nobody composites. */
        const reportWindows = () => {
            try {
                const workspace = global.workspace_manager.get_active_workspace_index();
                const monitor = Main.layoutManager.primaryMonitor;
                log(`zient-status: windows active-workspace=${workspace} ` +
                    `monitor=${monitor.x},${monitor.y} ` +
                    `${monitor.width}x${monitor.height}`);
                for (const actor of global.get_window_actors()) {
                    const window = actor.meta_window;
                    if (!window)
                        continue;
                    const frame = window.get_frame_rect();
                    const index = window.get_workspace()
                        ? window.get_workspace().index() : -1;
                    // The compositor's own view of the surface, not the
                    // client's: what kind of client made it, what kind of
                    // window it is, whether its actor is visible and at what
                    // opacity, and whether it is on every workspace. A window
                    // that renders itself and never reaches the framebuffer has
                    // to be wrong in one of these.
                    log(`zient-status: window ${window.get_wm_class() ?? '?'} ` +
                        `"${window.get_title() ?? ''}" at ${frame.x},${frame.y} ` +
                        `${frame.width}x${frame.height} workspace=${index} ` +
                        `monitor=${window.get_monitor()} ` +
                        `actor-visible=${actor.visible} opacity=${actor.opacity} ` +
                        `client=${window.get_client_type()} ` +
                        `type=${window.get_window_type()} ` +
                        `all-workspaces=${window.is_on_all_workspaces()} ` +
                        `minimised=${window.minimized}`);
                }
            } catch (error) {
                logError(error, 'zient-status: could not list the windows');
            }
            return false;
        };
        /* Run 306's journal ends five seconds after the shell starts - the
         * capture collects it early - so a single report eight seconds in never
         * reached it. It says the same thing every four seconds for half a
         * minute instead, and the first line that survives is enough. */
        let passes = 0;
        const repeatWindows = () => {
            reportWindows();
            passes += 1;
            return passes < 8;
        };
        /* GJS wants the priority first: two arguments threw "At least 3
         * arguments required" in run 313 and took the rest of _enable with it,
         * which is why no actor dump has ever printed. */
        GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 4, repeatWindows);
    }

    _act(action) {
        try {
            if (action === 'apps-view') {
                Gio.Subprocess.new(['zient-appsview'], Gio.SubprocessFlags.NONE);
                return;
            }
            /* The control centre is the shell's own quick settings menu, and
             * run 277's frame is what opening it without a source actor costs:
             * it landed in the screen's top-left corner instead of hanging under
             * the glyph that was clicked. The menu is told which actor it comes
             * from before it opens, so it anchors to our button the way it would
             * anchor to the bell it replaced. */
            const menu = Main.panel.statusArea.quickSettings?.menu ?? null;
            if (!menu)
                return;
            /* popupMenu.js sets sourceActor in its constructor and exposes no
             * setter: menu.setSourceActor(...) threw before open(), which is why
             * the click did nothing at all. The property is assigned instead. */
            menu.sourceActor = this._buttons[0];
            menu.focusActor = this._buttons[0];
            menu.open();
        } catch (error) {
            logError(error, 'zient-status: could not act');
        }
    }

    disable() {
        if (this._theme && this._css)
            this._theme.unload_stylesheet(this._css);
        for (const button of this._buttons ?? [])
            button.destroy();
        this._buttons = [];
        for (const entry of this._hidden ?? []) {
            if (entry.actor && entry.visible)
                entry.actor.show();
        }
        this._hidden = [];
    }
}
