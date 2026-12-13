# zient-gtk4-rig

Renders a widget gallery with a real GTK4 toolkit on a machine that has no
GTK4 and no root, and screenshots the X display at 2x. Nothing is drawn by
hand, nothing is mocked, and no widget state is set with a class or a flag:
`:hover` and `:active` come from XTEST pointer motion and real button presses.

Point it at any `gtk.css` and it tells you what that stylesheet actually looks
like, in pixels, in both modes.

## Run it

    ./rig.sh --css /path/to/gtk.css --out /path/to/shots

First run builds a private GTK4 prefix from pinned `.debs` (sha256 verified)
under `./prefix`. That is the only network access; after that it is offline.

Other entry points:

    ./rig.sh --css gtk.css --out shots --modes dark          # one mode
    ./rig.sh --css gtk.css --out shots --rtl                 # Arabic, RTL
    ./rig.sh --css gtk.css --out shots --scenes widgets      # one scene
    ./rig.sh --compare A B                                   # diff two runs
    ./rig.sh --contact shots --modes light,dark              # contact sheets
    python3 tools.py probe shots/light-02-widgets-at-rest.png 100,200 300,400

`--compare` prints, per shot: identical, or the share of pixels that moved by
more than 8 levels, the mean absolute difference, and the bounding box of the
change. Exit code 1 if anything differs, so a stylesheet change can gate a
script. A caret blink or a hover that landed elsewhere shows up as a handful
of pixels; a lost shadow shows up as a wide box.

## Environment it needs, and why

| what | value | why |
|---|---|---|
| display | `Xvfb 2880x1800x24` | 1440x900 logical at 2x, a laptop panel |
| scale | `GDK_SCALE=2` | the shots are physical pixels, so a 1px border is 2px of image |
| renderer | `GSK_RENDERER=cairo` | no GL on Xvfb. `gl` also works here and produces the same CSS output |
| compositor | `xcompmgr` | GTK popovers are ARGB windows. With no compositor their transparent area renders solid black, which looks like a theme bug and is not one |
| toolkit | GTK 4.6.9 (`libgtk-4-1 4.6.9+ds-0ubuntu0.22.04.2`) | jammy, unpacked with `dpkg-deb -x` |
| bindings | system PyGObject 3.42.1 | the GTK3-era build; it loads the GTK4 typelibs fine, so nothing is built from source |
| fonts | Inter (`fonts-inter 3.19`), Noto Sans Arabic from the host | Inter is what the product ships; Arabic falls back through fontconfig |
| tools | `xdotool`, `scrot`, `xwininfo`, `dpkg-deb`, `python3` | pointer, screenshot, window geometry |

`rig.sh` sets all of it. If you run `gallery.py` yourself, set:

    export LD_LIBRARY_PATH=$PWD/prefix/usr/lib/x86_64-linux-gnu
    export GI_TYPELIB_PATH=$LD_LIBRARY_PATH/girepository-1.0
    export XDG_DATA_DIRS=$PWD/prefix/usr/share:/usr/share
    export GDK_SCALE=2 GSK_RENDERER=cairo
    xvfb-run -a -s "-screen 0 2880x1800x24" \
      sh -c 'xcompmgr & sleep 1; python3 gallery.py --css gtk.css --out shots --mode light'

## What it renders

| shot | scene |
|---|---|
| `*-01-plain-window.png` | an empty toplevel: the window background on its own |
| `*-02-widgets-at-rest.png` | glass panel, card, three buttons, plain buttons, focused entry, two switches, two checkboxes, a scrolled area with its scrollbar at rest |
| `*-03-button-hover.png` | three identical buttons, pointer over the middle one |
| `*-04-button-pressed.png` | same, pointer held down on the third |
| `*-05-scrollbar-at-rest.png` | scrolled window, pointer parked away |
| `*-06-scrollbar-hovered.png` | pointer on the scrollbar track |
| `*-07-scrollbar-dragging.png` | slider grabbed and moved 130 logical px |
| `*-08-menu-open.png` | `GtkPopoverMenu` from a `Gtk.MenuButton`, five enabled items |
| `*-09-glass-over-wallpaper.png` | a `.zient-glass` panel and a `.zient-card` over `assets/wallpaper-dawn.jpg` |

Every shot prints one line to stdout, and the same data goes into
`manifest-<mode>.json`:

    STATE light-04-button-pressed.png | mode=light scene=buttons rtl=0 | button A=normal; button B=normal; button C=active (mousedown held at 1480,350); widths=[240.0, 240.0, 240.0]

`widths` is the allocation the toolkit reports, not the painted width, so a
`transform: scale()` shows up in the image and not in the number. That gap is
deliberate: it is how you tell a CSS transform from a layout change.

## Limits, stated once

* **No blur behind a window.** GTK cannot blur what is behind its own window,
  so the glass shot is the tint composited over the wallpaper and nothing
  more. The 24px blur half of the material is the compositor's job and is not
  modelled here. A stylesheet's `backdrop-filter` is a no-op in GTK.
* **No window manager.** The toplevel is placed at 0,0 and has no decorations,
  so the screenshots are window content only. GTK still marks the window
  active, which is what `:backdrop` depends on.
* **`GSK_RENDERER=cairo`** is used because Xvfb has no GL. `gl` works here too
  and produces the same CSS output, but it is slower and less predictable on
  other machines.
* **Still frames.** Animation timing and easing cannot be judged from a
  screenshot.
* **One machine's fontconfig.** Text metrics depend on the Inter build and on
  the fallback chain, especially for Arabic.

## Rebuilding the toolkit elsewhere

`lib/packages.tsv` pins seven packages with their exact pool URLs and sha256.
If the pool has moved, or if a different machine is missing more than the
pinned set, `rig.sh` stops and names the unresolved shared libraries rather
than rendering a half-loaded toolkit. Add what is missing to
`lib/packages.tsv`, or install the distro packages and point `RIG_PREFIX` at
a prefix that already has them.
