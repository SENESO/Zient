/* The dock: the strip along the bottom of the screen.
 *
 * Ubuntu Dock is a good dock that cannot be made to look like this one: it has
 * no magnification at all, and it does not mask other applications' icons into
 * squircles. So this is a dock of our own, with the numbers from
 * docs/macos-study.md 5.4: 48px icons, a 1.4x peak, a cosine falloff over three
 * neighbours, the icon under the pointer staying under the pointer while the
 * strip grows around it, and a launcher at the left end.
 *
 * It is the only dock. Ubuntu Dock used to stay enabled underneath, hidden at
 * startup through a dash-to-dock setting of its own, and run 101's frame showed the
 * result: two strips, one inside the other, because a fallback that depends on
 * another extension's key is a second dock whenever that key does not land. The
 * extension is not in enabled-extensions at all now.
 *
 * What it does not do yet, and the doc says so: dragging icons to reorder them,
 * window previews on hover, and multiple monitors (the strip lives on the
 * primary one).
 */

import cairo from 'gi://cairo';
import Clutter from 'gi://Clutter';
import Gdk from 'gi://Gdk';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {Extension, gettext as _} from 'resource:///org/gnome/shell/extensions/extension.js';

import {magnified, stripWidth} from './magnify.js';

/* 44, not 48: the icon art in the Golden Gate capture spans 88 pixels of the
 * 2816-wide 2x frame (y 1634..1721), which is 44 points. This was 48 from the
 * written study; the picture says 44. */
const BASE = 44;          /* icon size at rest, measured from the 2x reference */
const GAP = 8;            /* space between icons */
const PAD = 12;           /* the strip's own padding, horizontally */
/* 20, not 12: in the same capture the icon art ends 40 pixels above the bottom
 * of the 1762-tall frame, which is 20 points. Ours measured 11 in run 321's
 * frame. */
const BOTTOM = 20;        /* distance from the bottom edge of the screen */
const VPAD = 8;           /* the strip's padding above and below the icons */
const DOT = 9;            /* the room a running dot needs under an icon */
const DOT_SIZE = 4;       /* the dot itself */
/* The plate's shape, from tools/iconplate.py: a superellipse whose exponent
 * lands the corner at 26% of the canvas, which is the 27 corner measured off
 * Apple's own renderer. The dock draws this outline itself rather than trusting
 * each application's artwork to have it: the 01:19 guest frame has six tiles at
 * 48x48 with a filled fraction of 0.90 and the file manager's at 42x42 with
 * 0.961, its own artwork untouched, and one tile out of step is what stops a
 * dock reading as a dock. */
/* Measured off the artwork we ship, not solved from a published corner radius:
 * MacTahoe's own tiles fit |x/h|^n + |y/h|^n = 1 at n = 4.34 (terminal.svg)
 * and 4.28 (firefox.svg), rasterised at 512 and fitted on their alpha edges.
 * tools/iconplate.py carries the same number as MEASURED_EXPONENT, and a test
 * holds the two together so they cannot drift. */
/* Both numbers are measured off the MacTahoe set we ship, at 256 px, the same
 * way tools/iconplate.py measures them: the plate covers 0.875 of the tile with
 * a corner run of 22.8% of its side, which this exponent draws. They were 4.31
 * and full-bleed, and a full-bleed plate is 14% too large beside a MacTahoe
 * tile - the comparison frame that started this. */
const SQUIRCLE_EXPONENT = 5.0;
const PLATE_SIDE = 0.875;
const MASK_STEPS = 96;
/* ExtensionState.ENABLED. The enum is not exported from the extension module
 * this file imports - run 160's frame had no dock at all, because importing it
 * from there is a link error and the whole module fails to load - so the value
 * is named here instead. */
const EXTENSION_ENABLED = 1;
const DURATION = 180;     /* the study's magnification time */
const SHELL_SCHEMA = 'org.gnome.shell';

/* The icon theme, however this shell spells it.
 *
 * GNOME 50 does not have St.IconTheme.get_default: run 49727482500 logged
 * "zient-icons: no icon theme to audit with: TypeError: (intermediate
 * value).IconTheme.get_default is not a function" as the audit's first act. The
 * theme the shell itself draws with is St.Settings.get().icon_theme, so that is
 * tried first, the old spelling second, and whichever answered is named in the
 * log rather than assumed.
 */
function iconTheme() {
    try {
        const settings = St.Settings.get();
        if (settings && settings.icon_theme)
            return {theme: settings.icon_theme, how: 'St.Settings.get().icon_theme'};
    } catch (error) {
        /* fall through to the older spelling */
    }
    try {
        if (typeof St.IconTheme.get_default === 'function')
            return {theme: St.IconTheme.get_default(), how: 'St.IconTheme.get_default()'};
    } catch (error) {
        /* no theme by either spelling */
    }
    return {theme: null, how: 'none'};
}

/* lookup_icon's signature has moved as well, so both spellings are tried and a
 * miss is a null rather than an exception. */
function lookupIcon(theme, name, size) {
    if (!theme)
        return null;
    try {
        const found = theme.lookup_icon(name, size, 1, St.TextDirection.LTR, 0);
        if (found)
            return found;
    } catch (error) {
        /* the shorter signature may be the one this shell has */
    }
    try {
        const found = theme.lookup_icon(name, size, 1);
        if (found)
            return found;
    } catch (error) {
        /* no icon by either spelling */
    }
    return null;
}

/* The desktop entry behind a Shell.App, by whichever spelling this shell answers.
 *
 * Run 49745531680 read 258 icon names off the disk and then logged
 * "desktop=none icon=none resolved=no" on all 73 applications: app.app_info was
 * undefined for every one of them on GNOME 50, so the audit could see the theme
 * and still resolve nothing. The method spelling is tried first, the property
 * second, and Gio.DesktopAppInfo over the app's own id last - the same desktop
 * entry, without an API that moves. The dock's mask went through the same
 * property, and 19 tiles logged "no artwork found ... drawn unmasked" in that
 * run: one helper, both callers.
 */
