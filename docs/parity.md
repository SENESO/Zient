# macOS parity

Every macOS behaviour and feature we can name, one line each, with where Zient
stands. This is the list we work down; a line marked impossible is worth more
than a gap.

**Status**

- **present** — it works in Zient today, and a capture frame or a test shows it.
- **unverified** — the component exists in GNOME or in the image, but no frame or
  test has shown it working here yet. It is not counted as present.
- **missing** — ours to build.
- **not possible on GNOME** — there is no way to build it on this stack, and the
  reason is given. A GNOME extension or component that would provide it is named
  where one exists.

Where a line says "extension", the name is the GNOME Shell extension or package
that would carry it. Nothing in this file is a promise about when.

---

## Window management

| Feature | Status | Note |
| --- | --- | --- |
| Close, minimise, zoom buttons at the left | present | Three 12 pt circles, seen in every store frame. |
| Red closes the window | present | GTK's own control. |
| Yellow minimises | present | GTK's own control. |
| Green zooms to the window's best size | missing | Ours: the control must zoom rather than maximise. |
| Green in full-screen mode | missing | macOS toggles full screen from the same control. |
| Double-click the title bar zooms | missing | GTK maximises on double-click. |
| Drag the title bar to move | present | GTK default. |
| Drag any window edge to resize | present | GTK default. |
| Option-drag a window edge resizes from the centre | missing | Ours. |
| Window tabs (merge windows into one tabbed window) | missing | Ours; GTK has no tabbed window container. |
| Window tiling by dragging to an edge | missing | Extension: Tiling Assistant (`gnome-shell-extension-tiling-assistant`). |
| Stage Manager | missing | Ours; no GNOME equivalent to build on. |
| Hot corners | unverified | GNOME has them; not seen in a frame. |
| Sheets: a dialog attached under the title bar | missing | Emulable: modal child, undecorated, sized to its parent, moved with it, parent dimmed. |
| Dialogs block only their own window | missing | Emulable with the same mechanism. |
| Restore the last window state on reopen | missing | Ours. |
| Close the last window without quitting the app | missing | Ours: GNOME quits on last window close. |
| Per-window toolbars that collapse | missing | Ours. |

## Menu bar

| Feature | Status | Note |
| --- | --- | --- |
| An application menu in the top bar | present | Seen in the store frame: Store, File, Window. |
| Menus change with the focused app | unverified | GNOME's app menu does this; not seen with two apps. |
| Menu bar extras: clock, status icons | present | Seen in the frames, top right. |
| Control Centre | unverified | GNOME quick settings; not seen in a frame. |
| Menu bar search (Help menu field) | missing | Ours. |
| Apple menu (About, Settings, Sleep, Restart, Shut Down, Log Out) | missing | Ours: a top-left menu with the same items. |
| Services submenu | not possible on GNOME | No service registry to enumerate; the alternative is a static menu. |
| Menu items with keyboard equivalents shown | unverified | GTK shows accelerators; not checked here. |
| Auto-hide the menu bar | missing | Ours. |

## Dock

| Feature | Status | Note |
| --- | --- | --- |
| A dock at the bottom of the screen | present | Seen in the frames. |
| Running applications marked | present | Seen: the dot under running apps. |
| Magnification on hover | not possible on GNOME | dash-to-dock has no magnification; needs a patched dock or our own extension. |
| Bounce on launch | missing | dash-to-dock animates a launch; macOS's bounce is not in it. |
| Badges (unread counts) | missing | The application must set the count; the dock can draw it. |
| Right-click menu per item | present | dash-to-dock's own menu. |
| Minimise into the dock | missing | Windows go to the overview's window list instead. |
| Stacks and folders in the dock | missing | Ours: a dock item that expands into a grid. |
| Trash in the dock | unverified | dash-to-dock can show it; not seen. |
| Separators between groups | unverified | dash-to-dock supports them; not configured. |
| Dock size and position settings | unverified | Schema keys exist; not exercised. |
| Auto-hide the dock | unverified | dash-to-dock supports it; not configured. |

## Finder

