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

## The drawn objects, with their parents and their numbers

Every icon below is the object itself, on the canvas, no plate. The numbers are
fractions of the 1024 canvas, checked by `tools/appobjects.py check_fit()` at
build time.

| our app | macOS parent | measured? | extent w x h | margins l / t / r / b | optical centre |
| --- | --- | --- | --- | --- | --- |
| io.zient.Notes | Notes | **yes**, Apple Notes (macOS), 380 px: 0.845 x 0.982, margins 0.079 / 0.005 / 0.076 / 0.013 | 0.845 x 0.982 | 0.079 / 0.005 / 0.076 / 0.013 | 0.5015, 0.4960 |
| io.zient.Preview | Preview | no - drawn to Preview's own shape (print plus loupe), proportions ours | 0.883 x 0.926 | 0.059 / 0.039 / 0.059 / 0.035 | 0.500, 0.500 |
| io.zient.Phone | **plate app**: no macOS Phone exists; FaceTime is the nearest and it is a green plate with a white device glyph, so Phone keeps the plate. The glyph is measured off the iOS Phone icon: extent 0.636 of the plate, centre 0.504 / 0.493, band 36 px of 512 at the ear end, 56 mid, 65 at the mouth end | **yes** for the glyph | 0.636 x 0.636 of the plate | centred, 0.504 / 0.493 | 0.504, 0.493 |
| io.zient.Files | Installer: an open box with the package inside | no - composition followed from the description, not measured | 0.727 x 0.641 | 0.137 / 0.322 / 0.137 / 0.037 | 0.500, 0.500 |
| io.zient.Backup | Time Machine: a clock with an arrow around it | no | 0.656 x 0.684 | 0.172 / 0.172 / 0.172 / 0.145 | 0.500, 0.500 |
| io.zient.Update | none as an app icon - macOS updates through System Settings and the App Store | no | 0.656 x 0.668 | 0.172 / 0.172 / 0.172 / 0.160 | 0.500, 0.500 |
| io.zient.Launcher | Spotlight, which is a menu and not an app icon | no | 0.795 x 0.795 | 0.107 / 0.107 / 0.107 / 0.107 | 0.500, 0.500 |
| io.zient.Shot | MacTahoe carries it: accessories-screenshot.svg, shipped unmodified | n/a | - | - | - |
| io.zient.Store | **plate app**: App Store's job is a plate. Ours carries three stepped tiles and a download badge, not Apple's A | no | body 0.506 x 0.554 of the plate | inside the plate's safe area | 0.500, 0.500 |
| io.zient.Launchpad | no parent icon measured; the shell draws its own tile, which stays a plate | no | - | - | - |

The `measured?` column is the honest one: only Notes has a parent whose numbers
came off the artwork. The rest are drawn to their own proportions, and the rows
say so rather than implying a measurement that does not exist.
