# Personas: every kind of user finds their machine ready

The idea: nobody hunts for their setup. The machine asks once "what do you use this
machine for?" (multiple choice, and it can be skipped), installs the essentials and
sets the defaults, and they can be changed later from Settings.

## The principle that prevents lying

Every persona has two lists:

- **Essential:** has to work from the first boot. Either it is in the image, or it
  is in the store one click away. If there is no supported route, this file says it
  is unavailable and why.
- **Nice:** put in front of the person in their section of the store, but not
  installed on its own.

And there is a check that fails if any "essential" item has no route in the catalog.

---

## 1. Everyday use

| Essential | Route |
|---|---|
| Browser | Firefox from the Mozilla repo (present in the image) |
| Office | LibreOffice (store, one click) |
| Media player | VLC (store, one click) |
| Images | Loupe (in the image) + PhotoCraft optional |
| Printing | CUPS (in the image) |
| Phone | `zient-phone` (in the image) |
| Backup | `zient-backup` (in the image) |
| Screenshot | Super+Shift+S (in the image) |

**Nice:** Thunderbird, Calibre, document scanning.
**Different defaults:** the Dawn wallpaper, and font size 11.

## 2. Gaming

| Essential | Route |
|---|---|
| Graphics stack | Mesa + Vulkan in the image, and the proprietary driver installed by `zient-hwd` |
| Steam | The store (apt: `steam-installer`) |
| Proton | Comes with Steam, turned on in Steam's settings |
| Controllers | Steam's udev rules + `joystick` |
| GameMode | The store (apt: `gamemode`) |
| Performance overlay | The store (apt: `mangohud`) |

**Nice:** Bottles, Lutris, Heroic.
**Different defaults:** GameMode on, MangoHud in the games list, and on-screen
notifications paused in game mode (work for the second level of the shell).

## 3. Programming

| Essential | Route |
|---|---|
| C# and .NET | The store: `dotnet-sdk-10.0` |
| Python | The store: `python3` + `pip` + `venv` |
| Node.js | The store: `nodejs` + `npm` |
| Rust | The store: `rustc` + `cargo` |
| Go | The store: `golang-go` |
| Java | The store: `openjdk-21-jdk` |
| Editor | VS Code or Zed (Flathub), or GNOME Builder or Neovim (apt) |
| Terminal | Tilix, and the basic terminal in the image |
| Containers | Podman and Docker |
| Databases | PostgreSQL, DB Browser for SQLite, DBeaver |
| git | `git` + Git Cola + Meld |

**Nice:** Bruno, Insomnia, Jupyter, Wireshark.
**Different defaults:** hidden files shown in Files, and terminal font size 12.

## 4. Design and images

| Essential | Route |
|---|---|
| Colour management | `colord` + `gnome-color-manager` - **not in the image yet, and not in the catalog** |
| Pen pressure | `libwacom` comes with GNOME, and testing needs a machine with a pen |
| Fonts | `fonts-inter` (in the image), plus `fonts-noto` and `fonts-noto-color-emoji` |
| Font management | The store: `font-manager` |
| Programs | Krita, Inkscape, GIMP, Blender (store), PhotoCraft and VectorCraft |

**Nice:** LightCraft, DesignCraft.
**Different defaults:** sRGB colour space by default, and pen sensitivity from
Settings.

## 5. Video and sound

| Essential | Route |
|---|---|
| Audio stack | PipeWire + WirePlumber (in the image) |
| Tools | `ffmpeg` (in the image) |
| Editing | Kdenlive and Shotcut (store), and FilmCraft |
| Recording | OBS Studio (store) |
| Audio | Ardour (store) |

**Different defaults:** PipeWire at 48 kHz, and low latency.

## 6. Office and study

| Essential | Route |
|---|---|
| Office | LibreOffice (store) |
| PDF | Evince (in the image), and PDFCraft for annotation and signing |
| Mail | Thunderbird (store) |
| Notes | Zient Notes (in the image) |
| Reading | Calibre (store) |

**Nice:** Zotero, Okular.

## 7. IT and servers

| Essential | Route |
|---|---|
| SSH | `openssh-server` (store) |
| Virtual machines | `virt-manager` (store) |
| Remote desktop | `remmina` (in the image) |
| Networking | `nmap` and Wireshark (store) |
| Containers | Podman and Docker (store) |
| Terminal | `tmux`, and Tilix |

**Nice:** btop, htop, Ansible.

---

## What is still missing, written down by name

1. **Colour management is in neither the image nor the catalog.** `colord` and
   `gnome-color-manager` exist in the 26.04 archive, but are added to neither the
   image nor the store. That is the first essential item of the design persona, and
   it is written here rather than passed over.
2. **Pen pressure is not tried.** There is no machine with a pen here. `libwacom`
   comes with GNOME, but "working" will not be said before someone draws with it.
3. **Game mode** (pausing notifications and effects) needs the second level of the
   shell. GameMode does part of it, and the rest is an extension.
4. **The "education" persona is empty in the store** - the education section has
   zero apps.


## The rule: the persona is not something the person sets up

Five points, and they are what make the machine feel like a machine rather than a
configuration:

1. **No question at all.** Windows does not ask, Mac does not ask, so we do not
   either. No screen between login and the desktop. No word "persona", "profile" or
   "mode" in any interface, and the persona is an internal concept in the code only.
2. What can be recognised from the machine is recognised silently: a discrete
   graphics card, RAM and disk, a tablet or pen display, a fingerprint reader, a
   camera, whether the CPU is a laptop one and the battery state.
3. Everything the persona sets shows up as an ordinary default - "this is how the
   system works" - not as a mode that was chosen.
4. No technical question and no package name at any step of the persona path.
5. What the person changed by hand stays as they left it, and switching personas
   does not put it back.
6. **The machine learns from what happens.** If a toolchain or an editor appears,
   the programming defaults follow. If a game launcher appears, the gaming stack
   follows. And nothing announces it.

## Switching from Settings

Choosing a persona applies its defaults, and switching applies the new ones without
losing what the person did. The method: every key we write, we record its value,
and a switch only overwrites a key if it still holds the value we wrote. If the
person changed it, it is theirs.

`zient-persona` is what does this, and `tests/test_personas.py` confirms:
- Every essential item has a route: an app in the store with an install route, or a
  package in the image's lists, or one of our own files.
- Every item under "no terminal" is a path in the interface, not a command.
  `Super+Shift+S` is a path, `sudo apt install` is not.
- Every persona has services, a settings order, shortcuts, a layout, a power
  profile and a task list.
- A switch does not overwrite anything the person changed, and applies the new
  defaults to what they left alone.

## The first screen

There is no screen. The first run goes straight to the desktop, and
`zient-persona autodetect` runs once in the background: it reads the hardware
(`zient-persona suggest`), applies the defaults silently, and records what it did.

After that `zient-persona adapt` runs from a light timer: if it finds an editor or a
toolchain installed, it applies the programming defaults. If it finds a game
launcher, it applies the gaming stack. Both without any announcement, and by the
same rule of "do not touch what the person changed".

The state is in `/var/lib/zient/persona.json`. And a person who wants to set the
direction themselves finds a question in Settings in plain words ("what do you use
this machine for?") - that is the only place the subject appears, and it is not
required for the machine to work.