function appInfo(app) {
    try {
        if (typeof app.get_app_info === 'function') {
            const info = app.get_app_info();
            if (info)
                return info;
        }
    } catch (error) {
        /* the property spelling may be the one this shell has */
    }
    try {
        if (app.app_info)
            return app.app_info;
    } catch (error) {
        /* fall through to the entry on disk */
    }
    try {
        return Gio.DesktopAppInfo.new(app.get_id());
    } catch (error) {
        return null;
    }
}

/* The icon names the session's theme actually carries, read from disk.
 *
 * Two spellings of the shell's lookup API have now answered "none" on GNOME 50 -
 * run 49730943940 logged "theme from none" and "neither St.Settings nor
 * St.IconTheme answered" - and the audit's question does not need the shell to
 * answer it. The question is whether a name resolves to a file, the files are on
 * disk, and reading them is the same answer without an API that moves.
 */
function themeIconNames() {
    const names = new Set();
    let theme = 'Adwaita';
    try {
        theme = Gio.Settings.new('org.gnome.desktop.interface').get_string('icon-theme') || theme;
    } catch (error) {
        /* the default theme is a fine answer when the setting cannot be read */
    }
    /* The icons sit two or three levels down - scalable/apps/x.svg,
     * 48x48/apps/x.svg - and a one-level listing found nothing at all: run
     * 49739409165 logged "0 icon names read from the Zient theme on disk". So
     * the walk is recursive, bounded, and reports how deep it went. */
    const walk = (file, depth) => {
        if (depth > 3)
            return;
        let children;
        try {
            children = file.enumerate_children('standard::name,standard::type',
                Gio.FileQueryInfoFlags.NONE, null);
        } catch (error) {
            return;
        }
        let child;
        while ((child = children.next_file(null)) !== null) {
            const name = child.get_name();
            if (child.get_file_type() === Gio.FileType.DIRECTORY) {
                walk(file.get_child(name), depth + 1);
                continue;
            }
            if (name.endsWith('.svg') || name.endsWith('.png'))
                names.add(name.replace(/\.(svg|png)$/, ''));
        }
        children.close(null);
    };
    for (const root of [`/usr/share/icons/${theme}`, '/usr/share/icons/hicolor'])
        walk(Gio.File.new_for_path(root), 0);
    return {names, theme};
}

/* What the overview draws, named.
 *
 * Every grid frame since run 240 has carried two blank cards under the search
 * field: about 190x115 each, side by side, no label, no icon, filled with the
 * wallpaper's own gradient (their luminance profile tracks 2-desktop.png's to
 * within a unit). They are not workspace thumbnails: workspacesView.js gives
 * ThumbnailsBox opacity 0 and scale 0.5 in ControlsState.APP_GRID, and
 * appDisplay.js has no thumbnail in it at all. So the frame has to be asked
 * what it is, not argued with: this walks the overview's actors while it is up
 * and writes each one's type, style class, geometry and opacity to the share,
 * which names the card's class or leaves the question narrower than it was.
 */
/* The workspace strip, hidden while the app grid is showing.
 *
 * Run 49765934205's tree named the two blank cards under the search field: two
 * Workspace actors, 192x116, at 436,0 and 652,0 inside a WorkspacesDisplay of
 * 1280x116 at 0,95. They are empty workspace thumbnails - the session has two
 * dynamic workspaces and both are empty, so each draws nothing but wallpaper -
 * and macOS's Launchpad has no workspace strip at all. The gesture that needs
 * the strip is the window picker, so the strip is hidden in the grid and comes
 * back with the picker. Opacity rather than visible, so the search field does
 * not jump when the strip leaves.
 */
function actorByType(root, type) {
    if (!root)
        return null;
    if (root.constructor?.name === type)
        return root;
    const children = root.get_children ? root.get_children() : [];
    for (const child of children) {
        const found = actorByType(child, type);
        if (found)
            return found;
    }
    return null;
}

