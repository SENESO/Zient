#!/bin/sh
# zient-gtk4-rig — real GTK4 widgets, real X screenshots, no root, no build.
#
#   ./rig.sh --css /path/to/gtk.css --out /path/to/shots
#   ./rig.sh --css gtk.css --out shots --modes light,dark --rtl
#   ./rig.sh --compare A B          # which shots differ between two runs, and by how much
#   ./rig.sh --contact shots        # one sheet per mode, filenames underneath
#
# First run builds the GTK4 prefix from pinned .debs (sha256 checked) into
# $RIG_PREFIX. See README.md for the environment it needs and why.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
RIG_PREFIX=${RIG_PREFIX:-$HERE/prefix}
DEBS=${DEBS:-$HERE/debs}
OUT=""
CSS=""
MODES="light,dark"
SCENES="all"
RTL=""
CONTACT=""
COMPARE=""

while [ $# -gt 0 ]; do
  case "$1" in
    --css) CSS=$2; shift 2 ;;
    --out) OUT=$2; shift 2 ;;
    --modes) MODES=$2; shift 2 ;;
    --scenes) SCENES=$2; shift 2 ;;
    --rtl) RTL=1; shift ;;
    --contact) CONTACT=$2; shift 2 ;;
    --compare) COMPARE="$2 $3"; shift 3 ;;
    --prefix) RIG_PREFIX=$2; shift 2 ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [ -n "$COMPARE" ]; then
  set -- $COMPARE
  exec python3 "$HERE/tools.py" compare "$1" "$2"
fi
if [ -n "$CONTACT" ]; then
  for m in $(echo "$MODES" | tr ',' ' '); do
    python3 "$HERE/tools.py" contact "$CONTACT" --mode "$m"
  done
  exit 0
fi
[ -n "$CSS" ] || { echo "need --css PATH" >&2; exit 2; }
[ -n "$OUT" ] || { echo "need --out DIR" >&2; exit 2; }
[ -f "$CSS" ] || { echo "no such stylesheet: $CSS" >&2; exit 2; }

# ---- prefix ---------------------------------------------------------------
mkdir -p "$DEBS" "$RIG_PREFIX"
if [ ! -f "$RIG_PREFIX/.complete" ]; then
  echo "== building GTK4 prefix in $RIG_PREFIX"
  while IFS="$(printf '\t')" read -r name file url sha; do
    [ -n "$name" ] || continue
    if [ -f "$DEBS/$file" ] && echo "$sha  $DEBS/$file" | sha256sum -c --status -; then
      :
    else
      echo "   fetch $file"
      curl -fsS --max-time 180 -o "$DEBS/$file.part" "$url" || {
        echo "   FAILED: $url" >&2
        echo "   if the pool moved, run: $0 --resolve  (needs network and builds an index)" >&2
        rm -f "$DEBS/$file.part"; exit 1; }
      mv "$DEBS/$file.part" "$DEBS/$file"
      echo "$sha  $DEBS/$file" | sha256sum -c --status - || {
        echo "   CHECKSUM MISMATCH for $file" >&2; exit 1; }
    fi
    dpkg-deb -x "$DEBS/$file" "$RIG_PREFIX"
  done < "$HERE/lib/packages.tsv"
  touch "$RIG_PREFIX/.complete"
fi

# Inter so type is not measured on a fallback face
mkdir -p "$HOME/.local/share/fonts"
find "$RIG_PREFIX/usr/share/fonts" -name '*.otf' -exec cp -n {} "$HOME/.local/share/fonts/" \; 2>/dev/null || true
fc-cache -f >/dev/null 2>&1 || true

# ---- environment ----------------------------------------------------------
LIBS="$RIG_PREFIX/usr/lib/x86_64-linux-gnu"
export LD_LIBRARY_PATH="$LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export GI_TYPELIB_PATH="$LIBS/girepository-1.0"
export XDG_DATA_DIRS="$RIG_PREFIX/usr/share:/usr/local/share:/usr/share"
export PKG_CONFIG_PATH="$LIBS/pkgconfig:$RIG_PREFIX/usr/share/pkgconfig"
export PATH="$RIG_PREFIX/usr/bin:$PATH"
export GDK_SCALE=${GDK_SCALE:-2}
export GSK_RENDERER=${GSK_RENDERER:-cairo}
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/tmp/zient-rig-rt}
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"

missing=$(ldd "$LIBS/libgtk-4.so.1" | grep -c 'not found' || true)
if [ "$missing" != "0" ]; then
  echo "== $missing shared libraries still unresolved:" >&2
  ldd "$LIBS/libgtk-4.so.1" | grep 'not found' >&2
  echo "   this machine is missing packages beyond the pinned set;" >&2
  echo "   install them or extend lib/packages.tsv. Refusing to render a half-loaded toolkit." >&2
  exit 1
fi

python3 -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk
print("== GTK %d.%d.%d on PyGObject %s, %s renderer, scale %s" % (
  Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version(),
  gi.__version__, "'"$GSK_RENDERER"'", "'"$GDK_SCALE"'"))'

# ---- render ---------------------------------------------------------------
W=${RIG_WIDTH:-1440}; H=${RIG_HEIGHT:-900}; S=${GDK_SCALE:-2}
mkdir -p "$OUT"
for mode in $(echo "$MODES" | tr ',' ' '); do
  rtl=""
  [ -n "$RTL" ] && rtl="--rtl"
  echo "== rendering $mode$rtl"
  xvfb-run -a -s "-screen 0 $((W*S))x$((H*S))x24 -nolisten tcp" \
    sh -c 'xcompmgr >/dev/null 2>&1 & sleep 1.2
           python3 "$0" --css "$1" --out "$2" --mode "$3" --scene "$4" $5
           rc=$?; kill %1 2>/dev/null; exit $rc' \
    "$HERE/gallery.py" "$(cd "$(dirname "$CSS")" && pwd)/$(basename "$CSS")" "$OUT" "$mode" "$SCENES" "$rtl" \
    || exit 1
done

echo "== shots in $OUT"
python3 "$HERE/tools.py" contact "$OUT" --mode "$(echo "$MODES" | cut -d, -f1)" || true
