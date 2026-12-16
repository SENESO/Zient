# The file manager: the checklist it has to pass

> **Superseded on 16 December 2026.** The paragraph below - that
> `io.zient.Files` becomes the default file manager once every row here is
> green - no longer stands. One machine has one file manager and it is
> Nautilus, which is also what macOS does with Finder; `io.zient.Files` keeps
> its name and its job as the package inspector, the application that opens a
> `.deb`, `.exe`, `.apk`, `.flatpakref` or `.appimage` and says whether it will
> run. The current answer lives in `docs/filemanager-candidates.md`, under
> "Next step", and in the comment at the top of
> `mkosi.extra/etc/dconf/db/local.d/20-zient-desktop`, which is the file that
> actually sets the desktop's favourite applications.
>
> What is kept here is the reasoning and the checklist. The rows below are
> still the definition of a file manager, and they are what a future decision
> would be measured against; they are simply no longer a promise that we build
> one.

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

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | One window, one toolbar, the title in it, traffic lights at the reference's position | measured off the Golden Gate capture: one toolbar row, the title in it, the lights at 14 diameter with centres 23 apart | nothing of ours; GNOME Files ships today with a two-row toolbar | missing | a frame of the window, measured against the Golden Gate capture |
| 2 | A sidebar with Favourites and Locations, its width from the reference | measured off the capture: sidebar 158 wide with Favourites and Locations above the list | nothing of ours; Nemo's sidebar has the same shape, per the candidates doc | missing | the same frame, sidebar visible |
| 3 | Icon (grid) view | HIG, Finder: icon view with a grid the user can size | Nemo covers it (candidates doc) | missing | a frame of a folder in icon view |
| 4 | List view with sortable columns and per-column widths | HIG, Finder: list view with sortable columns and per-column widths | Nemo covers it | missing | a frame of the same folder in list view, sorted by size |
| 5 | Column view: a browser that opens a folder in the next column | HIG, Finder: column view opens each folder in the next column; Nemo has no column view, Dolphin does | nothing of ours; Dolphin's column view is the one real temptation in the candidates doc | missing | a frame with three columns deep |
| 6 | Quick Look on Space, using our own previewer | HIG, Quick Look: Space previews without opening; Nemo already binds Space to its own previewer | nothing of ours; Nemo's binding is what makes it the base | missing | a frame of a preview over the file list |
| 7 | Drag and drop inside the window: move and copy with the right modifier | HIG, Finder: drag inside the window moves, Option-drag copies | Nemo covers the move and the modifier | missing | two frames, before and after a drop |
| 8 | Drag and drop between two applications | HIG, Finder: drag between applications | Nemo covers it through the toolkit's drag payload | missing | a frame mid-drag into another window |
| 9 | Drop a file onto a folder to move it in | HIG, Finder: a file dropped on a folder moves into it | Nemo covers it | missing | a frame of the highlighted folder before the drop |
| 10 | Spring-loaded folders while dragging | HIG, Finder: spring-loaded folders; GNOME Files cannot, Nemo cannot without our own timer | nothing of ours; the hook is a drag-motion timer on a folder row | missing | a clip: the folder opening under a held drag |
| 11 | Tags: colour tags on files, editable, searchable | HIG, Finder: colour tags, editable and searchable | nothing of ours; the store would have to be extended attributes we own | costly | a frame of the tag menu and one of a tagged file |
| 12 | Cmd-Delete moves the selection to the Trash | HIG, Finder: Command-Delete moves the selection to the Trash | Nemo covers it | missing | a frame after the keystroke with the item gone and the trash full |
| 13 | Breadcrumb path in the toolbar, clickable | measured off the capture: the path sits in the toolbar and each segment is clickable | Nemo has a path bar; its position in the toolbar is ours to set | missing | a frame with the path in the toolbar |
| 14 | Search: live, scoped to the folder, with a scope bar | HIG, Finder: live search scoped to the folder, with a scope bar | nothing of ours; GNOME's backend is Tracker, which we do not ship | costly | a frame of results with the scope control |
| 15 | Rename in place on Return, with the extension rule | HIG, Finder: Return renames in place, with the extension rule | Nemo covers it | missing | a frame of the name field open |
| 16 | New Folder, Duplicate, Compress, in a menu and on the keyboard | HIG, Finder: New Folder, Duplicate, Compress in the menu and on the keyboard | Nemo covers most of it | missing | a frame of the menu and one of a compressed file |
| 17 | Get Info: a panel with size, kind, dates, permissions | HIG, Finder: Get Info opens a panel with size, kind, dates and permissions | Nemo has a properties dialog; the panel is ours to shape | missing | a frame of the info panel |
| 18 | Sort and arrange menus, and the view remembering its sort per folder | HIG, Finder: sort and arrange menus, remembered per folder | Nemo remembers sort per folder | missing | two frames of two folders with different sorts |
| 19 | Hidden files toggle | HIG, Finder: hidden files toggle | Nemo covers it | missing | two frames, one with hidden files shown |
| 20 | A status line with the item count and free space | measured off the capture: a status line with the item count and the free space | Nemo has a status bar | missing | a frame with the status line |
| 21 | The Trash, with Put Back | HIG, Finder: the Trash, with Put Back | Nemo covers it | missing | a frame of the Trash and one after Put Back |
| 22 | Tabs and new windows, Cmd-T and Cmd-N | HIG, Finder: tabs and new windows on Command-T and Command-N | Nemo covers tabs | missing | a frame with two tabs |
| 23 | Keyboard navigation: arrows, type-to-select, Cmd-Up to the enclosing folder | HIG, Finder: arrows, type-to-select, Command-Up to the enclosing folder | Nemo covers it | missing | a frame with a selection made by typing |
| 24 | Right-click context menus everywhere, including empty space | HIG, Finder: context menus everywhere, including on empty space | Nemo covers it | missing | a frame of the menu on empty space |
| 25 | Rubber-band selection and multiple selection | HIG, Finder: rubber-band selection | Nemo covers it | missing | a frame with a selection rectangle over icons |
| 26 | Removable media and network locations (SMB) | HIG, Finder: removable media and network locations; gvfs carries the protocols | nothing of ours; mounting, unmounting and the failure states are the work | costly | a frame with a mounted volume in the sidebar |
| 27 | Cloud locations (Google Drive and the like) | HIG, Finder: iCloud and other cloud locations are a service integration Apple owns | nothing, and not possible without becoming a registered client of each provider | not possible | nothing to photograph: the reason is below |
| 28 | The window's inactive state: greyed buttons, dimmed title | measured off the capture: the inactive window's buttons grey and its title dims | nothing of ours | missing | two frames, focused and not |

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