function overviewTree() {
    const lines = [];
    const state = (() => {
        try {
            const controls = Main.overview.controls;
            const value = controls?.state ?? controls?._state ?? 'no state';
            return `${Main.overview.visible ? 'visible' : 'hidden'} / ${value} / ` +
                `controls=${controls?.constructor?.name ?? 'none'}`;
        } catch (error) {
            return 'unknown';
        }
    })();
    lines.push(`overview: ${state}`);
    try {
        for (const actor of global.get_window_actors()) {
            const meta = actor.meta_window;
            const [x, y] = [actor.x, actor.y];
            lines.push(`window: ${meta.get_wm_class() ?? '?'} ` +
                `"${meta.get_title() ?? ''}" ${Math.round(actor.width)}x${Math.round(actor.height)} ` +
                `at ${Math.round(x)},${Math.round(y)} workspace=${meta.get_workspace()?.index() ?? '?'}`);
        }
    } catch (error) {
        lines.push(`windows: could not list them: ${error}`);
    }
    /* The apps the grid is built from, from the shell rather than from the
     * actors: run 49783654339's dump found one actor under AppDisplay and zero
     * named tiles, because a grid icon carries no accessible name in this shell.
     * The question - whether Notes, Preview, Phone and Store are in the grid or
     * kept out - is answered by what the shell offers the grid, with should_show
     * beside it, since the grid filters on exactly that. */
    try {
        /* get_installed, not get_all: this shell has no get_all, and run 233's
         * dump answered "get_all is not a function" instead of listing the
         * apps. get_installed is what the app grid itself builds from. */
        const appSystem = Shell.AppSystem.get_default();
        const all = typeof appSystem.get_installed === 'function'
            ? appSystem.get_installed()
            : appSystem.get_all();
        const shown = all.filter(app => {
            try {
                return app.should_show();
            } catch (error) {
                return false;
            }
        });
        lines.push(`apps: ${all.length} known, ${shown.length} should_show`);
        for (const app of all) {
            let show = false;
            try {
                show = app.should_show();
            } catch (error) {
                show = false;
            }
            lines.push(`  app: ${app.get_id()} "${app.get_name()}" should_show=${show}`);
        }
    } catch (error) {
        lines.push(`apps: could not be read: ${error}`);
    }

    /* What the grid actually holds.
     *
     * Run 49772498676's grid frame carries fourteen tiles and four of our own
     * applications are not among them - Notes, Preview, Phone and Store - while
     * Backups, Install a file, Search, Screenshot and Updates are. Whether they
     * are on a second page or excluded from the grid cannot be read off one
     * frame, and a page indicator is not in it either. So the tiles are listed
     * here, in order, with their geometry: the list answers which of the two it
     * is, and the answer decides whether the fix is a page indicator or a hide
     * rule. */
    try {
        const appDisplay = actorByType(Main.layoutManager?.overviewGroup ?? null, 'AppDisplay');
        if (!appDisplay) {
            lines.push('app grid: no AppDisplay actor');
        } else {
            const pages = appDisplay.get_children ? appDisplay.get_children() : [];
            lines.push(`app grid: ${pages.length} top-level actor(s) under AppDisplay`);
            const tiles = [];
            const visit = (actor, depth) => {
                if (depth > 8 || !actor)
                    return;
                let name = null;
                try {
                    name = actor.get_accessible_name ? actor.get_accessible_name() : null;
                } catch (error) {
                    name = null;
                }
                if (name) {
                    tiles.push(`${name} ${Math.round(actor.width)}x${Math.round(actor.height)} ` +
                        `at ${Math.round(actor.x)},${Math.round(actor.y)}` +
                        `${actor.mapped ? '' : ' unmapped'}`);
                }
                const children = actor.get_children ? actor.get_children() : [];
                for (const child of children)
                    visit(child, depth + 1);
            };
            for (const page of pages)
                visit(page, 0);
            lines.push(`app grid tiles: ${tiles.length}`);
            for (const tile of tiles)
                lines.push(`  tile: ${tile}`);
        }
    } catch (error) {
        lines.push(`app grid: could not be read: ${error}`);
    }
    const walk = (actor, depth) => {
        if (depth > 6 || !actor)
            return;
        let line;
        try {
            const [x, y] = [actor.x, actor.y];
            const box = `${Math.round(actor.width)}x${Math.round(actor.height)} at ` +
                `${Math.round(x)},${Math.round(y)}`;
            const style = actor.get_style_class_name ? actor.get_style_class_name() : '';
            const name = actor.name ? ` name=${actor.name}` : '';
            line = `${'  '.repeat(depth)}${actor.constructor?.name ?? 'actor'}${name} ` +
                `[${style}] ${box} opacity=${actor.opacity} ` +
                `${actor.visible ? 'visible' : 'hidden'}`;
        } catch (error) {
            return;
        }
        /* The blank cards are the size of a window preview and the size of the
         * grid's own rows; anything smaller than 100x60 is a label or a glyph and
         * would bury the answer in noise. The first two levels are kept whatever
         * their size, so a run whose actors are not allocated yet still shows the
         * shape of the tree instead of an empty file. */
        try {
            if (depth <= 2 || (actor.width >= 100 && actor.height >= 60))
                lines.push(line);
        } catch (error) {
            return;
        }
        let children = [];
        try {
            children = actor.get_children();
        } catch (error) {
            return;
        }
        for (const child of children)
            walk(child, depth + 1);
    };
    /* Main.overview is the overview's delegate, not an actor: run 49752777790
     * wrote "overview: visible / no state" and then nothing at all, because the
     * walk started at an object with no get_children and no width. The actor is
     * the layout manager's overview group. */
    /* The grid's drawn order, which the frame shows is not the order the shell
     * source says it should be: run 49752777790's grid reads Settings, Utilities,
     * Help, then alphabetically. appDisplay.js sorts by name unless a tile has a
     * stored position, and a stored position lives in app-picker-layout. Both
     * are printed here, so the next report has the machine's own answer. */
    try {
        const controls = Main.overview.controls;
        const display = controls?._appDisplay ?? controls?.appDisplay ?? null;
        const items = display?._items;
        if (items && items.size !== undefined) {
            lines.push(`grid: ${items.size} items in the display's map`);
            let index = 0;
            for (const [id, item] of items) {
                const [x, y] = [Math.round(item.x ?? -1), Math.round(item.y ?? -1)];
                const name = item.name ?? item._name ?? '?';
                lines.push(`grid ${index}: ${id} name="${name}" at ${x},${y}`);
                index += 1;
            }
        } else {
            lines.push('grid: the app display did not expose its items');
        }
    } catch (error) {
        lines.push(`grid: could not read the display: ${error}`);
    }
    try {
        const shell = Gio.Settings.new(SHELL_SCHEMA);
        const layout = shell.get_strv('app-picker-layout');
        lines.push(`app-picker-layout: ${layout.length} entries` +
            (layout.length ? `: ${layout.join(' | ')}` : ' (nothing stored, so the shell sorts by name)'));
    } catch (error) {
        lines.push(`app-picker-layout: could not be read: ${error}`);
    }

    const root = Main.layoutManager?.overviewGroup ?? Main.overview?._overview ?? null;
    if (root)
        walk(root, 0);
    else
        lines.push('no overview actor to walk');
    return lines;
}

function writeOverviewTree(tag) {
    const lines = overviewTree();
    /* Appended, not replaced: the overview shows more than once in a run, and an
     * early one - at session start, before any window exists - wrote the empty
     * file that run 49752777790 published. */
    try {
        const path = GLib.build_filenamev(['/run/zient-share', 'overview-tree.txt']);
        const file = Gio.File.new_for_path(path);
        const stream = file.append_to(Gio.FileCreateFlags.NONE, null);
        stream.write_all(`${tag}\n${lines.join('\n')}\n\n`, null);
        stream.close(null);
        log(`zient-overview: wrote ${lines.length} lines to ${path} (${tag})`);
    } catch (error) {
        log(`zient-overview: could not write the tree: ${error}`);
    }
    for (const line of lines)
        log(`zient-overview: ${line}`);
}

