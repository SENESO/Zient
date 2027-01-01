#!/bin/sh
# Fetch the game and its free content into a directory, and check them against
# the pinned hashes. Usage: fetch-game.sh <directory>
#
# Shared by the live-medium proof and the installed-system proof so the two can
# never disagree about which file was played.
set -eu
target=${1:?usage: fetch-game.sh <directory>}
mkdir -p "$target"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [ ! -f "$target/chocolate-doom.exe" ]; then
  curl -fsSL -o "$work/doom.zip" \
    https://github.com/chocolate-doom/chocolate-doom/releases/download/chocolate-doom-3.0.1/chocolate-doom-3.0.1-win32.zip
  unzip -q -o "$work/doom.zip" -d "$work/doom"
  found=$(find "$work/doom" -name 'chocolate-doom.exe' -print -quit 2>/dev/null || true)
  [ -n "$found" ] || { echo "fetch-game: the Chocolate Doom archive has no chocolate-doom.exe"; exit 1; }
  cp "$found" "$target/chocolate-doom.exe"
fi
if [ ! -f "$target/freedoom1.wad" ]; then
  curl -fsSL -o "$work/freedoom.zip" \
    https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip
  unzip -q -o "$work/freedoom.zip" -d "$work/freedoom"
  found=$(find "$work/freedoom" -name 'freedoom1.wad' -print -quit 2>/dev/null || true)
  [ -n "$found" ] || { echo "fetch-game: the Freedoom archive has no freedoom1.wad"; exit 1; }
  cp "$found" "$target/freedoom1.wad"
fi
exe=$(sha256sum "$target/chocolate-doom.exe" | cut -d' ' -f1)
wad=$(sha256sum "$target/freedoom1.wad" | cut -d' ' -f1)
[ "$exe" = "08c06b45d3d3cc6b28130e3397eee18a01eed2f4ef8896964a79efdc27a8761f" ] \
  || { echo "fetch-game: chocolate-doom.exe is not the pinned file ($exe)"; exit 1; }
[ "$wad" = "7323bcc168c5a45ff10749b339960e98314740a734c30d4b9f3337001f9e703d" ] \
  || { echo "fetch-game: freedoom1.wad is not the pinned file ($wad)"; exit 1; }
echo "fetch-game: chocolate-doom.exe $exe"
echo "fetch-game: freedoom1.wad $wad"
