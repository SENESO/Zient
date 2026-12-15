# The pointer: the contract

Every pointer behaviour a Mac has that we have been asked for, one row each.
This is a living file and not a finished list: it starts with the behaviours
the owner named and grows every time one is found, because a behaviour fixed in
passing is a behaviour nobody can check later. The count is deliberately not
stated here - the test checks the shape of each row, not how many there are.

A row says what it is, whether we have it, who owns it, and the frame that will
prove it.

Statuses are the same vocabulary as docs/menubar-spec.md: `done` needs a frame,
`built, unphotographed` means the code is in and no picture exists yet,
`missing` is ours to build, `partial` is done in some places and not others, and
`not possible` names the platform limit and the closest honest thing.

## The dock

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 1 | Magnification on hover: 1.4x peak, cosine falloff over three neighbours, the icon under the pointer staying under it | measured off the capture's dock; HIG, The Dock, on magnification | ours: zient-dock, 1.4x peak with cosine falloff | built, unphotographed | `dock-magnified.png` with the pointer on the strip |
| 2 | The icon bounces when an application launches | HIG, The Dock: an icon bounces while its application launches | ours: nothing | missing | two frames a fraction apart during a launch |
| 3 | Badges: an unread count on an icon | HIG, The Dock: badges carry an unread count or a status | ours: nothing; the count would come from the Unity launcher API | missing | a frame with a badge on a dock icon |
| 4 | Right-click an icon: Keep in Dock, Show in Finder, Quit | HIG, The Dock: an icon's menu offers Keep in Dock, Show in Finder, Quit | ours: nothing | missing | a frame with the icon's context menu open |
| 5 | Drag icons to reorder the dock | HIG, The Dock: icons are dragged to reorder | ours: nothing | missing | two frames, before and after a drag |
| 6 | Drop a file on an icon to open it with that application | HIG, The Dock: a file dropped on an icon opens with that application | ours: nothing | missing | a frame mid-drag with the target highlighted, then the window that opened |
| 7 | Minimise into the dock with the genie effect | HIG, The Dock: minimise uses the genie; Mutter has no genie animation and no plugin surface for window animations | needs a compositor that does not exist here | not possible | see below |
| 8 | Click to open or switch; click and hold to show the application's windows | HIG, The Dock: a click opens or switches, a press-and-hold lists the application's windows | ours: the click switches; the hold does nothing | partial | two frames: a click that switches, and a held click with the window list open |
| 9 | The separator and the trash at the right end | measured off the capture's dock: the separator and the Trash at the right end | ours: both, from run 161's frame onward | built, unphotographed | `2-desktop.png`, right end of the strip |
| 10 | Hiding the dock is an option | HIG, Dock: hiding the dock is a setting | ours: nothing | missing | two frames, dock shown and hidden |

## The pointer everywhere else

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 11 | Menus switch on hover while one is open, without a click | HIG, The menu bar: menus switch on hover while one is open | ours: our own menus only, and not yet | missing | a frame mid-hover with the second menu open |
| 12 | Option-click a status item for more information | HIG, The menu bar: Option-clicking a status item shows more information | ours: our own items only, and not yet | missing | a frame with the extra panel open after an Option-click |
| 13 | Double-click the title bar to zoom | HIG, Windows: a double-click on the title bar zooms | GNOME's own setting, already on | done by GNOME's own setting, unphotographed | two frames, before and after a double-click |
| 14 | Drag a window by any empty part of its toolbar | HIG, Windows: a window is dragged by the empty part of its title area | GTK, in the applications that use a header bar; our store window now drags from its toolbar and sidebar top | partial | a frame of a window moved by its toolbar |
| 15 | Natural scrolling with momentum | HIG, Trackpad: scrolling has momentum | GNOME and libinput, already on | done by setting, unphotographed | not a still: a recorded clip of a scroll |
| 16 | Right-click context menus everywhere | HIG, Menus: a context menu is available on the things a window shows | the applications | partial | a frame of a context menu in a window |
| 17 | The cursor changes for what is under it | HIG, Pointers: the pointer changes to show what a click will do | GTK and the cursor theme | partial | a frame with the resize cursor over an edge |
| 18 | Hot corners | HIG, Desktop: hot corners run an action | GNOME, already available as a setting | done by setting, unphotographed | two frames, pointer in the corner and the overview open |
| 19 | Spring-loaded folders while dragging a file | HIG, Finder: spring-loaded folders open under a held drag; GNOME Files has no plugin surface for drag behaviour | not possible in GNOME Files; our own file manager could, and it is a drag-motion timer on a folder row | not possible in GNOME Files | see below |
| 20 | Space for Quick Look | HIG, Quick Look: Space previews the selection; Nemo already binds Space to its previewer | unverified against the file manager we are shipping today | unverified | a frame of a preview after pressing Space |
| 21 | Click-through: the first click on a background window activates it and does not press the control under the pointer | HIG, Windows: the first click on a background window activates it and does not press what is under the pointer; Mutter activates and delivers in one click | not possible without a compositor change | not possible | see below |

## What the platform will not do, and what the closest honest thing is