/* The icon files on disk, by name.
 *
 * Run 49752777790 fixed app_info and the audit resolved 60 of 73 names, while
 * the dock still logged "no artwork found ... drawn unmasked" seven times: the
 * names are right now, and lookupIcon() against the shell's St theme answers
 * nothing. The audit's answer did not need the shell, and neither does this
 * one - the files are on disk, so the plate loads the file.
 */
let iconFiles = null;

function iconFileMap() {
    if (iconFiles)
        return iconFiles;
    iconFiles = new Map();
    let theme = 'Adwaita';
    try {
        theme = Gio.Settings.new('org.gnome.desktop.interface').get_string('icon-theme') || theme;
    } catch (error) {
        /* the default theme is a fine answer when the setting cannot be read */
    }
    const walk = (file, depth) => {
        if (depth > 3)
            return;
        let children;
        try {
            children = file.enumerate_children('standard::name,standard::type',
                Gio.FileQueryInfoFlags.NONE, null);
        } catch (error) {
            return;
        }
        let child;
        while ((child = children.next_file(null)) !== null) {
            const name = child.get_name();
            if (child.get_file_type() === Gio.FileType.DIRECTORY) {
                walk(file.get_child(name), depth + 1);
                continue;
            }
            if (!name.endsWith('.svg') && !name.endsWith('.png'))
                continue;
            const base = name.replace(/\.(svg|png)$/, '');
            const path = file.get_child(name).get_path();
            /* The first theme wins, and within it a drawing beats a bitmap: an
             * SVG scales to the tile without the softness of an upscaled PNG. */
            const existing = iconFiles.get(base);
            if (!existing || (existing.endsWith('.png') && path.endsWith('.svg')))
                iconFiles.set(base, path);
        }
        children.close(null);
    };
    for (const root of [`/usr/share/icons/${theme}`, '/usr/share/icons/hicolor',
        '/usr/share/pixmaps'])
        walk(Gio.File.new_for_path(root), 0);
    log(`zient-dock: ${iconFiles.size} icon files indexed for the plates`);
    return iconFiles;
}

function iconFileFor(names) {
    const files = iconFileMap();
    for (const name of names ?? []) {
        const path = files.get(name);
        if (path)
            return path;
    }
    return null;
}

export default class ZientDockExtension extends Extension {
    enable() {
        /* Once, a moment after the session is up: the lists are for the capture
         * to read, not something a person waits for. */
        log('zient-icons: audit scheduled');
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 4000, () => {
            log('zient-icons: audit running');
            this._auditIcons();
            return GLib.SOURCE_REMOVE;
        });
        this._dock = new ZientDock();
        this._dock.add();
        this._unloadUbuntuDock();
        /* And once each time the overview comes up, what it is made of: the
         * grid frame's two blank cards are drawn by something in here. */
        try {
            Main.overview.connectObject('showing', () => {
                GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1500, () => {
                    writeOverviewTree(`overview showing at ${new Date().toISOString()}`);
                    return GLib.SOURCE_REMOVE;
                });
                this._watchGrid();
            }, this);
            Main.overview.connectObject('hidden', () => {
                if (this._gridPoll) {
                    GLib.source_remove(this._gridPoll);
                    this._gridPoll = 0;
                }
            }, this);
        } catch (error) {
            log(`zient-overview: could not watch the overview: ${error}`);
        }
    }

    /* While the overview is up, keep the workspace strip hidden in the app grid
     * and visible in the window picker. The grid is the state where the app
     * display is showing; the state property itself is not reachable from
     * Main.overview on this shell (run 49752777790 wrote "controls=none"), so
     * the grid is read off the actor that is only up in it. */
    _watchGrid() {
        if (this._gridPoll)
            return;
        const tick = () => {
            try {
                const root = Main.layoutManager?.overviewGroup ?? null;
                const appDisplay = actorByType(root, 'AppDisplay');
                const workspaces = actorByType(root, 'WorkspacesDisplay');
                if (appDisplay && workspaces) {
                    const inGrid = appDisplay.visible && appDisplay.opacity > 0;
                    const wanted = inGrid ? 0 : 255;
                    if (workspaces.opacity !== wanted) {
                        workspaces.opacity = wanted;
                        log(`zient-overview: workspace strip ${inGrid ? 'hidden' : 'shown'} ` +
                            `in the ${inGrid ? 'app grid' : 'window picker'}`);
                    }
                }
            } catch (error) {
                log(`zient-overview: could not read the grid state: ${error}`);
                this._gridPoll = 0;
                return GLib.SOURCE_REMOVE;
            }
            return GLib.SOURCE_CONTINUE;
        };
        this._gridPoll = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 250, tick);
    }

    /* Ubuntu's Dash to Dock draws a dock of its own, and run 159's frame showed
     * both at once: a second, lighter strip behind ours with the tops of its
     * icons over the front one. /etc/dconf/db/local.d/10-zient-blur disables it
     * by uuid, and this says the same thing to the running shell, for the case
     * where something on the image writes the uuid back into enabled-extensions
     * after that file was read. disableExtension unloads the extension, so its
     * actors leave the stage: what goes is the panel, not a setting that hides
     * one. */
    _unloadUbuntuDock() {
        const uuid = 'ubuntu-dock@ubuntu.com';
        try {
            const manager = Main.extensionManager;
            const extension = manager?.lookup?.(uuid);
            if (!extension || !manager.disableExtension)
                return;
            if (extension.state !== EXTENSION_ENABLED)
                return;
            manager.disableExtension(uuid);
            log(`zient-dock: unloaded ${uuid}; its dock is not on the stage`);
        } catch (error) {
            logError(error, `zient-dock: unloading ${uuid}`);
        }
    }

    _auditIcons() {
        const index = themeIconNames();
        log(`zient-icons: ${index.names.size} icon names read from the ${index.theme} theme on disk`);
        if (index.names.size === 0) {
            log('zient-icons: no icon names on disk, so nothing can be resolved');
            return;
        }
        let apps = [];
        /* The same lines also go to a file, because the journal is not a
         * reliable channel for them: run 49711855874 reached the journal stage
         * with journal-early before the lock and still published an
         * icons-journal.txt with zero lines, while the dock's other log lines
         * were in the journal all along. A list that has to survive one
         * consumer's silence is written to the share as well, where the capture
         * copies it out whether or not the journal carries it. */
        const lines = [];
        try {
            apps = Shell.AppSystem.get_default().get_installed();
        } catch (error) {
            log(`zient-icons: could not list applications: ${error}`);
            return;
        }
        /* How many entries the app system handed back, before anything is done
         * with them. Run 49716499647 logged "audit running" and then nothing at
         * all: no per-app line, no failure line, no file. The only statement
         * between the two that is not inside a try is the loop below, so an
         * uncaught exception there would look exactly like that - and a count
         * says whether there was anything to loop over in the first place. */
        log(`zient-icons: app system returned ${apps && apps.length !== undefined ? apps.length : 'no length'} entries`);
        try {
        for (const app of apps) {
            try {
                const info = appInfo(app);
                const gicon = info ? info.get_icon() : null;
                let name = null;
                let resolved = false;
                if (gicon instanceof Gio.ThemedIcon) {
                    for (const candidate of gicon.get_names()) {
                        if (index.names.has(candidate)) {
                            name = candidate;
                            resolved = true;
                            break;
                        }
                    }
                    if (!name)
                        name = gicon.get_names()[0] || null;
                } else if (gicon) {
                    name = '(file icon)';
                    resolved = true;
                }
                lines.push(`${app.get_id()} desktop=${info ? info.get_id() : 'none'}` +
                    ` icon=${name || 'none'} resolved=${resolved ? 'yes' : 'no'}`);
                log(`zient-icons: ${lines[lines.length - 1]}`);
            } catch (error) {
                log(`zient-icons: ${app.get_id()} audit failed: ${error}`);
            }
        }
        } catch (error) {
            log(`zient-icons: could not walk the applications: ${error}`);
        }
        try {
            for (const directory of ['/run/zient-share', GLib.get_home_dir()]) {
                const path = GLib.build_filenamev([directory, 'icons-audit.txt']);
                if (GLib.file_test(directory, GLib.FileTest.IS_DIR)) {
                    GLib.file_set_contents(path, lines.join('\n') + '\n');
                    log(`zient-icons: wrote ${lines.length} lines to ${path}`);
                    break;
                }
            }
        } catch (error) {
            log(`zient-icons: could not write the audit: ${error}`);
        }
    }

    disable() {
        if (this._gridPoll) {
            GLib.source_remove(this._gridPoll);
            this._gridPoll = 0;
        }
        try {
            Main.overview.disconnectObject(this);
        } catch (error) {
            /* nothing was connected */
        }
        this._dock?.destroy();
        this._dock = null;
    }

}

