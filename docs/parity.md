# macOS parity

Every macOS behaviour and feature we can name, one line each, with where Zient
stands and what each missing line will be built on. This is the list we work
down; a line marked impossible is worth more than a gap.

**Status**

- **present** — it works in Zient today, and a capture frame or a test shows it.
- **unverified** — built, or the component exists in the image, but no frame or
  test has shown it working here yet. It is not counted as present.
- **missing** — ours to build.
- **not possible on GNOME** — there is no way to build it on this stack, and the
  reason is given.

**Base** — the package, extension or project the line is built on, or
"ours, no base" where there is nothing to start from. A line with no base is
where the real cost sits. "unsure" means the base is a guess and needs checking
before anyone plans around it.

---

## Window management

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Close, minimise, zoom buttons at the left, GTK windows | present | GTK window controls, restyled | Three 12 pt circles, seen in every store frame; `button-layout` is set in the schema override and asserted in tests/test_desktop.py. |
| Close, minimise, zoom buttons at the left, Qt windows | missing | installer service environment | Qt draws its own title bar on Wayland and puts the controls at the right, ignoring `button-layout`; run 101's installer frame shows both its window and its dialog that way. Fix: `QT_QPA_PLATFORM=xcb` so mutter draws the frame. |
| Red closes the window | present | GTK | Seen. |
| Yellow minimises | present | GTK | Seen. |
| Green zooms to the window's best size | unverified | ours, no base | Built: the button is repointed at our own zoom action. No frame yet. |
| Green in full-screen mode | missing | GTK full-screen | Ours to wire to the same control. |
| Double-click the title bar zooms | unverified | ours, no base | Built: a double-click gesture on the header. No frame yet. |
| Drag the title bar to move | present | GTK | Seen. |
| Drag any window edge to resize | present | GTK | Seen. |
| Option-drag a window edge resizes from the centre | missing | ours, no base | GTK has no such mode. |
| Window tabs | missing | ours, no base | GTK 4 has no tabbed window container. |
| Window tiling by dragging to an edge | missing | Tiling Assistant extension | Already the shape we want; needs its look matched to ours. |
| Stage Manager | missing | ours, no base | No GNOME component to start from. |
| Hot corners | unverified | GNOME Settings | GNOME has them; not seen. |
| Sheets: a dialog attached under the title bar | missing | GTK transient windows | Modal child, undecorated, sized to its parent, moved with it, parent dimmed. |
| Dialogs block only their own window | missing | GTK transient windows | Same mechanism as a sheet. |
| Restore the last window state on reopen | missing | ours, no base | Ours. |
| Close the last window without quitting the app | missing | Gtk.Application hold | GTK quits by default; the hold is the base. |
| Per-window toolbars that collapse | missing | ours, no base | Ours. |

