#!/bin/sh
# zient-gtk4-rig.sh — run real GTK4 on a machine with no GTK4 and no root,
# then screenshot real widgets wearing the Zient stylesheet.
#
#   sh zient-gtk4-rig.sh                      # renders light and dark
#   RIG_OUT=/tmp/shots sh zient-gtk4-rig.sh light
#
# What it does, in order:
#   1. builds a package index for Ubuntu jammy (main+universe, release/updates/security)
#   2. walks the Depends closure of libgtk-4-1 + gir1.2-gtk-4.0, skipping anything dpkg
#      already reports installed, so only genuinely missing packages are fetched
#   3. downloads those .debs and unpacks them with dpkg-deb -x into a private prefix
#   4. installs Inter and xcompmgr the same way
#   5. renders with the system PyGObject pointed at the extracted GTK4 typelibs
#
# No compile step, no apt, no root. Everything lands under $WORK.
set -eu

HERE_REPO=$(cd "$(dirname "$0")/../.." && pwd)
WORK=${WORK:-$HERE_REPO/build/gtk4}
PREFIX=${PREFIX:-$HERE_REPO/build/gtk4-prefix}
RIG_OUT=${RIG_OUT:-$WORK/shots}
HERE=$(cd "$(dirname "$0")" && pwd)
UBU=http://archive.ubuntu.com/ubuntu
SEC=http://security.ubuntu.com/ubuntu
MODES=${*:-"light dark"}

mkdir -p "$WORK/idx" "$WORK/debs" "$PREFIX" "$RIG_OUT"

# ---- 1. package index ------------------------------------------------------
if [ ! -s "$WORK/idx/packages.tsv" ]; then
  echo "== indexing jammy"
  python3 - "$WORK/idx/packages.tsv" <<'PY'
import gzip, os, sys, urllib.request
BASE, SEC = "http://archive.ubuntu.com/ubuntu", "http://security.ubuntu.com/ubuntu"
SRC = [(BASE,"jammy","main"),(BASE,"jammy","universe"),
       (BASE,"jammy-updates","main"),(BASE,"jammy-updates","universe"),
       (SEC,"jammy-security","main"),(SEC,"jammy-security","universe")]
out, order = {}, 0
for base, dist, comp in SRC:
    url = "%s/dists/%s/%s/binary-amd64/Packages.gz" % (base, dist, comp)
    try:
        data = gzip.decompress(urllib.request.urlopen(url, timeout=60).read()).decode("utf-8","replace")
    except Exception as exc:
        print("  skip", url, exc); continue
    order += 1
    for block in data.split("\n\n"):
        f = {}
        for line in block.split("\n"):
            if line[:1] in (" ","\t") or ":" not in line: continue
            k, v = line.split(":", 1); f[k.strip()] = v.strip()
        name = f.get("Package")
        if not name: continue
        if name not in out or order >= out[name][5]:
            out[name] = (name, f.get("Version",""), f.get("Filename",""),
                         f.get("Depends","").replace("\t"," "), f.get("Provides",""), order)
with open(sys.argv[1], "w") as fh:
    for row in out.values():
        fh.write("\t".join(str(v) for v in row) + "\n")
print("  indexed", len(out), "packages")
PY
fi

# ---- 2. dependency closure -------------------------------------------------
python3 - "$WORK/idx/packages.tsv" "$WORK/idx/need.txt" <<'PY'
import re, subprocess, sys
pkgs = {}
for line in open(sys.argv[1]):
    name, ver, fn, dep, prov, order = line.rstrip("\n").split("\t")
    pkgs[name] = (ver, fn, dep)
cache = {}
def installed(n):
    if n not in cache:
        r = subprocess.run(["dpkg-query","-W","-f","${Status}",n], capture_output=True, text=True)
        cache[n] = r.returncode == 0 and "install ok installed" in r.stdout
    return cache[n]
def deps(s):
    out = []
    for part in s.split(","):
        alt = part.split("|")[0]
        alt = re.sub(r"\(.*?\)", "", alt).split(":")[0].strip()
        if alt: out.append(alt)
    return out
roots = ["libgtk-4-1", "gir1.2-gtk-4.0", "libgtk-4-common"]
need, seen, queue = [], set(), list(roots)
while queue:
    n = queue.pop(0)
    if n in seen: continue
    seen.add(n)
    if n not in pkgs or installed(n): continue
    need.append(n)
    queue.extend(d for d in deps(pkgs[n][2]) if d not in seen)
open(sys.argv[2], "w").write("".join(n + "\n" for n in need))
print("== %d packages to unpack: %s" % (len(need), " ".join(sorted(need))))
PY

# ---- 3/4. fetch and unpack -------------------------------------------------
fetch() {  # $1 = pool path
  base=$(awk -F'\t' -v p="$1" '$3==p{print $6}' "$WORK/idx/packages.tsv")
  case "$base" in
    *security*) url="$SEC/$1" ;;
    *)          url="$UBU/$1" ;;
  esac
  [ -f "$WORK/debs/$(basename "$1")" ] || curl -sS --max-time 180 -o "$WORK/debs/$(basename "$1")" "$url"
  dpkg-deb -x "$WORK/debs/$(basename "$1")" "$PREFIX"
}
while read -r n; do
  [ -n "$n" ] || continue
  fetch "$(awk -F'\t' -v n="$n" '$1==n{print $3}' "$WORK/idx/packages.tsv")"
done < "$WORK/idx/need.txt"
for extra in \
  pool/main/g/graphene/gir1.2-graphene-1.0_1.10.8-1_amd64.deb \
  pool/universe/f/fonts-inter/fonts-inter_3.19+ds-2_all.deb \
  pool/universe/x/xcompmgr/xcompmgr_1.1.8-1_amd64.deb
do
  fetch "$extra"
done

# Inter, so type is not measured on a fallback face
mkdir -p "$HOME/.local/share/fonts"
find "$PREFIX/usr/share/fonts" -name '*.otf' -exec cp -n {} "$HOME/.local/share/fonts/" \; 2>/dev/null || true
fc-cache -f >/dev/null 2>&1 || true

# ---- 5. environment --------------------------------------------------------
LIBS="$PREFIX/usr/lib/x86_64-linux-gnu"
export LD_LIBRARY_PATH="$LIBS${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export GI_TYPELIB_PATH="$LIBS/girepository-1.0"
export XDG_DATA_DIRS="$PREFIX/usr/share:/usr/local/share:/usr/share"
export PKG_CONFIG_PATH="$LIBS/pkgconfig:$PREFIX/usr/share/pkgconfig"
export PATH="$PREFIX/usr/bin:$PATH"
export GDK_SCALE=2
export GSK_RENDERER=${GSK_RENDERER:-cairo}
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/tmp/zient-xdgrt}
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"

missing=$(ldd "$LIBS/libgtk-4.so.1" | grep -c 'not found' || true)
echo "== libgtk-4.so.1 unresolved libraries: $missing"
[ "$missing" = "0" ] || ldd "$LIBS/libgtk-4.so.1" | grep 'not found'

python3 -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk; print("== GTK %d.%d.%d on PyGObject %s" % (Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version(), gi.__version__))'

# ---- 6. render -------------------------------------------------------------
for mode in $MODES; do
  echo "== rendering $mode"
  RIG_OUT="$RIG_OUT" xvfb-run -a -s "-screen 0 2880x1800x24 -nolisten tcp" \
    sh -c 'xcompmgr >/dev/null 2>&1 & sleep 1.2; python3 "$0" '"$mode"'; kill %1 2>/dev/null' "$HERE/render.py"
done
echo "== screenshots in $RIG_OUT"