class ZientDock {
    constructor() {
        this._items = [];
        this._restX = 0;
        this._container = new St.BoxLayout({
            style_class: 'zient-dock',
            reactive: true,
            track_hover: true,
            x_align: Clutter.ActorAlign.CENTER,
            y_align: Clutter.ActorAlign.END,
        });
        this._container.set_style(`spacing: ${GAP}px;`);

        this._motionId = this._container.connect('motion-event', (_actor, event) => {
            this._onMotion(event);
            return Clutter.EVENT_PROPAGATE;
        });
        this._leaveId = this._container.connect('leave-event', () => {
            this._relax();
            return Clutter.EVENT_PROPAGATE;
        });

        this._appSystem = Shell.AppSystem.get_default();
        // The favourites list is read from the shell's own settings rather than
        // from the app system: get_favorites() was on AppSystem for years and
        // is not there any more, and calling it threw inside _build() on the
        // first shell this ever ran on (run 51's journal:
        // "this._appSystem.get_favorites is not a function"). The key has not
        // moved, and a key is what a distro can rely on.
        this._settings = new Gio.Settings({schema_id: SHELL_SCHEMA});
        this._stateId = this._appSystem.connect('app-state-changed', () => this._sync());
        this._installedId = this._appSystem.connect('installed-changed', () => this._safeBuild());
    }

    add() {
        this._safeBuild();
        // Only the parameters this shell version knows. addChrome rejects an
        // unrecognised one outright rather than ignoring it, which is how the
        // strip failed to appear for three runs: "Unrecognized parameter
        // affectsInputRegion" in run 58's journal.
        Main.layoutManager.addChrome(this._container, {trackFullscreen: true});
        this._place();

        this._monitorsId = Main.layoutManager.connect('monitors-changed', () => this._place());

        /* The trash's own state, watched rather than polled: an item that only
         * tells the truth when the dock is rebuilt is an item that lies most of
         * the time. */
        try {
            const files = Gio.File.new_for_path(GLib.build_filenamev(
                [GLib.get_home_dir(), '.local', 'share', 'Trash', 'files']));
            this._trashMonitor = files.monitor_directory(Gio.FileMonitorFlags.NONE, null);
            this._trashMonitorId = this._trashMonitor.connect('changed', () => this._syncTrash());
        } catch (error) {
            log(`zient-dock: could not watch the trash: ${error}`);
        }
        this._overviewShowingId = Main.overview.connect('showing', () => this._container.hide());
        this._overviewHiddenId = Main.overview.connect('hidden', () => this._container.show());
    }

    /* A rebuild is never worth losing the strip over: a throw here leaves the
     * dock where it was, which is a dock, instead of an empty corner. */
    _safeBuild() {
        try {
            this._build();
        } catch (error) {
            logError(error, 'zient-dock: could not rebuild the strip');
        }
    }

    _favorites() {
        try {
            return this._settings.get_strv('favorite-apps');
        } catch (error) {
            logError(error, 'zient-dock: could not read favorite-apps');
            return [];
        }
    }

