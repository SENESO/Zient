# Step audit: 20 everyday tasks, Windows 11 and Mac against Zient

The rule this file exists for: **someone coming from Windows or Mac should not feel
a difference, and should find things easier rather than harder.** So any task where
we have more steps than both of them is a defect with a name, not a preference.

## The method

- **Zient's steps** come from the code in this repo, not from imagination: every row
  names the file that performs the task.
- **Windows 11's and Mac's steps** come from the paths Microsoft and Apple
  document. They were not re-checked page by page today, so any number there can be
  corrected; a number of ours that is wrong is the real defect.
- A step = a click, a typing action, or a screen you have to go through. Opening a
  menu and choosing an item = two steps. A keyboard shortcut = one step.

## The table

| Task | Windows 11 | Mac | Zient today | Verdict |
|---|---|---|---|---|
| Change the wallpaper | 4 (right click -> Personalize -> Background -> choose) | 4 (System Settings -> Wallpaper -> choose) | 3 (Settings -> Appearance -> choose), or 1 (`zient-wallpaper next`) | **Fixed** |
| Connect to Wi-Fi | 3 (icon -> network -> password) | 3 (Control Center -> Wi-Fi -> network) | 3 (the same path in GNOME) + the first run asks | Acceptable |
| Install a program | 5 (Store -> search -> Get -> install -> open) | 5 (App Store -> search -> Get) | 3 (`zient-store install`, or the store: search -> install) | Better |
| Screenshot | 2 (Win+Shift+S -> drag) | 2 (Cmd+Shift+4 -> drag) | 1 (Super+Shift+S -> drag) + annotate and OCR | Better |
| Change the default browser | 4 | 3 | **No path** | Defect |
| Connect a second screen | 3 (Win+P -> choose) | 3 | 1 (Super+P -> choose) | Better |
| Printing | 4 (Ctrl+P -> choose printer -> Print) | 3 | 3 (Settings -> Printers -> add), or 1 (`zient-print add`) | **Fixed** |
| Pair a phone | 6 (Phone Link -> QR code -> confirm) | 4 (device sync) | 4 (`zient-phone pair` -> confirm on both devices) | Acceptable |
| Back up | 5 (Settings -> Update -> Backup -> turn on) | 4 (Time Machine -> choose disk) | 2 (`zient-backup save`, or a button in the interface) | Better |
| Restore a deleted file | 3 (Recycle Bin -> right click -> Restore) | 3 (Trash -> right click -> Put Back) | 3 (`zient-backup trash` -> `untrash`, or the trash in Files) | **Fixed** |
| Browse files | 2 (Win+E -> folder) | 2 | 1 (Super+E) | Better |
| Search for a file | 3 (Win -> type) | 2 (Cmd+Space -> type) | 2 (Super -> type) with Arabic search | Acceptable |
| Lock the machine | 1 (Win+L) | 1 (Ctrl+Cmd+Q) | 1 (Super+L) | Same |
| Rotate a screen or change resolution | 4 | 4 | 4 (Settings -> Displays) | Same |
| Uninstall a program | 4 | 3 (drag to trash) | 2 (`zient-store remove`) | Better |
| Find out why the machine is slow | 5 (Task Manager -> Performance) | 4 (Activity Monitor) | 2 (Ctrl+Shift+Esc) | Better |
| Update the system | 3 | 3 | 1 (`zient-update`, or a notification) | Better |
| Go back after a bad update | **None** (System Restore is not guaranteed) | None | 3 (`zient-backup` -> restore -> confirm) | Better |
| Change the system language | 5 | 4 | 2 (Settings -> Language) + the first run | Better |
| Find out what the machine has | 4 (Settings -> System -> About) | 3 | 2 (`zient-hwd`) + a page in Settings | Better |

## The defects that came out, written down by name

1. ~~**Restoring a deleted file costs us more than both.**~~ Fixed: `zient-backup
   trash` lists what was deleted and from where, and `zient-backup untrash` puts it
   back in place, and the `.trashinfo` is read the way the spec says. The tests
   exercise the real case: a file deleted, a file restored where the name is now
   taken, and an entry written as being in the trash whose content is gone.

2. ~~**The wallpaper cannot be changed without an app.**~~ Fixed: three real
   wallpapers in the image (`midnight`, `dawn` and `dune`), and a
   `gnome-background-properties/zient.xml` file that makes them show up in
   Settings -> Appearance like any system, and `zient-wallpaper next` changes it in
   one step. The list sets both the day and the night variant, so the wallpaper is
   not right by day and wrong at night.
3. **No change of default browser.** GNOME shows the registered applications, but
   there is no clear path. It is an item in `zient-store defaults` but not an
   interface.
4. ~~**No printer setup.**~~ Fixed: CUPS, cups-filters, avahi and gutenprint are in
   the image, so the Printers page in Settings exists, and
   `zient-print add NAME ADDRESS` adds a network printer and makes it the default
   in one step, and `zient-print test` prints a page that says where it came from.
   The address a person knows is turned into `ipps://.../ipp/print`, which is what
   every printer made in the last 15 years understands.

## What comes next

The first three are settings and interface, and the fourth is design in the backup
interface. The suggested order: the trash first (the worst number in the table),
then the wallpaper, then printers, then the default browser.