## Menu bar

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| An application menu in the top bar | present | GNOME Shell app menu | Seen: Store, File, Window. |
| Menus change with the focused app | unverified | GNOME Shell | Not seen with two apps open. |
| The application's name comes from its desktop entry, not its id | unverified | ours: zient-menubar extension | Run 101 showed `io.calamares.calamares` where Installer belongs: the shell had no entry matched to the window, so `Shell.App.get_name()` returned the id. The bar now resolves the entry by application id, then StartupWMClass, then executable, and logs when nothing matches. No frame yet. |
| Menu bar extras: clock, status icons | present | GNOME Shell | Seen, top right. Run 159's frame showed a white dot, a crossed-out wireless glyph, a small triangle and the clock: GNOME's own four, not the reference's. |
| The status cluster, in macOS's order | unverified | ours: zient-menubar extension | Input source, volume, network, battery when the machine has one, control centre, clock, search, each a button of ours carrying a glyph from our own icon theme. Run 160's frame showed all of them but the battery, in that order - and GNOME's own do-not-disturb, volume and power icons still beside them, so the volume and the network appeared twice. The pill is now hidden; no frame since. |
| The clock reads Tue Dec 15 5:24 PM | present | dconf: clock-format | Seen in run 160's frame: "Tue Dec 15 5:59 PM". Run 159 read "17:24"; the key is 12-hour with the weekday and the date on and seconds off. |
| Search at the right end | unverified | ours: zient-menubar extension | A magnifier past the clock, opening the overview in search mode. Not in a frame yet. |
| Control Centre | unverified | GNOME quick settings | Not seen in a frame. |
| Menu bar search (Help menu field) | missing | ours, no base | Ours. |
| Apple menu (About, Settings, Sleep, Restart, Shut Down, Log Out) | missing | a small shell extension | The items exist in GNOME; the menu does not. |
| Services submenu | not possible on GNOME | none | No service registry to enumerate. |
| Menu items with their keyboard equivalents | unverified | GTK | GTK shows accelerators; not checked under the Command scheme. |
| Auto-hide the menu bar | missing | Just Perfection extension | unsure: the extension is the likely base. |
| Dialog buttons carry no stray icon | missing | Qt platform theme icon lookup | Run 101's Close button has a glyph before its label. The cause is `QT_QPA_PLATFORMTHEME=gtk3` - the same setting that gives Calamares our dark palette also hands Qt a standard-button icon. Zeroing the icon size in the installer's stylesheet fixes it, proved by a 2x render with the real stylesheet loaded. Not our GTK stylesheet. |

## Dock

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| A dock at the bottom of the screen | present | ours: zient-dock@zient | Seen. Run 101 showed two strips, one inside the other - Ubuntu Dock was enabled beside ours and hidden at startup through its own setting. Only ours is enabled now. |
| One dock, not two | unverified | ours | Run 160's frame showed no dock at all: a named import the shell does not export is a link error, so the module never loaded. The import is gone. Run 159's frame showed Ubuntu's strip behind ours again, and its session.txt showed ubuntu-dock@ubuntu.com enabled at runtime although 10-zient-blur leaves it out of enabled-extensions. It is now in disabled-extensions, which the shell honours over an enabled entry, and zient-dock unloads it through the extension manager at enable as a second line. tests/test_dock.py fails if either goes away. No frame since. |
| Running applications marked | present | ours | The dot under the icon. Run 101 showed it half outside the strip's bottom edge; the button is now as tall as the icon plus the dot's room. |
| Every icon the same size, from one chain | unverified | ours + the Zient icon theme | Run 101 showed a 55% symbolic glyph for Launchpad and an Adwaita fallback for our own apps: index.theme never declared scalable/apps, so none of our icons resolved. Both fixed; no frame since. |
| Magnification on hover | unverified | ours: magnify.js | Built from study 5.4 - 48 px, 1.4x peak, cosine falloff over three neighbours. No frame has shown the pointer over it. |
| Bounce on launch | missing | ours on dash-to-dock | dash-to-dock animates a launch; the bounce is not in it. |
| Badges (unread counts) | missing | dash-to-dock + the Unity launcher API | The application sets the count; the dock draws it. |
| Right-click menu per item | unverified | dash-to-dock | Has one; no frame has shown it open. |
| Minimise into the dock | missing | ours, no base | Windows go to the overview instead. |
| Stacks and folders in the dock | missing | ours, no base | A dock item that expands into a grid. |
| Trash in the dock | unverified | dash-to-dock | Supported; not configured. |
| Separators between groups | unverified | dash-to-dock | Supported; not configured. |
| Dock size and position settings | unverified | dash-to-dock schema | Not exercised. |
| Auto-hide the dock | unverified | dash-to-dock schema | Not configured. |

