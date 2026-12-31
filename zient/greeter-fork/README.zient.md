# What we changed in cosmic-greeter

Their greeter is the program that already draws on this machine at login, in the
session that exists at login. A second program beside it fought that session for
four runs and never presented a frame. So the screen is theirs, forked, and the
only thing we replaced is what it draws.

Upstream: <https://github.com/pop-os/cosmic-greeter>, commit
`55719f95d277c1b2b00aee866dd4aa7ef2fb193e` (2026-12-22). The `UPSTREAM` file in
this directory records it.

Licence: GPL-3.0-only, as upstream. Every file keeps its own `SPDX-License-Identifier`
header and the `LICENSE` beside this file is theirs, unmodified. This directory
is GPL-3.0-only. `zient/` outside it stays ours. The repository's
`THIRD-PARTY.md` lists it.

## The diff

One file: `src/greeter.rs`, inside `fn menu()` (and the two places that size the
menu's surface). Everything else is upstream, byte for byte: `src/main.rs`,
`src/locker.rs`, `src/common.rs`, the daemon, the config crate, the session and
compositor path, and the lock screen are untouched.

What changed, in order:

1. **The card is gone.** Upstream builds a rounded panel 866 wide, holding a left
   column (time, divider, network and battery, divider, buttons) beside a right
   column (user, name, password). We draw on the whole screen instead: no panel,
   no border, no box. `menu()` now composes three clusters over the wallpaper.
2. **The left column is split into three.** The clock, the status cluster
   (network, battery) and the button row are returned separately instead of
   stacked, so each can be placed on its own edge.
3. **The top edge** carries the date and the time in the middle of the screen and
   the cluster on the right. The clock is their own time widget, the one their
   lock screen draws, so the two screens read as one design; a spacer the
   cluster's own width sits on the left so the clock is centred on the screen
   rather than on the space the cluster leaves. The cluster keeps only what a
   login screen needs - accessibility, keyboard layout, restart, power - and the
   battery is drawn only when the machine has one, which is asked of the kernel
   rather than of the percentage, because their daemon reports a zero-percent
   battery on a machine that has none. The network indicator is drawn as a button
   of the same shape and size as the rest of the row, since in their code it is a
   status glyph and arrived as a bare mark beside a row of round buttons.
4. **The bottom edge** carries the person and the way in, centred: their existing
   user picture, name, username field, password field, caps-lock notice, error,
   spinner and PAM notices, all from upstream's own code, unchanged. An account
   with no picture gets its initials in a circle instead of an empty box.
5. **The menu surface is the output**, not an 866-wide strip 32 pixels down, so
   the clock and the person can reach the screen's own edges. Its position is
   now fixed, so the size that message carried is no longer read (`_size`).
6. **The account's own file decides the optional buttons, and there are none
   yet.** Accessibility, keyboard layout, network, restart, power and the battery
   (when there is one) are always drawn: the first four are the only way to log in
   or turn the machine off, and the last two are what someone checks before typing
   a password. The file at `~/.config/zient/login-screen.ron` names only buttons
   that are a choice, is read by the daemon as that user the way their wallpaper
   is, and a missing or unparseable file is the full screen, never an empty row.
7. **Two warnings run 53 printed are cleared**: the `MAX_WIDTH` import is gone
   from this file's use list (nothing here is a fixed width any more).
8. **The keyboard-layout watcher no longer takes the screen down with it.** In
   `src/keyboard_layout_wayland.rs`, upstream unwraps both the compositor
   connection and every dispatch on it. On an installed system the connection is
   gone by the time that thread runs, so the greeter panicked with
   `called Result::unwrap() on an Err value: Backend(Io(Os { code: 32, kind:
   BrokenPipe }))` at that file's line 150, exited, and greetd restarted it 53
   times in run 84 - a wallpaper, then a blank screen, over and over. Both
   failures now end that one thread with a warning and leave the login screen
   standing with the layout it already has. Nothing else in the file changes.

Everything else in `menu()` - the dropdowns, the dialogs for restart and
shutdown, the popover, the id containers, the keyboard and session pickers - is
upstream's, and every message it sends is upstream's. The login path is not
touched: `greeter::main()` still authenticates through greetd exactly as before.

## A robustness fact we are not fixing

`src/lib.rs` unwraps `XDG_RUNTIME_DIR`, so a greeter started with no runtime
directory panics - `called Result::unwrap() on an Err value: RuntimeDirNotSet`,
exit status 101 - instead of reporting an error. This is off the product path:
greetd starts the greeter through a PAM session and every start it makes carries
`XDG_RUNTIME_DIR=/run/user/<greeter uid>`. Run 154's rc=101 came from our own
watcher running greetd's command by hand with no environment, not from greetd.
Left as upstream has it, deliberately: the shipped system cannot reach the case,
and changing the fork for it would be a change to the login path for nothing.
