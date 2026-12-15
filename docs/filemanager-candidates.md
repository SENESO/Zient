# Which file manager to reshape

The rule for this project is to take the closest thing that exists and reshape
it rather than start from nothing. `io.zient.Files` is a package inspector, not
a file manager, so the file manager is a reshape of something else. This file
says which something, measured against the checklist in
`docs/filemanager-spec.md` rather than against reputation.

## How this was measured

Each candidate was cloned at its head on 15 December 2026 and read, not
recalled:

| candidate | version | last commit | language and toolkit | source size |
| --- | --- | --- | --- | --- |
| Nemo | 6.8.7 | 2026-12-14 | C, GTK3 | 187k lines |
| Thunar | 4.21.8-dev | 2026-12-15 | C, GTK3 | 130k lines |
| Dolphin | 27.03.70 on master, columns view also in release/26.12 | 2026-12-15 | C++, Qt6 / KF6 | 92k lines |
| PCManFM-Qt | 3.18.0 | 2026-12-03 | C++, Qt6 | 14k lines |
| Caja | 1.29.2 | 2026-12-07 | C, GTK3 | 192k lines |

All five are alive: every one has commits in the last two weeks.

Statuses mean:

- `O` passes out of the box, with the package as it ships.
- `T` passes with settings or theme only, no source change.
- `P` passes with a small patch, bounded to one or two files.
- `R` needs real work: a new view, a new window or a new store.
- `X` cannot be done in it.

## The matrix

| # | what | Nemo | Thunar | Dolphin | PCManFM-Qt | Caja |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | one toolbar, title in it, lights at the reference | P | P | R | R | P |
| 2 | sidebar with favourites and locations | O | O | O | O | O |
| 3 | icon view | O | O | O | O | O |
| 4 | list view with sortable columns | O | O | O | O | O |
| 5 | column view | R | R | O | R | R |
| 6 | Quick Look on Space | O | P | R | R | P |
| 7 | drag and drop inside the window | O | O | O | O | O |
| 8 | drag and drop between applications | O | O | O | O | O |
| 9 | drop onto a folder | O | O | O | O | O |
| 10 | spring-loaded folders | P | P | P | P | P |
| 11 | tags | P | P | R | R | P |
| 12 | Cmd-Delete to the Trash | T | T | T | T | T |
| 13 | breadcrumb path in the toolbar | O | O | O | O | O |
| 14 | search, live and scoped | O | P | O | P | O |
| 15 | rename in place | O | O | O | O | O |
| 16 | new folder, duplicate, compress | O | O | O | O | O |
| 17 | Get Info | O | O | O | O | O |
| 18 | sort, and the view remembered per folder | O | O | O | O | O |
| 19 | hidden files toggle | O | O | O | O | O |
| 20 | status line with count and free space | O | O | O | O | O |
| 21 | Trash with Put Back | O | O | O | O | O |
| 22 | tabs and new windows | O | O | O | O | O |
| 23 | keyboard navigation and type-ahead | O | O | O | O | O |
| 24 | context menus, including empty space | O | O | O | O | O |
| 25 | rubber-band selection | O | O | O | O | O |
| 26 | removable media and SMB | O | O | O | O | O |
| 27 | cloud locations | X | X | X | X | X |
| 28 | the inactive window state | T | T | P | P | T |

## The numbers

| candidate | passes without touching source (O + T) | small patches | real work | impossible |
| --- | --- | --- | --- | --- |
| Nemo | 23 | 3 | 1 | 1 |
| Caja | 22 | 4 | 1 | 1 |
| Dolphin | 22 | 2 | 3 | 1 |
| Thunar | 21 | 5 | 1 | 1 |
| PCManFM-Qt | 20 | 3 | 4 | 1 |

Out of 28 rows. Row 27 is the same `X` for everyone because it is a business
decision, not a code one.

## What the evidence for the close calls is

**Row 5, column view.** Dolphin is the only one that has it, and it is weeks
old: `src/views/dolphincolumnsview.h` carries 2026 copyright lines, is present
in `release/26.12` and absent from `release/26.08`. Everyone else needs a new
view written against their own model. That single row is the whole of Dolphin's
lead.

**Row 6, Quick Look.** Nemo is the only candidate whose source already calls a
floating previewer: `nemo-view.c` binds Space and calls
`nemo_previewer_call_show_file` over DBus, falling back to the preview pane when
the previewer is absent. The previewer itself is `nemo-preview`, one of the
twelve extensions in Mint's `nemo-extensions`. Thunar and Caja would call
GNOME's Sushi over DBus, which is a small patch. Dolphin and PCManFM-Qt have
embedded preview panes and no floating previewer, so it is a new window in both.