## Finder

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| A file manager with a sidebar | missing | Nautilus | In the image; never photographed drawing a window. |
| Quick Look on Space | unverified | gnome-sushi | Nautilus calls gnome-sushi when Space is pressed, so the package is now in the image and the behaviour is the file manager opening. No frame has shown it. |
| Column view | missing | ours, no base | Nautilus dropped it. Dolphin has one; porting it is a project. |
| Icon, list and gallery views | unverified | Nautilus | Icon and list exist; not seen. |
| Tags | missing | ours over Nautilus xattrs | Ours. |
| Cmd-Delete deletes at once | missing | ours | Keybinding plus confirmation. |
| Cmd-Duplicate | missing | ours | Ours. |
| Cmd-I Get Info | missing | ours | A properties panel in our style. |
| Rename in place | unverified | Nautilus | Exists; not seen. |
| Path bar and breadcrumbs | unverified | Nautilus | Exists; not seen. |
| Go to Folder (Cmd-Shift-G) | unverified | Nautilus | Exists; not seen. |
| Connect to Server (Cmd-K) | unverified | Nautilus + gvfs | Exists; not seen. |
| AirDrop | not possible on GNOME | Warpinator or LocalSend | Apple's protocol is closed; one of those is the replacement. |
| Search with filters | unverified | Nautilus + Tracker | Exists; not seen. |
| Show hidden files | unverified | Nautilus | Exists; not seen. |
| Batch rename | unverified | Nautilus | Exists; not seen. |
| Folders on the desktop | missing | Desktop Icons NG extension | The extension is the base. |

## Spotlight

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Search from a keyboard shortcut | missing | ours + GNOME Shell search providers | Super-Space opens a window of ours. |
| Apps, files, settings and actions in one place | missing | GNOME Shell search providers | The providers already exist; the window does not. |
| Live results as you type | missing | GNOME Shell search providers | Same base. |
| Calculator and unit conversion in the field | missing | GNOME Calculator's GCalc library | unsure: the library is the likely base. |
| Quick actions on a result | missing | ours | Open, reveal, copy path. |
| Web search from the field | missing | GNOME Shell's web search provider | Base exists. |
| An index that keeps up with changes | unverified | Tracker | In the image; not exercised. |

## Mission Control and Spaces

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Overview of every window | unverified | GNOME Overview | Exists; not seen in a frame. |
| Multiple desktops with a switcher | unverified | GNOME workspaces | Exists; not configured. |
| Drag a window to another desktop in the overview | unverified | GNOME Overview | Supported; not seen. |
| App Exposé (all windows of one app) | missing | ours, no base | No GNOME equivalent. |
| Show Desktop | unverified | GNOME | No shortcut bound. |
| Spaces ordered as a strip | missing | ours, no base | A shell patch or an extension. |
| Window previews that show the window's own content | unverified | GNOME Overview | Run 49745531680's grid frame carries two blank cards under the search field, and 3-files.png shows the Files window itself as a wallpaper-filled rounded rectangle while 5-store.png shows the store fully drawn. Whether a preview can capture a window's content here is unproven, and it matters for Mission Control, where the preview is the whole point. Kept separate from the app grid's cleanup so the capture question is not closed with it. |

## System Settings

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| A settings application | unverified | GNOME Settings | In the image; not seen. |
| Settings search | unverified | GNOME Settings | Exists; not seen. |
| Appearance: light and dark | unverified | GNOME + our tokens | The schema sets dark; the switch is not exercised. |
| Accent colour choice | missing | ours | Our tokens, not Adwaita's accents. |
| Wallpaper | unverified | GNOME | Exists; not seen. |
| Screen saver with a lock after idle | missing | ours, no base | GNOME blanks the screen; there is no screen saver to reshape. |
| Displays, sound, network, Bluetooth, printers | unverified | GNOME Settings | Exist; not seen. |
| Users and groups | unverified | GNOME Settings | Exists; not seen. |
| Login items | missing | ours | gnome-session has the data; the pane is ours. |
| Extensions management | unverified | Extension Manager | In the catalogue, not installed by default. |
| Time Machine-style backups | missing | restic or borg + our pane | The engine exists; the pane and the schedule are ours. |

