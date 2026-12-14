# The menu bar

The top bar is the first thing anyone sees, and macOS has had the same one since
1984: one bar, at the top, showing **the active application's name and its menus
at the left** and the clock and status items at the right
(`macos-study.md` §2.1, §5.3). GNOME draws it differently, and the difference is
not a matter of taste:

| what GNOME draws | what macOS draws | what we do |
|---|---|---|
| a pill with the workspace dots in the top-left corner | the application's name, in bold | the pill is hidden, the name takes its place |
| the clock in the middle of the bar | the clock at the right | the clock moves to the right of the bar |
| an opaque bar | a translucent bar over the desktop | the bar is drawn at 62% opacity |

`zient-menubar@zient` does those three things and adds nothing else. It is a
plain GNOME Shell extension (`mkosi.extra/usr/share/gnome-shell/extensions/`),
enabled by default in `/etc/dconf/db/local.d/10-zient-blur`, and it puts every
piece of furniture back where it found it when it is disabled: the pill is shown
again, the clock returns to the box and the index it came from, and the style
class is removed.

## What it can do, and what it cannot

The name in the corner is the application whose window has focus, from the
shell's own window tracker; with no window focused it reads `Zient`. The menu
holds the two commands the shell can perform for any application, **New Window**
and **Quit**, and both are disabled when there is no application to perform them
on.

Beside the name are **File** (New Window, Close Window) and **Window**
(Minimize, Zoom, Full Screen), each acting on the focused window. A menu with
nothing to act on is disabled rather than hidden, so the bar does not change
width as windows come and go.

**Edit** and **View** are built from the focused window's own actions, not from
a fixed list. A GTK 4 window publishes its actions over D-Bus
(`org.gtk.Actions`, at `/<app-id>/window/<n>`), so the bar asks what that window
has and offers exactly that: Edit from the standard text actions
(`text.undo`, `text.redo`, `clipboard.cut`, `clipboard.copy`, `clipboard.paste`,
`selection.select-all`), and View from the view actions our own windows publish
(`view-all`, `view-installed`, `view-updates`, `focus-search`).

An application that publishes neither gets neither menu. That is the same rule
as before, applied one step later: a menu item that does nothing is worse than a
menu that is not there, and the way to avoid both is to ask the window what it
can do rather than to guess. The application's *menu tree* (`org.gtk.Menus`) is
still not read: this is the actions behind it, which is what a menu needs to
work.

The bar's height stays whatever the shell theme sets. The study asks for 24px
(`macos-study.md` §5.3, tagged `[ح]`, our judgement); changing it changes every
status item's padding, so it is a change to make against a photograph, not
before one.

## Verification

The bar is drawn by the shell, which needs a booted session: no test on the
build machine can see it. What `tests/test_menubar.py` checks is every link
before that point, which is where the silent failures live: the metadata the
shell reads, a JavaScript file that parses, the stylesheet rule that makes the
bar translucent, the uuid in the enabled list next to Ubuntu's own, and the
Arabic catalogue compiled where the shell looks for it.

The photograph is the test that the bar is actually right, and `capture-screenshots.sh`
takes one of the top bar every run.
