# The icon inventory: what MacTahoe already draws, and what is actually ours

MacTahoe is GPL-3.0, its sources ship in `mkosi.extra/usr/share/zient/vendor/mactahoe/`,
and it is a Mac-register icon set with more craft in it than anything we generate.
So the rule is: if MacTahoe draws the job, its artwork is used unmodified and the
desktop entry points at it. We draw only the gaps.

## The set we ship, by the entry that asks for it

Ten files, ten entries, all fetched 16 December 2026 and mapped in
`vendor/mactahoe/README.md`:

| MacTahoe file | shipped as | the entry that asks for it |
| --- | --- | --- |
| terminal.svg | org.gnome.Terminal.svg | org.gnome.Terminal.desktop |
| preferences-system.svg | org.gnome.Settings.svg | org.gnome.Settings.desktop |
| file-manager.svg | org.gnome.Nautilus.svg | org.gnome.Nautilus.desktop |
| accessories-screenshot.svg | org.gnome.Screenshot.svg and io.zient.Shot.svg | org.gnome.Screenshot.desktop, io.zient.Shot.desktop |
| help.svg | org.gnome.Yelp.svg | org.gnome.Yelp.desktop |
| preferences-kde-connect.svg | kdeconnect.svg | org.kde.kdeconnect.app.desktop |
| printer.svg | printer.svg | system-config-printer.desktop |
| wine.svg | winetricks.svg | winetricks.desktop |
| preferences-desktop-locale.svg | preferences-desktop-locale.svg | gnome-language-selector.desktop |
| firefox.svg | firefox.svg | firefox.desktop |

## Our own applications: the six that were going to be drawn

| our app | the job | MacTahoe? | what happens |
| --- | --- | --- | --- |
| io.zient.Shot (Screenshot) | capture the screen | **yes**, `accessories-screenshot.svg` | shipped unmodified as io.zient.Shot.svg; nothing drawn, and the masker no longer plates it - a plate on a plate is the one thing this work must never do |
| io.zient.Store | a store | no | gap, to be drawn |
| io.zient.Notes | notes | no | gap, to be drawn |
| io.zient.Preview | preview a file | no | gap, to be drawn |
| io.zient.Phone | phone | no | gap, to be drawn |
| io.zient.Files (Install a file) | install a package | no | gap, to be drawn |

## The rest of our generated set

| our app | MacTahoe? |
| --- | --- |
| io.zient.Backup | no |
| io.zient.Update | no |
| io.zient.Launcher (Search) | no |
| io.zient.Launchpad | no |
| io.zient.FirstRun | no |

## The counts

- **The grid, 14 tiles:** MacTahoe covers 9 - Settings, Help, Firefox, KDE Connect,
  Language, Printers, Screenshot, Terminal, Winetricks. It cannot cover 5:
  Utilities (an app folder the shell draws, not an application), Backups,
  Install a file, Search, Updates. Excluding the folder, that is 9 of 13 app
  tiles covered and 4 to draw.
- **The dock, 6 tiles:** MacTahoe covers 2 - Files (Nautilus) and Screenshot.
  It cannot cover 4: Store, Notes, Preview, Phone.
- **Our generated set:** 10 icons before this inventory, 9 after Shot moved to
  MacTahoe. The true gaps are Store, Notes, Preview, Phone, Files, Backup,
  Update, Launcher and Launchpad.

## Where the name has to change when an icon moves

`tools/mask-app-icons.py` keeps `OUR_APPS`, the list of our own entries that are
masked into our plate even when their entry is NoDisplay. An application whose
artwork becomes MacTahoe's own plate must leave that list in the same commit, or
the masker plates a plate. io.zient.Shot left it here.