## Keyboard and text

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Command instead of Control | unverified | gschema overrides | Started: close Super-W, minimise Super-M, move Super-Return. Applications' own accelerators are not moved. |
| Cmd-Q quits | unverified | ours | Set on the store's application; other applications still to do. |
| Cmd-W closes | unverified | gschema overrides and the application | Bound in the shell and in the store; not seen. |
| Cmd-Tab app switcher | missing | GNOME Shell's switcher, patched | Rebinding needs the switcher replaced. |
| Cmd-Space opens search | missing | ours + Spotlight above | Ours. |
| Cmd-comma opens preferences | missing | ours | Ours per application. |
| Cmd-arrow to the line's ends, Option-arrow by word | missing | GTK text bindings | GTK can carry it; the scheme must be set. |
| Cmd-Z, Cmd-Shift-Z undo and redo | unverified | GTK | Default bindings are Control-based; the scheme must carry them. |
| Emacs-style text keys | unverified | GTK | Supported; not checked under the new scheme. |
| Hold a key for accented characters | missing | ours, no base | GTK has no compose-on-hold. |
| Dictation | missing | whisper.cpp + our UI | No offline dictation in the image; whisper is the base. |
| Text replacements and autocorrect | missing | ours | Ours. |
| Full keyboard access to every control | unverified | GNOME | Exists; not exercised. |

## Notifications and system

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Notification banners | unverified | GNOME Shell | Exists; not seen. |
| Notification Centre | unverified | GNOME Shell message tray | Exists; not seen. |
| Do Not Disturb | unverified | GNOME quick settings | Exists; not seen. |
| Scrollbars that fade when idle | unverified | GTK overlay scrollbars | The theme sets only their thickness; no frame has caught one fading. |
| Sound and brightness keys | unverified | GNOME | Exist; not exercised. |
| Screenshots (full screen, window, area) | unverified | gnome-screenshot | In the image; the store's capture path is separate. |
| Screen recording | unverified | GNOME 50 | Built in; not exercised. |
| Lock screen | unverified | GDM | Exists; not seen. |
| Fast user switching | unverified | GDM | Exists; not seen. |
| Handoff and Continuity | not possible on GNOME | none | Apple's protocols, closed. |
| Universal Clipboard | not possible on GNOME | none | Same; a clipboard sync service of our own would be the replacement. |

## Core apps

A name and a plate in the icon set are not an application. Every line here is
missing unless something has shown the application opening.

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Text editor | missing | GNOME Text Editor | The plate and the catalogue entry exist; no frame has shown it opening. |
| Notes | missing | gnote, reshaped | `zient-notes view` exists; no frame has shown it drawing. |
| Preview (images, PDF, annotation) | missing | Loupe and Papers | The plate exists; no frame has shown it opening. |
| Screenshot tool | missing | gnome-screenshot | `zient-capture-run` photographs the desktop, but that is not an application anyone can open. |
| File manager | missing | Nautilus | `zient-files-gui` exists; no frame has shown it drawing a window. |
| Phone (calls and messages) | missing | ModemManager + our UI | The plate exists; no frame has shown it. |
| Terminal | unverified | GNOME Terminal (VTE) | In the image; not seen. |
| Web browser | unverified | GNOME Web (Epiphany) | Firefox is in the image today and is the wrong base: GNOME Web is WebKit, the same engine family as Safari, so a Safari-shaped shell is a reshaping job. No frame has shown either. |
| Mail, Calendar, Contacts | missing | Evolution Data Server + our UI | EDS is the data layer; the windows are ours. |
| Messages | missing | ours, no base | SMS through the Phone app; no desktop messaging base exists here. |
| Maps | missing | GNOME Maps | Base exists. |
| Music and TV | missing | Amberol or Lollypop, reshaped | unsure: either is a base, neither is chosen. |
| Photos with a library | missing | Loupe + our library layer | Base viewer exists; the library is ours. |
| Reminders | missing | ours, no base | Ours. |
| Freeform (infinite canvas) | missing | ours, no base | Ours. |
| Shortcuts app | missing | ours, no base | Ours. |
| Dictionary and thesaurus | missing | WordNet data + our window | No dictionary data is in the image. |
| Activity Monitor | missing | GNOME System Monitor | In the catalogue; not installed and not seen. |
| Disk Utility | missing | GNOME Disks | In the catalogue; same. |
| Launchpad (a full-screen grid of every application) | missing | an app-grid extension, reshaped | unsure: several exist; none chosen. |
| The app grid carries no workspace strip above it | unverified | GNOME Overview, reshaped by our dock extension | Run 49765934205's tree named the two blank cards under the search field: two Workspace actors, 192x116, at 436,0 and 652,0 inside a WorkspacesDisplay of 1280x116 at 0,95 - empty workspace thumbnails, and macOS's Launchpad has no such strip. The strip is now hidden (opacity 0, so the search field does not jump) while the app grid is showing and comes back with the window picker, which is the state that needs it. No frame since. |
| Force Quit | missing | GNOME Shell's force-quit mode | The mechanism exists in the shell; the window is ours. |
| App Store with install and updates | present | ours | The window is in every frame and the install mechanism was exercised. |