    destroy() {
        this._stateId
            this._appSystem.disconnect(this._stateId);
        if (this._installedId)
            this._appSystem.disconnect(this._installedId);
        if (this._monitorsId)
            Main.layoutManager.disconnect(this._monitorsId);
        if (this._overviewShowingId)
            Main.overview.disconnect(this._overviewShowingId);
        if (this._overviewHiddenId)
            Main.overview.disconnect(this._overviewHiddenId);
        if (this._motionId)
            this._container.disconnect(this._motionId);
        if (this._leaveId)
            this._container.disconnect(this._leaveId);

        Main.layoutManager.removeChrome(this._container);
        this._container.destroy();
        this._container = null;
        this._items = [];
    }

    /* The launcher, then the favourites, then anything running that is not a
     * favourite: the same order a Mac shows. */
    _build() {
        for (const item of this._items)
            item.button.destroy();
        this._items = [];

        this._trash?.button.destroy();
        this._trash?.divider.destroy();
        this._trash = null;

        this._addLaunchpad();

        const seen = new Set();
        for (const id of this._favorites()) {
            const app = this._appSystem.lookup_app(id);
            if (app && !seen.has(app.get_id())) {
                seen.add(app.get_id());
                this._addApp(app);
            }
        }
        for (const app of this._appSystem.get_running()) {
            if (!seen.has(app.get_id())) {
                seen.add(app.get_id());
                this._addApp(app);
            }
        }

        this._addTrash();
        this._sync();
        this._place();
    }

    /* The trash, behind a divider, at the right end - the way the reference has
     * it. Run 161's frame is what showed it missing: the trash in run 159's
     * frame belonged to Ubuntu's dock, which sat behind ours, so removing that
     * dock took the only trash on screen with it.
     *
     * It is not in _items, so it does not magnify: the strip's magnification
     * model is a row of equal icons, and a divider inside that row would shift
     * every icon after it. It sits after them in the box and moves with the
     * strip, which is what the reference does too.
     *
     * Two states, because a full trash that looks empty is a lie about the one
     * thing this item exists to say. */
    _addTrash() {
        const divider = new St.Widget({
            style_class: 'zient-dock-divider',
            width: 1,
            height: Math.round(BASE * 0.6),
            y_align: Clutter.ActorAlign.CENTER,
            margin_left: 8,
            margin_right: 8,
        });
        this._container.add_child(divider);

        const button = new St.Button({
            style_class: 'zient-dock-item zient-dock-trash',
            can_focus: true,
            y_align: Clutter.ActorAlign.END,
        });
        button.set_accessible_name(_('Trash'));
        button.set_size(BASE, BASE + DOT);

        const icon = new St.Icon({
            icon_name: 'user-trash-symbolic',
            icon_size: BASE,
        });
        icon.set_size(BASE, BASE);
        button.set_child(icon);
        button.connect('clicked', () => this._openTrash());

        this._container.add_child(button);
        this._trash = {divider, button, icon};
        this._syncTrash();
    }

    _trashIsEmpty() {
        try {
            const enumerator = Gio.File.new_for_uri('trash:///').enumerate_children(
                'standard::name', Gio.FileQueryInfoFlags.NONE, null);
            const any = enumerator.next_file(null) !== null;
            enumerator.close(null);
            return !any;
        } catch (error) {
            /* No trash service, or a trash that cannot be read: the empty icon
             * is the honest one, because nothing is known to be in there. */
            return true;
        }
    }

    _syncTrash() {
        if (!this._trash)
            return;

        this._trash.icon.icon_name = this._trashIsEmpty()
            ? 'user-trash-symbolic'
            : 'user-trash-full-symbolic';
    }

    _openTrash() {
        try {
            Gio.AppInfo.launch_default_for_uri('trash:///', null);
        } catch (error) {
            log(`zient-dock: could not open the trash: ${error}`);
        }
    }

    _addLaunchpad() {
        const button = new St.Button({
            style_class: 'zient-dock-item zient-dock-launchpad',
            can_focus: true,
            y_align: Clutter.ActorAlign.END,
        });
        button.set_accessible_name(_('Launchpad'));
        // The button is as tall as an icon plus the running dot's room, so the
        // dot sits inside the strip instead of hanging out of its bottom edge.
        button.set_size(BASE, BASE + DOT);
        // Launchpad is an application like any other in the dock, so it carries
        // our plate at the icon size: a 55% symbolic glyph read as an icon-shaped
        // hole beside the plates (run 101's frame).
        const icon = new St.Icon({
            icon_name: 'io.zient.Launchpad',
            icon_size: BASE,
        });
        icon.set_size(BASE, BASE);
        button.set_child(icon);
        button.connect('clicked', () => this._openLaunchpad());
        this._container.add_child(button);
        this._items.push({app: null, button, icon, dot: null, width: BASE});

        /* Where the launcher landed, so the capture can click it and photograph
         * the application grid. The same reason the control centre logs its
         * own centre: a picture of the grid is the only thing that answers
         * "which icons does this system actually draw", and the host can only
         * click what it can find. */
        /* The tile's centre, re-emitted every time the strip is laid out again.
         * One line at the first allocation is not enough: the strip is centred
         * on the monitor, so every tile moves when the number of tiles changes,
         * and run 192's capture clicked 440,752 - five pixels past the plate's
         * right edge, in the gap before Files - because it had read the position
         * from before the strip was re-centred with all of its tiles. The last
         * line in the journal is the current one, and the host reads the last.
         */
        const report = () => {
            if (!button.mapped)
                return;
            const [x, y] = button.get_transformed_position();
            const centre = [Math.round(x + button.width / 2),
                Math.round(y + button.height / 2)];
            if (this._launchpadCentre &&
                this._launchpadCentre[0] === centre[0] &&
                this._launchpadCentre[1] === centre[1])
                return;
            this._launchpadCentre = centre;
            log(`zient-dock: launchpad at ${centre[0]},${centre[1]}`);
        };
        button.connect('notify::allocation', report);
        /* Once more after the strip has settled, because the container's own
         * allocation changes after its children's. */
        GLib.timeout_add(GLib.PRIORITY_DEFAULT, 1500, () => {
            report();
            return GLib.SOURCE_REMOVE;
        });
    }

