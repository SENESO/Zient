# The pointer: the contract

Every pointer behaviour a Mac has that we have been asked for, one row each.
The list the owner gave had twenty items; this file has twenty-one, because
click-through is the one he did not name and it belongs here. A row says what
it is, whether we have it, who owns it, and the frame that will prove it.

Statuses are the same vocabulary as docs/menubar-spec.md: `done` needs a frame,
`built, unphotographed` means the code is in and no picture exists yet,
`missing` is ours to build, `partial` is done in some places and not others, and
`not possible` names the platform limit and the closest honest thing.

## The dock

| # | what | status | who | how it is photographed |
| --- | --- | --- | --- | --- |
| 1 | Magnification on hover: 1.4x peak, cosine falloff over three neighbours, the icon under the pointer staying under it | built, unphotographed | ours: zient-dock | `dock-magnified.png` with the pointer on the strip |
| 2 | The icon bounces when an application launches | missing | ours, no base | two frames a fraction apart during a launch |
| 3 | Badges: an unread count on an icon | missing | ours; the count comes from the Unity launcher API | a frame with a badge on a dock icon |
| 4 | Right-click an icon: Keep in Dock, Show in Finder, Quit | missing | ours | a frame with the icon's context menu open |
| 5 | Drag icons to reorder the dock | missing | ours | two frames, before and after a drag |
| 6 | Drop a file on an icon to open it with that application | missing | ours | a frame mid-drag with the target highlighted, then the window that opened |
| 7 | Minimise into the dock with the genie effect | not possible | needs a compositor that does not exist here | see below |
| 8 | Click to open or switch; click and hold to show the application's windows | partial | ours | two frames: a click that switches, and a held click with the window list open |
| 9 | The separator and the trash at the right end | built, unphotographed | ours | `2-desktop.png`, right end of the strip |
| 10 | Hiding the dock is an option | missing | ours | two frames, dock shown and hidden |

## The pointer everywhere else

| # | what | status | who | how it is photographed |
| --- | --- | --- | --- | --- |
| 11 | Menus switch on hover while one is open, without a click | missing | ours, our own menus only | a frame mid-hover with the second menu open |
| 12 | Option-click a status item for more information | missing | ours, our own items only | a frame with the extra panel open after an Option-click |
| 13 | Double-click the title bar to zoom | done by GNOME's own setting, unphotographed | GNOME | two frames, before and after a double-click |
| 14 | Drag a window by any empty part of its toolbar | partial | GTK, in applications that use a header bar | a frame of a window moved by its toolbar |
| 15 | Natural scrolling with momentum | done by setting, unphotographed | GNOME and libinput | not a still: a recorded clip of a scroll |
| 16 | Right-click context menus everywhere | partial | the applications | a frame of a context menu in a window |
| 17 | The cursor changes for what is under it | partial | GTK and the cursor theme | a frame with the resize cursor over an edge |
| 18 | Hot corners | done by setting, unphotographed | GNOME | two frames, pointer in the corner and the overview open |
| 19 | Spring-loaded folders while dragging a file | not possible in GNOME Files | needs a file manager of our own | see below |
| 20 | Space for Quick Look | unverified | GNOME Files, if it has it | a frame of a preview after pressing Space |
| 21 | Click-through: the first click on a background window activates it and does not press the control under the pointer | not possible | Mutter activates and delivers in one click | see below |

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