## Trash, volumes and printing

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| Trash as a place | missing | Nautilus's trash:/// | A browsable Trash with Put Back is ours. |
| Put Back | missing | ours | Ours. |
| Empty Trash | unverified | Nautilus | Exists; not seen. |
| External volumes on the desktop | missing | Desktop Icons NG | The extension is the base. |
| Eject from the sidebar | unverified | Nautilus + gvfs | Exists; not seen. |
| Volume and brightness HUD | missing | GNOME's on-screen display, patched | The mechanism exists; the overlay is ours. |
| Print dialogs | unverified | GTK print dialog | GTK's dialog is the platform's, and it is not the macOS panel. |
| Disk images (.dmg) | not possible on GNOME | 7z, partially | Nothing mounts them as the Finder does. |
| AirPlay and screen mirroring | not possible on GNOME | Miracast through GNOME | Apple's protocol is closed; Miracast is what the stack has. |
| Sidecar (an iPad as a second display) | not possible on GNOME | none | Apple's protocol, closed. |

## Accounts and sync

| Feature | Status | Base | Note |
| --- | --- | --- | --- |
| iCloud Drive and Desktop sync | not possible on GNOME | none | Apple's service, closed. |
| iCloud Photos | not possible on GNOME | none | Same. |
| Sign in with Apple | not possible on GNOME | none | Same. |
| Keychain | missing | GNOME Keyring | The store exists; the front end and the sync story are ours. |
| Two-factor codes from the system | missing | gnome-authenticator or OTPClient | Either is a base. |
| Passkeys | missing | libfido2 + our UI | unsure: the library is in the image, the platform authenticator is not. |
| Google, Microsoft, Exchange sign-in | unverified | GNOME Online Accounts | In the image; not exercised. |
| Backup of the whole system | missing | restic or borg | Engine exists; pane and schedule are ours. |
| Migration Assistant | missing | ours, no base | Import from a Mac or a Windows machine. |

---

## The build order

1. Green light and double-click zoom — built, waiting on a frame.
2. Command instead of Control, as a scheme rather than a rebinding per app.
3. Quick Look on Space, which first needs the file manager to open.
4. Sheets as an emulation.

Then, in the order they would be noticed: a browser shaped like Safari over
GNOME Web, Spotlight, our own dock with magnification and badges, Launchpad and
Force Quit, Trash as a place, column view and tags, the Apple menu, Mission
Control's per-app exposé, and the settings panes that are ours.

## How a line moves

A line changes status only with evidence: a capture frame or a test, named in the
commit that changes it. This file is the only list of behaviours; the tokens file
holds the look's numbers and nothing that duplicates this.