    /* The plate outline: a superellipse sampled and closed. At 48px ninety-six
     * points put no facet on the edge, and the same numbers as the icon theme's
     * own plates mean a masked tile and one of ours are the same shape. */
    _platePath(cr, size) {
        const side = size * PLATE_SIDE;
        const offset = (size - side) / 2.0;
        const half = side / 2.0;
        for (let step = 0; step < MASK_STEPS; step++) {
            const angle = (step / MASK_STEPS) * Math.PI * 2.0;
            const cos = Math.cos(angle);
            const sin = Math.sin(angle);
            const x = offset + half + half * Math.pow(Math.abs(cos), 2.0 / SQUIRCLE_EXPONENT) *
                (cos < 0 ? -1 : 1);
            const y = offset + half + half * Math.pow(Math.abs(sin), 2.0 / SQUIRCLE_EXPONENT) *
                (sin < 0 ? -1 : 1);
            if (step === 0)
                cr.moveTo(x, y);
            else
                cr.lineTo(x, y);
        }
        cr.closePath();
    }

    /* The icon's own artwork, drawn once into our plate and cached as a PNG.
     * The mask belongs here, at the dock, because an application that ships its
     * own square icon will never apply ours. Anything unexpected returns the
     * unmasked texture and says so in the log: a tile that is the wrong shape is
     * a visible fault, and a silent fallback would hide which app caused it. */
    _maskedIcon(app, size) {
        const unmasked = () => app.create_icon_texture(size);
        try {
            const info = appInfo(app);
            const gicon = info ? info.get_icon() : null;
            if (!gicon)
                return unmasked();
            /* Our own icons are already drawn on the Zient canvas - a bare object
             * at its macOS parent's extent, or a plate where macOS uses one - so
             * plating them would shrink them to 87.5% and cut their corners with
             * the plate clip. That is the double-plate fault in a quieter form,
             * and it shows as our icons being smaller in the dock than the same
             * icon in the grid. Their names are the test: io.zient.* and the
             * logo. Everything else, MacTahoe included, is bare artwork that the
             * plate exists to shape. */
            if (gicon instanceof Gio.ThemedIcon) {
                const names = gicon.get_names();
                if (names.some(name => name.startsWith('io.zient.') || name === 'zient-logo')) {
                    log(`zient-dock: ${app.get_id()} is our own canvas, drawn unmasked`);
                    return unmasked();
                }
            }
            let pixbuf = null;
            if (gicon instanceof Gio.ThemedIcon) {
                const theme = iconTheme().theme;
                for (const name of gicon.get_names()) {
                    const found = lookupIcon(theme, name, size);
                    if (found) {
                        pixbuf = found.load_icon();
                        break;
                    }
                }
            } else if (gicon instanceof Gio.FileIcon) {
                const path = gicon.get_file().get_path();
                pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, true);
            }
            /* A line per tile with the file it was drawn from, so the run proves
             * the plate rather than implying it: "plate from <path>" is the
             * evidence, and a tile that falls through says which names it had. */
            let source = null;
            if (!pixbuf && gicon instanceof Gio.ThemedIcon) {
                const path = iconFileFor(gicon.get_names());
                if (path) {
                    try {
                        pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, true);
                        source = path;
                    } catch (error) {
                        log(`zient-dock: ${path} did not load for ${app.get_id()}: ${error}`);
                    }
                }
            }
            if (!pixbuf) {
                const names = gicon instanceof Gio.ThemedIcon ? gicon.get_names().join(',') : 'none';
                log(`zient-dock: no artwork found for ${app.get_id()} (names ${names}), drawn unmasked`);
                return unmasked();
            }
            if (source)
                log(`zient-dock: ${app.get_id()} plate from ${source}`);
            const cache = GLib.build_filenamev([GLib.get_user_cache_dir(),
                'zient-dock-plates']);
            GLib.mkdir_with_parents(cache, 0o755);
            const target = GLib.build_filenamev([cache,
                `${app.get_id().replace(/[^A-Za-z0-9_.-]/g, '_')}-${size}.png`]);
            const surface = new cairo.ImageSurface(cairo.Format.ARGB32, size, size);
            const cr = new cairo.Context(surface);
            this._platePath(cr, size);
            cr.clip();
            /* The artwork is scaled to the plate, not to the tile: the plate is
             * 87.5% of the tile and a full-size artwork would be cut by the
             * clip instead of sitting in it. */
            const scale = (size * PLATE_SIDE) /
                Math.max(pixbuf.get_width(), pixbuf.get_height());
            const drawn_width = pixbuf.get_width() * scale;
            const drawn_height = pixbuf.get_height() * scale;
            Gdk.cairo_set_source_pixbuf(cr, pixbuf,
                (size - drawn_width) / 2.0, (size - drawn_height) / 2.0);
            cr.paint();
            surface.writeToPNG(target);
            this._masked = (this._masked || 0) + 1;
            return new St.Icon({
                gicon: new Gio.FileIcon({file: Gio.File.new_for_path(target)}),
                icon_size: size,
            });
        } catch (error) {
            log(`zient-dock: could not mask ${app.get_id()}: ${error}`);
            return unmasked();
        }
    }

    /* Every application's icon, named, with whether the theme resolves it.
     *
     * The app grid is the one screen that shows the whole icon set at once, and
     * run 194's frame shows it half applied: some tiles resolve real artwork and
     * some fall back to whatever the shell picks. Which is which cannot be read
     * off a photograph, because a fallback that happens to have a plate looks
     * like a set member. So each entry is written to the journal with its app
     * id, its desktop file and its icon name, and whether that name resolved -
     * the two lists, from the machine rather than by eye. A duplicate entry is
     * visible here too: two desktop files, one application.
     */
    _addApp(app) {
        const button = new St.Button({
            style_class: 'zient-dock-item',
            can_focus: true,
            y_align: Clutter.ActorAlign.END,
        });
        button.set_accessible_name(app.get_name());
        button.set_size(BASE, BASE + DOT);

        const box = new St.BoxLayout({vertical: true, y_align: Clutter.ActorAlign.END});
        const icon = this._maskedIcon(app, BASE);
        icon.set_size(BASE, BASE);
        // A dot, not a bar: the box would stretch a plain widget to the
        // button's width, which is how run 60 got a white line under the icon.
        const dot = new St.Widget({
            style_class: 'zient-dock-dot',
            visible: false,
            x_align: Clutter.ActorAlign.CENTER,
            width: DOT_SIZE,
            height: DOT_SIZE,
        });
        box.add_child(icon);
        box.add_child(dot);
        button.set_child(box);
        button.connect('clicked', () => this._activate(app));

        this._container.add_child(button);
        this._items.push({app, button, icon, dot, width: BASE});
    }

    _sync() {
        for (const item of this._items) {
            if (item.dot)
                item.dot.visible = item.app.state !== Shell.AppState.STOPPED;
        }
    }

    _activate(app) {
        try {
            if (app.state === Shell.AppState.STOPPED)
                app.open_new_window(-1);
            else
                app.activate();
        } catch (error) {
            log(`zient-dock: could not activate ${app.get_id()}: ${error}`);
        }
    }

    /* The launcher opens the Apps view, which is a real toplevel window rather
     * than an actor inside the shell.
     *
     * It was an actor first, and four runs across three heads photographed the
     * same desktop to the tenth of a percent: the click reached the button, the
     * extension was active, and nothing appeared. A window is laid out by the
     * compositor, gets the theme's shadow and rounding, and cannot be left
     * zero-sized by a layout manager that never sees it - and it is the shape the
     * reference's Apps view actually is.
     */
    _openLaunchpad() {
        /* Said before the spawn, not after it. Run 244's journal had no line
         * from this function at all, and two different faults look the same
         * when the only line is the one after the work: a click that never
         * reached the button, and a spawn that threw. The click is answered
         * first, so the next journal says which one it was. */
        log('zient-dock: launcher clicked');
        const candidates = ['zient-appsview', '/usr/bin/zient-appsview',
            '/usr/lib/zient/appsview/zient-appsview'];
        let lastError = null;
        for (const binary of candidates) {
            try {
                /* The child's output comes back through the pipe rather than
                 * going wherever the shell's stderr goes. A Python traceback
                 * from a GTK app that died on import is the only thing that
                 * explains a click with no window, and a run that leaves it in
                 * the shell's stderr has left it nowhere a capture reads. */
                const process = Gio.Subprocess.new([binary],
                    Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE);
                log(`zient-dock: launcher opened the Apps view with ${binary}`);
                process.communicate_utf8_async(null, null, (source, result) => {
                    try {
                        const [, stdout, stderr] = source.communicate_utf8_finish(result);
                        const status = source.get_exit_status();
                        if (status !== 0 || (stderr && stderr.trim()))
                            log(`zient-dock: the Apps view exited ${status}: ${(stderr || stdout || '').trim().slice(0, 800)}`);
                    } catch (error) {
                        logError(error, 'zient-dock: could not read the Apps view output');
                    }
                });
                return;
            } catch (error) {
                lastError = error;
            }
        }
        logError(lastError, 'zient-dock: could not open the Apps view');
    }

    _monitor() {
        return Main.layoutManager.primaryMonitor;
    }

    /* At rest the strip is centred on the primary monitor and sits BOTTOM px
     * above its bottom edge. When it magnifies it grows upward from that same
     * bottom edge, so the strip's bottom never moves.
     *
     * The height is the strip's own preferred height, not a number worked out
     * here. Working it out by hand (biggest + DOT + 2 * VPAD) counted the
     * stylesheet's vertical padding once inside the size and again in the
     * placement, and run 159's frame showed the result: the strip's bottom edge
     * sat 5px above the screen edge instead of the 12 BOTTOM asks for. Asking
     * the box how tall it is cannot drift from what it draws. */
    _layout(widths, offset) {
        const monitor = this._monitor();
        if (!monitor || !this._container)
            return;

        const [, height] = this._container.get_preferred_height(-1);
        this._container.set_position(
            Math.round(this._restX + offset),
            Math.round(monitor.y + monitor.height - BOTTOM - height));
    }

    _place() {
        const monitor = this._monitor();
        if (!monitor || !this._container)
            return;

        /* The box's own width, not a count of items: the divider and the trash
         * are children of it and are part of what has to be centred. */
        const [, width] = this._container.get_preferred_width(-1);
        this._restX = Math.round(monitor.x + (monitor.width - width) / 2);
        this._layout(this._items.map(() => BASE), 0);
    }

    _onMotion(event) {
        const [stageX] = event.get_coords();
        const count = this._items.length;
        if (!count)
            return;

        const local = stageX - this._restX;
        const {widths, offset} = magnified(count, local, BASE, GAP, PAD);

        for (let i = 0; i < count; i++) {
            const item = this._items[i];
            if (item.width === widths[i])
                continue;
            item.width = widths[i];
            item.button.set_width(widths[i]);
            item.icon.set_size(widths[i], widths[i]);
        }

        this._layout(widths, offset);
    }

    /* The pointer left: back to rest, over the study's 180ms rather than in one
     * frame, so leaving reads as the same motion as entering. */
    _relax() {
        for (const item of this._items) {
            if (item.width === BASE)
                continue;
            item.width = BASE;
            item.button.ease({width: BASE, duration: DURATION, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            item.icon.ease({width: BASE, height: BASE, duration: DURATION, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        }
        this._layout(this._items.map(() => BASE), 0);
        this._container.ease({
            x: this._restX,
            height: BASE + DOT + 2 * VPAD,
            duration: DURATION,
            mode: Clutter.AnimationMode.EASE_OUT_QUAD,
        });
    }
}
