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
3. **The top edge** carries the clock on the left and the status cluster with the
   buttons on the right. Nothing is drawn between them.
4. **The bottom edge** carries the person and the way in, centred: their existing
   user picture, name, username field, password field, caps-lock notice, error,
   spinner and PAM notices, all from upstream's own code, unchanged.
5. **The menu surface is the output**, not an 866-wide strip 32 pixels down, so
   the clock and the person can reach the screen's own edges. Its position is
   now fixed, so the size that message carried is no longer read (`_size`).
6. **Two warnings run 53 printed are cleared**: the `MAX_WIDTH` import is gone
   from this file's use list (nothing here is a fixed width any more).

Everything else in `menu()` - the dropdowns, the dialogs for restart and
shutdown, the popover, the id containers, the keyboard and session pickers - is
upstream's, and every message it sends is upstream's. The login path is not
touched: `greeter::main()` still authenticates through greetd exactly as before.