| Feature | Status | Note |
| --- | --- | --- |
| A file manager with a sidebar | unverified | Nautilus is in the image; no frame has shown it drawing yet. |
| Quick Look on Space | missing | Ours: bind Space to gnome-sushi, which is already in the image. |
| Column view | missing | Nautilus dropped it; ours to build or to replace the file manager. |
| Icon, list and gallery views | unverified | Nautilus has icon and list; not seen. |
| Tags | missing | Ours: xattrs plus a sidebar section. |
| Cmd-Delete deletes at once | missing | Ours: keybinding plus confirmation. |
| Cmd-Duplicate | missing | Ours. |
| Cmd-I Get Info | missing | Ours: a properties panel in our own style. |
| Rename in place | unverified | Nautilus has it; not seen. |
| Path bar and breadcrumbs | unverified | Nautilus has a path bar; not seen. |
| Go to Folder (Cmd-Shift-G) | unverified | Nautilus has it; not seen. |
| Connect to Server (Cmd-K) | unverified | Nautilus has it; not seen. |
| AirDrop | not possible on GNOME | Needs Apple's protocol; the alternative is Warpinator or LocalSend. |
| Finder search with filters | unverified | Nautilus search exists; not seen. |
| Show hidden files (Cmd-Shift-.) | unverified | Nautilus has it; not seen. |
| Batch rename | unverified | Nautilus has it; not seen. |
| Folders on the desktop | missing | Extension: Desktop Icons NG (`gnome-shell-extension-desktop-icons-ng`). |

## Spotlight

| Feature | Status | Note |
| --- | --- | --- |
| Search from a keyboard shortcut | missing | Ours: Super-Space opens a search window. |
| Search apps, files, settings, actions in one place | missing | Ours. |
| Live results as you type | missing | Ours. |
| Calculator and unit conversion in the field | missing | Ours. |
| Quick actions from the result (open, reveal, copy path) | missing | Ours. |
| Search the web from the field | missing | Ours. |
| Index that keeps up with file changes | unverified | Tracker is in the image; not exercised. |

## Mission Control and Spaces

| Feature | Status | Note |
| --- | --- | --- |
| Overview of every window | unverified | GNOME's Overview exists; not seen in a frame. |
| Multiple desktops with a switcher | unverified | GNOME workspaces exist; not configured. |
| Drag a window to another desktop in the overview | unverified | GNOME supports it; not seen. |
| App Exposé (all windows of one app) | missing | Ours; GNOME has no per-app exposé. |
| Show Desktop | unverified | GNOME has it; no shortcut bound. |
| Spaces ordered as a strip rather than a vertical list | missing | Ours: a shell patch or an extension. |

## System Settings

| Feature | Status | Note |
| --- | --- | --- |
| A settings application | unverified | GNOME Settings is in the image; not seen in a frame. |
| Settings search | unverified | GNOME Settings has it; not seen. |
| Appearance: light and dark | unverified | The schema override sets dark; the switch is not exercised. |
| Accent colour choice | missing | Ours: our tokens, not Adwaita's accents. |
| Wallpaper and screen saver | unverified | GNOME handles wallpaper; screen saver does not exist. |
| Screen saver with a lock after idle | missing | GNOME has a blank screen, not a screen saver. |
| Displays, sound, network, Bluetooth, printers | unverified | GNOME panels exist; not seen. |
| Users and groups | unverified | GNOME panel exists; not seen. |
| Login items | missing | Ours. |
| Extensions management | unverified | Extension Manager is in the catalogue; not installed by default. |
| Time Machine-style backups | missing | Ours: a settings pane over restic or borg. |

## Keyboard and text

| Feature | Status | Note |
| --- | --- | --- |
| Command instead of Control for shortcuts | missing | Ours: rebind the scheme to Super and ship it as the default. |
| Cmd-Q quits, Cmd-W closes | missing | Ours. |
| Cmd-Tab app switcher | missing | Alt-Tab today; rebinding needs the switcher replaced. |
| Cmd-Space opens search | missing | Ours, with Spotlight above. |
| Cmd-comma opens preferences | missing | Ours. |
| Cmd-arrow to the line's ends, Option-arrow by word | missing | Ours: GTK text bindings. |
| Cmd-Z, Cmd-Shift-Z undo and redo | unverified | GTK default bindings are Control-based; the Command scheme must carry them. |
| Emacs-style text keys (Ctrl-A, Ctrl-E, Ctrl-K) | unverified | GTK supports them; not checked under the new scheme. |
| Hold a key for accented characters | missing | Ours. |
| Dictation | missing | Ours; no offline dictation in the image. |
| Text replacements and autocorrect | missing | Ours. |
| Full keyboard access to every control | unverified | GNOME has it; not exercised. |