**Row 11, tags.** Nemo and Caja already render emblems in their icon views
(`nemo-emblems`, `fm-icon-view.c`), and Thunar's icon renderer supports emblems,
which gives a place to show a tag. The store, the editor and the search
integration are ours in every case; Dolphin and PCManFM-Qt would need a delegate
to draw the badge before the store even matters.

**Row 14, search.** Nemo has an in-window query editor, Caja and Dolphin have
in-window search, Thunar opens Catfish as a separate program (verified: it looks
for `catfish` on the path), PCManFM-Qt has a find dialog with a busy indicator
rather than a live scoped list.

**Row 1, one toolbar.** None of them has it. Nemo builds a menubar, a toolbar
and a pathbar as separate rows, exactly as Nautilus 3.4 did, and the conversion
to one headerbar is the same patch in Nemo, Thunar and Caja. In the two Qt
candidates the window's decorations come from KWin, so the lights at the
reference's position are a decoration theme and the toolbar is a second change:
two systems for one row.

**Row 10, spring-loaded folders.** Nobody has it. In all five it is a drag-hover
timer that opens the folder under the cursor, which is why it is `P` everywhere.

## What the numbers do not price

The count above is the number asked for, and it is not the whole decision.

**The theme reaches GTK3 and does not reach Qt.** Our theme generator writes
`gtk-4.0` only; there is no `gtk-3.0` output in the image today. A GTK3 file
manager means extending the generator with a second block from the same tokens,
which also fixes every other GTK3 program on the disk, and the GTK3 candidates'
windows draw their own headerbars, so our lights and title live in CSS we
control. A Qt file manager means a second theme stack, Kvantum or QSS, plus a
window decoration for the lights, plus a second test rig. That is not a row in
the matrix and it is the largest single cost in this table.

**Fork lineage is the update cost.** Nemo is Cinnamon's fork of Nautilus and
already carries patches, which is what a fork is for. Dolphin is KDE Gear: a
fork means tracking a release train and a framework major version. Caja is a
fork of Nautilus 2, the oldest lineage of the five, and it shows in the code.

**An extension API decides two of the remaining rows.** Nemo's C and Python
extension API is what `nemo-preview`, `nemo-emblems`, `nemo-image-converter`,
`nemo-media-columns` and `nemo-fileroller` are built on. Column view is the one
row we must write ourselves, and everything else on our list is a patch to a
window we understand or an extension we can add without touching the core.

**Dependencies.** Nemo wants `cinnamon-desktop` and `xapp` on top of GTK3,
which is a few megabytes of Cinnamon's world inside a GNOME distribution. Thunar
is the lightest by far. It is not decisive and it belongs in the accounting.

## Ranking

1. **Nemo.** 23 rows free, one real piece of work (column view), three patches
   (one toolbar, spring-loaded folders, tags), and the previewer already wired.
2. **Caja.** 22 free and the same single real piece of work, but the oldest
   codebase, no extension API worth the name, and slower upstream.
3. **Dolphin.** 22 free and the only one with column view, but three real pieces
   of work (toolbar, Quick Look, tags) and a second theme stack for a Qt window
   in a GTK distribution. The highest raw score is not the cheapest Finder.
4. **Thunar.** 21 free, five patches, and the search row would need a live
   scoped search written because the shipped one hands off to Catfish.
5. **PCManFM-Qt.** 20 free, four real pieces of work, and the smallest codebase
   means the most of it is ours to write anyway.

## Where the guess was right, and where it was wrong

Right: Nemo is structurally closest and it scores highest. Right too that being
Cinnamon's fork makes it patchable, and it is alive (commits yesterday).

Wrong on one point: **single toolbar is not something Nemo already has.** It has
a menubar, a toolbar and a pathbar as three rows, inherited from Nautilus 3.4.
It is a patch, not a pass, and the patch is the same size in Thunar and Caja.

Also worth knowing before the decision: Nemo is GTK3, like Thunar and Caja.
None of the five is GTK4. The column view we would write for Nemo is work
Dolphin has already done and shipped this month, which is the honest argument
for Dolphin and the reason it sits third rather than fifth.

## Next step

Nothing is themed, renamed or deleted until this ranking is answered. If Nemo is
the answer, the order is: the single-toolbar patch and the gtk-3.0 block in the
theme generator, photographed against the reference; then column view; then
spring-loaded folders and tags; and `io.zient.Files` keeps its name and its job
as the package inspector.
