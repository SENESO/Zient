# User Themes, vendored

The GNOME Shell extension that lets a shell theme be selected, from
[gnome-shell-extensions](https://gitlab.gnome.org/GNOME/gnome-shell-extensions),
GPL-2.0 (`COPYING` in this directory).

| what | from | pinned at |
| --- | --- | --- |
| `usr/share/gnome-shell/extensions/user-theme@gnome-shell-extensions.gcampax.github.com/` | `extensions/user-theme` | tag `gnome-50` |

Upstream ships `metadata.json.in` as a template, so the `metadata.json` here is
the template filled in: the uuid and settings schema upstream substitutes, and
`shell-version` narrowed to 50 because that is the shell this image runs. The
JavaScript is upstream's, unmodified.