## Notifications and system

| Feature | Status | Note |
| --- | --- | --- |
| Notification banners | unverified | GNOME shell draws them; not seen. |
| Notification Centre | unverified | GNOME has a calendar and message tray; not seen. |
| Do Not Disturb | unverified | GNOME quick settings; not seen. |
| Scrollbars that fade when idle | present | GTK overlay scrollbars; the theme sets only their thickness. |
| Sheets rather than floating dialogs | missing | See Window management. |
| Sound and display brightness keys | unverified | GNOME handles them; not exercised. |
| Screenshots (full screen, window, area) | unverified | gnome-screenshot is in the image; the store's own capture path is separate. |
| Screen recording | unverified | GNOME 50 has it; not exercised. |
| Lock screen | unverified | GDM lock exists; not seen. |
| Fast user switching | unverified | GNOME has it; not seen. |
| Handoff and Continuity | not possible on GNOME | Apple's protocols, closed. |
| Universal Clipboard | not possible on GNOME | Same; the alternative is a clipboard sync service of our own. |

## Core apps

| Feature | Status | Note |
| --- | --- | --- |
| Text editor | present | Zient Text Editor, in the icon set and the catalogue. |
| Notes | present | Zient Notes, in the icon set and the catalogue. |
| Preview (images, PDF, annotation) | present | Zient Preview, in the icon set and the catalogue. |
| Screenshot tool | present | Zient Shot, in the icon set and the catalogue. |
| File manager | present | Zient Files, in the icon set and the catalogue. |
| Phone (calls and messages from the desktop) | present | Zient Phone, in the icon set and the catalogue. |
| Terminal | unverified | GNOME Terminal is in the image; not seen. |
| Mail, Calendar, Contacts | missing | Ours: Evolution is not in the image and does not look like macOS. |
| Messages | missing | Ours; the Phone app carries SMS only. |
| Maps | missing | Ours. |
| Music and TV | missing | Ours. |
| Photos with a library | missing | Ours. |
| Reminders | missing | Ours. |
| Freeform (infinite canvas) | missing | Ours. |
| Shortcuts app | missing | Ours. |
| App Store with install and updates | present | Zient Store installs and updates; the mechanism is the product. |

## Accounts and sync

| Feature | Status | Note |
| --- | --- | --- |
| iCloud Drive and Desktop sync | not possible on GNOME | Apple's service, closed. The alternative is our own sync or a third party's. |
| iCloud Photos | not possible on GNOME | Same. |
| Sign in with Apple | not possible on GNOME | Same. |
| Keychain | missing | Ours: GNOME Keyring is in the image; the front end and the sync story are ours. |
| Two-factor codes from the system | missing | Ours: an authenticator in the Passwords app. |
| Passkeys | missing | Ours: needs a platform authenticator in the image. |
| Account sign-in for Google, Microsoft, Exchange | unverified | GNOME Online Accounts is in the image; not exercised. |
| Backup of the whole system | missing | Ours: a settings pane over restic or borg. |
| Migration Assistant | missing | Ours: import from a Mac or a Windows machine. |

---

## The build order

The four cheapest and most visible first, then the rest:

1. Green light and double-click zoom — one piece of work, two behaviours.
2. Command instead of Control, as a scheme rather than a rebinding per app.
3. Quick Look on Space in the file manager.
4. Sheets as an emulation.

Then: Spotlight, Dock magnification and badges, column view and tags, the
Apple menu, Mission Control's per-app exposé, and the settings panes that are
ours.

## How a line moves

A line changes status only with evidence: a capture frame or a test, named in the
commit that changes it. This file is the only list of behaviours; the tokens file
holds the look's numbers and nothing that duplicates this.
