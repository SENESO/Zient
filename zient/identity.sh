#!/bin/sh
# Put Zient's identity into a Pop!_OS root filesystem.
#
#   zient/identity.sh <chroot>
#
# Run on the host, after their build has unpacked the root filesystem and before
# the image is sealed. Three things and no more, because this is the first pass
# and each one has to be provable on a frame:
#
#   the name      /etc/os-release - what every program reads to say who it is
#                 running on, and what the installer's own window title comes from
#   the mark      /usr/share/pixmaps/zient-mark.svg, drawn in zient/branding
#   the wallpaper /usr/share/backgrounds/zient/zient.png, drawn by
#                 zient/wallpaper.py, in both sizes
#
# Nothing of theirs is rewritten and nothing GNOME is added. Setting COSMIC's
# background to that file is deliberately NOT here yet: COSMIC keeps its own
# configuration format, and guessing at it would be the same class of mistake as
# the ones that cost us runs today. It gets its own change once the built image
# can be read.
set -eu

CHROOT=${1:?usage: zient/identity.sh <chroot>}
HERE=$(cd "$(dirname "$0")" && pwd)

[ -d "$CHROOT/etc" ] || { echo "identity: $CHROOT does not look like a root filesystem" >&2; exit 1; }

echo "identity: name"
cat > "$CHROOT/etc/os-release" <<'RELEASE'
NAME="Zient"
VERSION="26.04 LTS"
ID=zient
ID_LIKE="ubuntu pop"
PRETTY_NAME="Zient 26.04 LTS"
VERSION_ID="26.04"
VERSION_CODENAME=resolute
HOME_URL="https://zient.os/"
SUPPORT_URL="https://zient.os/support"
BUG_REPORT_URL="https://zient.os/issues"
RELEASE

echo "identity: mark"
install -Dm644 "$HERE/branding/zient-mark.svg" "$CHROOT/usr/share/pixmaps/zient-mark.svg"

echo "identity: wallpaper"
OUT=$(mktemp -d)
python3 "$HERE/wallpaper.py" --out "$OUT" --name zient
install -Dm644 "$OUT/zient.png" "$CHROOT/usr/share/backgrounds/zient/zient.png"
install -Dm644 "$OUT/zient-2x.png" "$CHROOT/usr/share/backgrounds/zient/zient-2x.png"
rm -rf "$OUT"

echo "identity: the desktop's background"
# COSMIC keeps its system-wide background in a RON file, one per mode, and the
# built image carries them at /usr/share/cosmic/com.system76.CosmicBackground*/
# v1/all. Run 19 read one out of the image rather than guessing at its shape:
#     ( output: "all", source: Path("/usr/share/backgrounds/cosmic/...png"),
#       filter_by_theme: #true, rotation_frequency: 3600, ... )
# So the change is one line per file - the source - and every other value they
# set is left exactly as it is. A first live session reads these, because the
# image seeds no per-user cosmic config.
CHOSEN=/usr/share/backgrounds/zient/zient.png
for mode in CosmicBackground CosmicBackground.Dark CosmicBackground.Light; do
  file="$CHROOT/usr/share/cosmic/com.system76.$mode/v1/all"
  if [ -f "$file" ]; then
    sed -i "s|^    source: Path(.*),|    source: Path(\"$CHOSEN\"),|" "$file"
    printf 'identity: %s now names %s\n' "$mode" \
      "$(sed -n 's/^    source: Path(\(.*\)),/\1/p' "$file")"
  else
    printf 'identity: this image has no %s config, so the wallpaper is installed and not selected\n' "$mode"
  fi
done

# The evidence, printed so a build log says what the image carries rather than
# what it meant to carry.
printf 'identity: os-release says %s\n' "$(sed -n 's/^PRETTY_NAME=//p' "$CHROOT/etc/os-release")"
printf 'identity: wallpaper %s bytes, mark %s bytes\n' \
  "$(stat -c%s "$CHROOT/usr/share/backgrounds/zient/zient.png")" \
  "$(stat -c%s "$CHROOT/usr/share/pixmaps/zient-mark.svg")"
