# cosmic-settings, forked for Zient

Upstream: https://github.com/pop-os/cosmic-settings at the commit in `UPSTREAM`.
Licence: GPL-3.0-only, upstream's `LICENSE.md`, kept beside this file.

## What we changed, in order

1. `cosmic-settings/src/pages/zient_login.rs` - new, ours. The Login screen page.
2. `cosmic-settings/src/pages/mod.rs` - two lines: `pub mod zient_login;` and the
   `ZientLogin(zient_login::Message)` variant.
3. `cosmic-settings/src/app.rs` - two lines: `app.insert_page::<...>()` and the
   match arm that hands our messages to the page.

That is the whole diff against upstream: one file of ours, four lines in two of
theirs. No upstream widget is reimplemented, and the page is built from their
`cosmic-settings-page` API, their `settings::section()` and their `list_column()`.

## What the page shows today

- Every button the login screen draws, listed and locked, with the reason it
  cannot be switched off beside it.
- A place where an optional button would appear with a switch. There is no
  optional button today, so it says so.

## What it reads and writes

`~/.config/zient/login-screen.ron`, the same file cosmic-greeter's daemon reads
for that account, with the same field names:

```ron
(
    turned_off: [],
)
```

Written to a temporary file beside it and renamed, so a half-written file is
never read. Anything missing or unreadable leaves the fixed set drawn.

## Not done yet

The background choice (follow desktop, picture, video), the video sound switch
and the button position are in the spec and not on this page yet, because the
greeter does not read them yet and a switch that does nothing is worse than no
switch. Each lands as one commit: the greeter reads the value and draws it, then
the row appears here.

## Build

This tree is not built by CI yet. It needs a Rust build of cosmic-settings
against libcosmic, and a deb that replaces the distribution's
`cosmic-settings` in the ISO. Until that exists the page is in the tree and not
on any screen.
