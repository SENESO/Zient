# Zient OS

Zient is a desktop operating system. It is built on Linux, and it is made to be
the system you use rather than the system you maintain: it installs, it boots,
it runs the programs people actually need, and it stays out of the way.

The goal is simple to say and hard to do. A person should be able to install
Zient on a laptop and stop thinking about their operating system, the way people
stop thinking about a good tool. That includes running Windows programs without
setting anything up first, which is the part most systems make the user's
problem.

## What works today

This repository builds an installer image from scratch, and that image boots.

- `make` produces a bootable installation image, about 3 GB, on a machine with
  40 GB free. `BUILDING.md` has the steps.
- The installer opens on a window titled **Install Zient 26.04 LTS**, and the
  system it installs calls itself Zient.
- The live desktop shows Zient's own wallpaper: a wall of carved hieroglyph
  columns, drawn by code in this repository rather than shipped as a picture.
- The lock and login screen shows the same wallpaper and the account's name.

## What does not work yet

Saying what is missing is part of the product, so:

- The installer's own screens still carry the artwork of the system Zient is
  built on. The window title is ours; the pictures inside it are not yet.
- The boot splash is being replaced now; until it is photographed from a real
  boot, treat it as unfinished.
- There is no app store, no update server and no Windows-program layer in this
  tree yet. Those are the next pieces, not shipped pieces.
- Secure Boot signing is not in this tree yet.

## How the repository is laid out

- `zient/` — everything that is ours. The identity layer: the name, the mark,
  the wallpaper, the boot splash, and the CI that proves each of them on a frame
  from a built image. Its own `README.md` explains the decisions inside it.
- `config/`, `data/`, `mk/`, `scripts/`, `Makefile` — the build system that
  assembles the image: packages, boot menus, the live filesystem, the ISO.
- `BUILDING.md` — how to build the image and boot it.
- `LICENSE` — what is ours and under what terms, and which part of the tree is
  under which licence. `LICENSE.md` is the licence of the build system itself,
  and `THIRD-PARTY.md` lists the outside work each asset comes from.

## Building it

See [`BUILDING.md`](BUILDING.md). It is a separate file on purpose: this page is
about what Zient is, not about make targets.
