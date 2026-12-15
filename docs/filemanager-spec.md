# The file manager: the checklist it has to pass

The decision: Zient ships its own file manager, and `io.zient.Files` becomes
the default once every row below is green. Nautilus stays the default until
then, and no half-window appears in a frame.

This is a living file like the other two contracts. A row is `done` only when a
frame shows it; `missing` is ours to build; `costly` is ours to build and named
with what it costs; `not possible` names the platform limit and the closest
honest thing. The test checks each row's shape, not how many there are.

## What exists today, before a single row is green

`io.zient.Files` is not a file manager and has never been one. It is two
programs: `zient-files-gui` (5 KB, GTK4 + libadwaita, Python) and
`zientfiles.py` (15 KB). Its job is to open a `.deb`, `.apk`, `.flatpakref`,
`.appimage` or `.exe` and say whether it will run on this machine, and to offer
the Install button. It reads control files, resolves dependencies and finds
recipes. It does not list a directory, navigate, copy, move or preview anything.

So the honest word is: a stub, with a real piece of logic inside it that is
worth keeping and is not a file manager. Every row below starts at `missing`.

## The checklist

| # | what | status | how it is photographed |
| --- | --- | --- | --- |
| 1 | One window, one toolbar, the title in it, traffic lights at the reference's position | missing | a frame of the window, measured against the Golden Gate capture |
| 2 | A sidebar with Favourites and Locations, its width from the reference | missing | the same frame, sidebar visible |
| 3 | Icon (grid) view | missing | a frame of a folder in icon view |
| 4 | List view with sortable columns and per-column widths | missing | a frame of the same folder in list view, sorted by size |
| 5 | Column view: a browser that opens a folder in the next column | missing | a frame with three columns deep |
| 6 | Quick Look on Space, using our own previewer | missing | a frame of a preview over the file list |
| 7 | Drag and drop inside the window: move and copy with the right modifier | missing | two frames, before and after a drop |
| 8 | Drag and drop between two applications | missing | a frame mid-drag into another window |
| 9 | Drop a file onto a folder to move it in | missing | a frame of the highlighted folder before the drop |
| 10 | Spring-loaded folders while dragging | missing | a clip: the folder opening under a held drag |
| 11 | Tags: colour tags on files, editable, searchable | costly | a frame of the tag menu and one of a tagged file |
| 12 | Cmd-Delete moves the selection to the Trash | missing | a frame after the keystroke with the item gone and the trash full |
| 13 | Breadcrumb path in the toolbar, clickable | missing | a frame with the path in the toolbar |
| 14 | Search: live, scoped to the folder, with a scope bar | costly | a frame of results with the scope control |
| 15 | Rename in place on Return, with the extension rule | missing | a frame of the name field open |
| 16 | New Folder, Duplicate, Compress, in a menu and on the keyboard | missing | a frame of the menu and one of a compressed file |
| 17 | Get Info: a panel with size, kind, dates, permissions | missing | a frame of the info panel |
| 18 | Sort and arrange menus, and the view remembering its sort per folder | missing | two frames of two folders with different sorts |
| 19 | Hidden files toggle | missing | two frames, one with hidden files shown |
| 20 | A status line with the item count and free space | missing | a frame with the status line |
| 21 | The Trash, with Put Back | missing | a frame of the Trash and one after Put Back |
| 22 | Tabs and new windows, Cmd-T and Cmd-N | missing | a frame with two tabs |
| 23 | Keyboard navigation: arrows, type-to-select, Cmd-Up to the enclosing folder | missing | a frame with a selection made by typing |
| 24 | Right-click context menus everywhere, including empty space | missing | a frame of the menu on empty space |
| 25 | Rubber-band selection and multiple selection | missing | a frame with a selection rectangle over icons |
| 26 | Removable media and network locations (SMB) | costly | a frame with a mounted volume in the sidebar |
| 27 | Cloud locations (Google Drive and the like) | not possible | nothing to photograph: the reason is below |
| 28 | The window's inactive state: greyed buttons, dimmed title | missing | two frames, focused and not |

## What the costly rows cost

**11. Tags.** A tag is metadata that has to live somewhere the file manager can
read after a reboot: the filesystem's extended attributes are the only place
that survives a move without a database, and they do not survive a copy to a
filesystem that lacks them. Either way we own the store, the editor, the search
integration and the migration when a file leaves. That is a week of work, not a
row in a menu, and it is why it is `costly` rather than `missing`.

**14. Search.** A live scoped search is either a walk of the tree (slow, honest,
no index) or an index we maintain. GNOME's own search backend is Tracker, which
we do not ship and would have to. Starting with the walk and saying so is the
honest first version.

**26. Network locations.** SMB and the rest come through gvfs, which is present
because Nautilus uses it. Mounting, unmounting and the failure states are the
work; the protocol is not.

**27. Cloud locations.** Google Drive in Finder is an Apple service integration.
On Linux it exists as a gvfs backend for some providers, with an OAuth flow that
needs an application registration per provider and a token store we would have
to own. Not possible without becoming a registered client of each service, and
that is a business decision rather than a code one. The honest closest thing is
a WebDAV or SMB location the user configures.

## Why this is the right fight

Every row above is a fight against Nautilus rather than a change to it: its
toolbar is two rows, its column view does not exist, its tags do not exist, and
its drag behaviour is not extensible. Patching it means carrying the patch
through every GNOME update for the life of the distribution, which is the kind
of debt that ends with a system nobody can upgrade. Our own window is more work
once and no debt afterwards.
