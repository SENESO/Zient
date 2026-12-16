# Unite, vendored

[Unite](https://github.com/hardpixel/unite-shell) by hardpixel, GPL-3.0
(`COPYING` in this directory). It is the extension that puts the focused
application's menus in the top bar and can carry the window buttons there, which
is the shape the reference has and the one our own `zient-menubar` was drawing
by hand.

| what | from | pinned at |
| --- | --- | --- |
| `usr/share/gnome-shell/extensions/unite@hardpixel.eu/` | the tree `unite@hardpixel.eu` at `master` | `master`, 16 December 2026 |

Its `metadata.json` declares `shell-version` 45 to 50, so it loads on this
image's GNOME 50. The vendored tree is upstream's, unmodified, including the
`gschemas.compiled` it ships; the image's post-install step recompiles extension
schemas anyway, which is why the file being upstream's is harmless.