**7. The genie.** GNOME's minimise animation is Mutter's own: the window scales
and fades toward the overview. A genie - the window narrowing into the dock
icon with a wavering edge - is drawn by the compositor, and Mutter has no genie
animation and no plugin surface for window animations. Getting one means either
patching and maintaining a fork of Mutter, or compositing our own session, and
both are a different project from a distribution. The closest honest thing is
Mutter's own minimise, which does travel toward the icon, and the row stays
`not possible` until someone decides a forked compositor is worth it.

**19. Spring-loaded folders.** Opening a folder because a dragged file is held
over it for a moment needs the file manager to implement it. GNOME Files does
not, and it has no plugin surface for drag behaviour. Our own file manager could
- the hook is a drag-motion timer on a folder row - and that is the honest path,
not a shell-level trick.

**21. Click-through.** macOS does not deliver a click to a control in a window
that is not focused; the click focuses the window and stops. Mutter does the
opposite: a click on an inactive window is delivered to whatever is under the
pointer as well as raising the window. There is no setting for it. Changing it
means changing Mutter's event delivery, which is a compositor change and not a
configuration one. This row is here because the difference is small in a list
and enormous in the hand.

## The one row that has to be checked before it is claimed

**20. Space for Quick Look.** GNOME Files may already preview a selected file
with Space, through Sushi. If it does, this row becomes a setting and a check.
If it does not, there is no supported way to bind Space inside Files, and a
shell-level grab would also swallow Space while renaming a file or typing in a
search field - which is the kind of fragile thing this project has already paid
for twice. It stays `unverified` until someone presses Space in a real session
and photographs the result.

## More of the pointer, added as they were found

| # | what | source | ours today | status | how it is photographed |
| --- | --- | --- | --- | --- | --- |
| 22 | Resize a window from any edge or corner, the cursor changing on each | HIG, Windows: a window resizes from any edge or corner and the pointer says which | Mutter and GTK | done by the platform, unphotographed | Mutter and GTK |
| 23 | Scrollbars that appear while scrolling and fade instead of sitting there | HIG, Scroll bars: the bar appears while scrolling and fades when it is not needed | GTK's overlay scrolling plus our theme | partial | GTK's overlay scrolling plus our theme |
| 24 | The green button means full screen, with Tile Left and Tile Right beside it, and no window snapping anywhere | HIG, Windows: the green button offers full screen and the two tiles, and windows do not snap to edges | ours, plus a Mutter setting | missing | ours, plus a Mutter setting |
| 25 | Cmd-Tab between applications, Cmd-backtick between one application's windows | HIG, Keyboard: Command-Tab between applications, Command-backtick between one application's windows | blocked on the Cmd keymap decision | missing | blocked on the Cmd keymap decision |
| 26 | Mission Control, Spaces, and the gestures between them | HIG, Mission Control and Spaces, and the gestures between them | GNOME's overview and Mutter | done by the platform, unphotographed | GNOME's overview and Mutter |
| 27 | Force Quit: a list of running applications with one that has stopped responding | HIG, Force Quit: a list of running applications, one of them marked as not responding | ours, no base | missing | ours, no base |
| 28 | Drag and drop between two applications | HIG, Drag and drop between applications | GTK's drag and drop | done by the platform, unphotographed | GTK's drag and drop |
| 29 | Double-click selects a word, triple-click selects a line, the caret behaving as it does on a Mac | HIG, Text: double-click selects a word, triple-click selects a line, and the caret moves as it does on a Mac | GTK's text widgets | done by the platform, unphotographed | GTK's text widgets |
| 30 | Rubber-band selection in the file manager | HIG, Finder: a selection rectangle over the icons | GNOME Files | done by the application, unphotographed | GNOME Files |
| 31 | Tooltip delay, and menus that open with an animation rather than appearing | HIG, Tooltips and menus: a delay before a tooltip, and menus that open rather than appear | GTK and GNOME's own menus | partial | GTK and GNOME's own menus |
| 32 | Right-click on the desktop itself | HIG, Desktop: the desktop itself has a context menu | ding | done by the extension, unphotographed | ding |
| 33 | The dock's right-click menu, its autohide, and the animation that brings it back | HIG, Dock: the dock's own menu, its autohide, and the animation that brings it back | ours | missing | ours |
| 34 | An inactive window's buttons go grey and its title dims | measured off the capture: an inactive window's buttons grey and its title dims | the GTK theme's backdrop state | partial | the GTK theme's backdrop state |
| 35 | Every dock tile is the same squircle plate at the same size, whatever the application | measured off the reference dock at 2x: every tile is a plate of the same silhouette and size, the phone and camera included, because the system masks them rather than each app drawing its own | measured on the guest frame at y=752: six tiles are 48x48 with a filled fraction of 0.90, which is a squircle; the file manager's tile is 42x42 at 0.961, its own artwork unmasked, and the trash is a bare glyph with no plate. The mask has to be applied by the dock, not left to each icon's artwork | partial | `2-desktop.png`, the dock at 4x, with each tile's size and filled fraction printed beside it |
