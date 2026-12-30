#!/usr/bin/env bash
# Turn the installed tree into zient-wine_<version>-zient1_<arch>.deb.
#
#   package.sh --stage DIR --out DIR
#
# The package installs into /opt/zient/wine/<version> and adds one file to
# /usr: the zient-wine wrapper. Nothing in /usr/lib or /usr/share is touched, so
# this package can sit next to a second Wine or next to Proton.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$here/version.mk"

stage=""
out=""
debug_dir=""
while [ $# -gt 0 ]; do
  case "$1" in
    --stage) stage=$2; shift 2 ;;
    --out)   out=$2;   shift 2 ;;
    --debug-dir) debug_dir=$2; shift 2 ;;
    *) echo "package.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$stage" ] && [ -n "$out" ] || { echo "package.sh: --stage and --out are required" >&2; exit 2; }
case "$stage" in /*) ;; *) stage="$PWD/$stage" ;; esac
case "$out" in /*) ;; *) out="$PWD/$out" ;; esac
[ -n "$debug_dir" ] && case "$debug_dir" in /*) ;; *) debug_dir="$PWD/$debug_dir" ;; esac
[ -d "$stage$ZIENT_WINE_PREFIX/$WINE_VERSION" ] \
  || { echo "package.sh: no installed tree at $stage$ZIENT_WINE_PREFIX/$WINE_VERSION" >&2; exit 2; }

work=$(mktemp -d)
pkg="$work/pkg"
arch=$(dpkg --print-architecture)
version="$WINE_VERSION-zient${ZIENT_PACKAGE_REVISION:-1}"

echo "== tree"
install -d "$pkg$ZIENT_WINE_PREFIX"
cp -a "$stage$ZIENT_WINE_PREFIX/$WINE_VERSION" "$pkg$ZIENT_WINE_PREFIX/"
echo "$WINE_VERSION" > "$pkg$ZIENT_WINE_PREFIX/default"
install -d "$pkg/usr/bin"
cat > "$pkg/usr/bin/zient-wine" <<'ZE_WRAPPER'
#!/bin/sh
# Zient's entry point for Windows programs. The launcher calls this, and a
# person who opens a .exe from a file manager ends up here too.
#
# The runtime is a directory and not a path baked into this script, because
# Zient carries more than one Windows runtime. /opt/zient/wine/default names
# the one to use when nothing more specific asks for another.
set -e
root=/opt/zient/wine
version=${ZIENT_WINE_VERSION:-$(cat "$root/default" 2>/dev/null || true)}
if [ -z "$version" ] || [ ! -x "$root/$version/bin/wine" ]; then
  echo "zient-wine: no Windows runtime is installed under $root" >&2
  exit 1
fi
exec "$root/$version/bin/wine" "$@"
ZE_WRAPPER
chmod 755 "$pkg/usr/bin/zient-wine"

# The launcher is what a double-click reaches. It ships in this package because
# the two are useless apart: the runtime without a handler is something a person
# has to know how to call, and the handler without a runtime has nothing to run.
install -m 755 "$here/../launcher/zient-wine-run" "$pkg/usr/bin/zient-wine-run"
install -d "$pkg/usr/share/applications" "$pkg/usr/share/mime/packages"
install -m 644 "$here/../launcher/zient-wine-run.desktop" "$pkg/usr/share/applications/"
install -m 644 "$here/../launcher/zient-windows.xml" "$pkg/usr/share/mime/packages/zient-windows.xml"

# What the launcher fetches when a game asks for Proton: the pinned build and its
# checksum, so a machine can decide that without the repository.
install -d "$pkg/usr/share/zient/windows"
install -m 644 "$here/../proton/version.json" "$pkg/usr/share/zient/windows/proton.json"

# The compatibility database, where the launcher looks for it. It ships empty
# today, on purpose: an entry exists only after somebody ran the program, and
# nothing has run yet. Shipping the directory means the launcher's lookup is the
# real one from the first entry onward rather than a path that appears later.
install -d "$pkg/usr/share/zient/windows/compat"
cp -a "$here/../compat/entries" "$here/../compat/schema" "$pkg/usr/share/zient/windows/compat/"

echo "== strip"
# Wine is built with -g and the debug information is most of the package: 231 MB
# in run 6. Nobody on a released system reads it, and the image carries Wine on
# every install. The symbols are kept, when a directory is given, so we can still
# read a crash dump from our own builds; they are not shipped to anyone.
elfs_stripped=0
pe_stripped=0
pe_skipped=0
while IFS= read -r -d '' f; do
  desc=$(file -b "$f" 2>/dev/null || true)
  case "$desc" in
    ELF*dynamically\ linked*)
      if [ -n "$debug_dir" ]; then
        rel=${f#"$pkg"/}
        install -d "$debug_dir/$(dirname "$rel")"
        objcopy --only-keep-debug "$f" "$debug_dir/$rel.debug" 2>/dev/null || true
      fi
      strip --strip-debug --remove-section=.comment --remove-section=.note "$f" 2>/dev/null || true
      elfs_stripped=$((elfs_stripped + 1)) ;;
    PE32*)
      case "$desc" in
        PE32+*) pe_strip=x86_64-w64-mingw32-strip ;;
        *)      pe_strip=i686-w64-mingw32-strip ;;
      esac
      if command -v "$pe_strip" > /dev/null 2>&1; then
        "$pe_strip" --strip-debug "$f" 2>/dev/null || true
        pe_stripped=$((pe_stripped + 1))
      else
        pe_skipped=$((pe_skipped + 1))
      fi ;;
  esac
done < <(find "$pkg" -type f -print0)
echo "   stripped $elfs_stripped ELF files and $pe_stripped Windows modules"
if [ "$pe_skipped" -gt 0 ]; then
  echo "   warning: $pe_skipped Windows modules could not be stripped: no mingw strip on this machine"
fi

echo "== the clocks inside the Windows modules"
# Two builds of one source still differed in 1597 modules at the same size and the
# same mode - the linked ones and the ten .winmd files widl writes, which no linker
# touches - so this is not one tool's flag to fix. A pass over the finished tree
# covers every producer, needs no cooperation from any of them, and its correctness
# is checkable in one line: after it, two builds of one source must produce equal
# manifests. It runs after strip because strip is the last thing that rewrites the
# modules, and before the tree is pinned to the epoch and packed.
python3 "$here/zero-pe-clocks.py" "$pkg"

echo "== the sections, hashed"
# The manifest names the file; this names the section. If two builds still differ
# after the clock pass, one hash per section is enough to compare two runs without
# either artifact, and the section whose hash moved is where the remaining field
# lives. It reads the tree after strip and after the pass, so it measures what
# ships rather than what was built.
#
# acledit.dll is the module every comparison so far has named first, and one
# .winmd is here because widl writes those with no linker in the path - if they
# are among the survivors, their cause is not one any linker reasoning covers.
objdump=""
for candidate in x86_64-w64-mingw32-objdump i686-w64-mingw32-objdump; do
  if command -v "$candidate" > /dev/null 2>&1; then objdump=$candidate; break; fi
done
if [ -z "$objdump" ]; then
  echo "   no mingw objdump on this machine, so no section hashes"
else
  winmd=$(find "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/share/wine/winmd" -name '*.winmd' -print -quit 2>/dev/null || true)
  for module in \
      "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/i386-windows/acledit.dll" \
      "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/x86_64-windows/acledit.dll" \
      "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/i386-windows/arp.exe" \
      "$winmd"; do
    if [ -z "$module" ]; then
      echo "   no .winmd in the tree"
      continue
    fi
    if [ ! -f "$module" ]; then
      echo "   ${module#"$pkg"}: not in the tree"
      continue
    fi
    echo "   ${module#"$pkg"}"
    table=$("$objdump" -h "$module" 2>/dev/null || true)
    if [ -z "$table" ]; then
      echo "     no section table"
      continue
    fi
    # Only the hex payload is hashed, not objdump's header lines: those carry the
    # path, and a hash that moves because the build directory moved is the kind of
    # false lead this whole exercise is about.
    printf '%s\n' "$table" | awk '$1 ~ /^[0-9]+$/ { print $2 }' | while IFS= read -r section; do
      sum=$("$objdump" -s -j "$section" "$module" 2>/dev/null | sed -n '/^ [0-9a-f]/p' | sha256sum | cut -d' ' -f1)
      printf '     %-18s %s\n' "$section" "$sum"
    done
    # The sections answer "did a section move"; this answers the other half. The
    # headers are in no section hash, and two of the three fields in them that can
    # differ between builds of one source are invisible everywhere else: CheckSum,
    # which nothing in our pipeline recomputes, and the COFF symbol table pointer
    # and count, which a tool that leaves symbols behind shows and nothing else
    # does. A .winmd is the sharpest case - one section, and a header that is a
    # static initialiser with everything but the checksum at a constant.
    python3 "$here/pe-headers.py" "$module" | sed 's/^/     /'
  done
fi

# The typelib is the one class of file the pass cannot reach: it is not a PE, so
# the signature test skips it, and yet it differs in every pair we have taken.
# widl pins its custom-data time to 2147483647 and its module MVID to a static
# GUID, so the moving bytes are somewhere no instrument has looked. Block hashes
# are enough: two runs' logs differ at an offset, and the sixteen bytes printed
# beside each block make that offset readable straight out of the log.
tlb="$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/i386-windows/activeds.tlb"
if [ -f "$tlb" ]; then
  tlb_size=$(stat -c %s "$tlb")
  echo "   ${tlb#"$pkg"} ($tlb_size bytes, 512-byte blocks)"
  offset=0
  while [ "$offset" -lt "$tlb_size" ]; do
    sum=$(dd if="$tlb" bs=512 skip=$((offset / 512)) count=1 2>/dev/null | sha256sum | cut -d' ' -f1)
    hex=$(dd if="$tlb" bs=1 skip="$offset" count=16 2>/dev/null | od -An -tx1 | tr -s ' \n' ' ')
    printf '     %6d %s %s\n' "$offset" "$sum" "$hex"
    offset=$((offset + 512))
  done
  # The file itself, into the output directory, so the workflow can carry it into
  # the run record. Two runs' copies can then be diffed byte by byte offline with
  # no further build, and the first differing offset plus its surroundings names
  # the structure in one pass instead of a block map. The block hashes stay: they
  # cost nothing and they say whether the spread is uniform.
  # The first 512 bytes in hex, sixteen to a line with their offsets. The page
  # hashes say page 0 moves and nothing else does, and the first sixteen bytes are
  # the same in both runs, so whatever changes sits inside this block. Two runs'
  # dumps diff to the byte and the field names itself, without another build.
  echo "   first 512 bytes, sixteen to a line"
  od -Ax -tx1 -v -N 512 -w16 "$tlb" | sed 's/^/     /'
  # The output directory is made here and not only at the build step below,
  # because this copy comes first: run 54 stopped on it with "No such file or
  # directory" and never reached the page hashes, which is the number the pair
  # was taken for. Creating it twice is free.
  install -d "$out"
  cp "$tlb" "$out/activeds.tlb"
  echo "   copied ${tlb#"$pkg"} into $(basename "$out")/activeds.tlb for the record"
else
  echo "   no i386-windows/activeds.tlb in the tree"
fi

echo "== every page, hashed"
# The page that differs is the answer, and this needs no structure parsing at all:
# 4 KiB reads, one hash each. Page 0 is the headers, the signature or the section
# table; the last page is the symbol table or the tail padding; a middle page is
# section data, which the per-section hex would already have caught, so a middle
# page would be a surprise worth having. One code path covers the modules and the
# typelib, which matters because the eight .tlb files have no sections and no
# linker in their history - if one mechanism explains both classes the fix is one
# thing, and if it does not, these numbers say so.
page_size=4096
for page_file in \
    "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/i386-windows/acledit.dll" \
    "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/x86_64-windows/acledit.dll" \
    "$pkg$ZIENT_WINE_PREFIX/$WINE_VERSION/lib/wine/i386-windows/activeds.tlb"; do
  if [ ! -f "$page_file" ]; then
    echo "   ${page_file#"$pkg"}: not in the tree"
    continue
  fi
  page_bytes=$(stat -c %s "$page_file")
  page_count=$(( (page_bytes + page_size - 1) / page_size ))
  echo "   ${page_file#"$pkg"} ($page_bytes bytes, $page_count pages)"
  page=0
  while [ "$page" -lt "$page_count" ]; do
    page_sum=$(dd if="$page_file" bs=$page_size skip="$page" count=1 2>/dev/null | sha256sum | cut -d' ' -f1)
    printf '     page %4d %s\n' "$page" "$page_sum"
    page=$((page + 1))
  done
done

echo "== dependencies"
# Wine's own binaries are ELF and need their libraries declared. The PE side
# (.dll and .exe under share/wine) is static and must not be passed here.
depends=""
if command -v dpkg-shlibdeps >/dev/null 2>&1; then
  tmp=$(mktemp -d)
  mkdir -p "$tmp/debian"
  printf 'Source: zient-wine\n\nPackage: zient-wine\nArchitecture: any\n' > "$tmp/debian/control"
  # Only dynamically linked files: wine-preloader is static, and a static
  # binary makes dpkg-shlibdeps give up on the whole list instead of skipping it.
  # `file` pads its output into columns once there is more than one path, so the
  # space between the colon and ELF is not one space and not always the same.
  elfs=$(find "$pkg" -type f -print0 | xargs -0 file 2>/dev/null \
         | grep -E ':[[:space:]]+ELF .*dynamically linked' | cut -d: -f1)
  if [ -n "$elfs" ]; then
    depends=$( cd "$tmp" && dpkg-shlibdeps -O $elfs 2>"$tmp/err" | sed -n 's/^shlibs:Depends=//p' || true )
    if [ -z "$depends" ]; then
      echo "package.sh: dpkg-shlibdeps produced nothing; it said:" >&2
      cat "$tmp/err" >&2
    fi
  fi
  rm -rf "$tmp"
fi
if [ -z "$depends" ]; then
  # A package with no declared libraries is worse than a wrong list, because
  # the system cannot repair it later. This is the minimum Wine links against.
  depends="libc6, libfreetype6, libgnutls30"
  echo "package.sh: falling back to a fixed dependency list: $depends" >&2
fi

# The launcher is Python, and dpkg-shlibdeps cannot see that.
case ", $depends," in
  *", python3,"*) ;;
  *) depends="$depends, python3" ;;
esac

echo "== control"
# Recommends, not Depends: wine-mono and wine-gecko keep a .NET program or an
# embedded browser from ever showing a download dialog, and umu-launcher is what
# starts Proton for a game. They are separate packages because they are separate
# concerns, and Wine runs without them - an install that cannot reach them is
# still a working Wine, so they are recommendations rather than requirements.
# Installed-Size was the last number in this package that was not derived from
# content. du counts allocated blocks, and two builds of a byte-identical tree
# counted 695336 KiB and 695324 KiB - twelve kilobytes apart with every file the
# same size and the same sha256 - which changed this line of the control file and
# so the digest of the .deb. --apparent-size sums the files' sizes instead, so
# the same tree gives the same number wherever and whenever it is built.
size=$(du -sk --apparent-size "$pkg" | cut -f1)
install -d "$pkg/DEBIAN"
cat > "$pkg/DEBIAN/control" <<ZE_CONTROL
Package: zient-wine
Version: $version
Architecture: $arch
Maintainer: Zient <root@zient.os>
Installed-Size: $size
Depends: $depends
Provides: wine, wine64
Recommends: zient-wine-runtimes, python3-umu-launcher
Conflicts: wine, wine64, wine32, wine32:i386
Section: otherosfs
Priority: optional
Homepage: https://github.com/SENESO/Zient
Description: Zient's build of Wine, the layer that runs Windows programs
 Wine $WINE_VERSION built from WineHQ's source with Zient's patch queue applied,
 installed under $ZIENT_WINE_PREFIX/$WINE_VERSION so that more than one Windows
 runtime can live on the same machine. /usr/bin/zient-wine runs the runtime
 named in $ZIENT_WINE_PREFIX/default.
ZE_CONTROL

echo "== build"
install -d "$out"
deb="$out/zient-wine_${version}_${arch}.deb"
# A new MIME type and a new handler are only seen after these two run. Both are
# best-effort: a system without them still installs, it just does not know yet.
cat > "$pkg/DEBIAN/postinst" <<'ZE_POST'
#!/bin/sh
set -e
if command -v update-mime-database > /dev/null 2>&1; then update-mime-database /usr/share/mime || true; fi
if command -v update-desktop-database > /dev/null 2>&1; then update-desktop-database /usr/share/applications || true; fi
exit 0
ZE_POST
cp "$pkg/DEBIAN/postinst" "$pkg/DEBIAN/postrm"
chmod 755 "$pkg/DEBIAN/postinst" "$pkg/DEBIAN/postrm"

# Reproducible: the same source should produce the same bytes, so that a
# differing digest means different content rather than a different clock. Every
# timestamp in the tree is set to one fixed value - the commit's own time, so the
# same commit always gives the same number - and dpkg-deb is given the same value
# through SOURCE_DATE_EPOCH for the ar header it writes.
epoch=${SOURCE_DATE_EPOCH:-${WINE_RELEASE_EPOCH:-1768262400}}
export SOURCE_DATE_EPOCH=$epoch
find "$pkg" -exec touch -h -d "@$epoch" {} + 2>/dev/null || true
dpkg-deb --root-owner-group -Zxz --build "$pkg" "$deb" > /dev/null

# What is inside, file by file, written beside the package so two builds can be
# compared by name instead of by a digest that only says "different". Two pairs
# have now disagreed on the digest (runs 39 and 41, then 42 and 43) and each time
# the only way to name the file that moved was to guess at it.
#
# The control archive is in here for a reason that has nothing to do with the
# files: Depends comes from dpkg-shlibdeps, which resolves against whatever
# libraries the runner has installed at that moment, and the runner installs its
# dependencies fresh from apt on every run. A publish in noble-updates between
# two runs moves a shlibs minimum, Depends changes, and the digest changes while
# every file in the tree is identical. Without the control lines that reads as
# "identical tree, different bytes" with nothing to point at.
manifest="$out/$(basename "$deb" .deb).manifest.txt"
{
  printf '# package %s %s %s\n' "$(dpkg-deb -f "$deb" Package)" "$version" "$arch"
  printf '# deb %s\n' "$(basename "$deb")"
  printf '# sha256 %s\n' "$(sha256sum "$deb" | cut -d' ' -f1)"
  printf '# control\n'
  for field in Package Version Architecture Depends Installed-Size; do
    printf 'control %s %s\n' "$field" "$(dpkg-deb -f "$deb" "$field" 2>/dev/null || true)"
  done
  ctl=$(mktemp -d)
  if dpkg-deb --control "$deb" "$ctl" 2>/dev/null; then
    ( cd "$ctl" && find . -type f -printf '%P\n' | LC_ALL=C sort | while IFS= read -r f; do
        printf 'control-file %s %s\n' "$(sha256sum "$f" | cut -d' ' -f1)" "$f"
      done )
  fi
  rm -rf "$ctl"
  printf '# tree\n'
  # DEBIAN is not part of the data archive; its files are the control lines above.
  ( cd "$pkg" && find . -path ./DEBIAN -prune -o -type f -printf '%m %s %P\n' | LC_ALL=C sort -k3 | while read -r mode size path; do
      printf 'file %s %s %s %s\n' "$mode" "$size" "$(sha256sum "$path" | cut -d' ' -f1)" "$path"
    done )
  ( cd "$pkg" && find . -path ./DEBIAN -prune -o -type l -printf '%P %l\n' | LC_ALL=C sort | while read -r path target; do
      printf 'link %s %s\n' "$path" "$target"
    done )
  # The tree hashes above say what the files are; these say what the archive
  # wrote around them. dpkg-deb takes each member's mtime from the file on disk,
  # and that is pinned by the touch above - a step that cannot fail loudly,
  # because it ends in `|| true`. If it misses anything, the tree hashes match
  # perfectly and the .deb still differs. With the members listed, a stamp that
  # is not the epoch names the culprit in one line, and a listing that is all
  # epoch rules the packaging layer out for good.
  printf '# members\n'
  dpkg-deb --fsys-tarfile "$deb" 2>/dev/null | tar -tvf - --full-time --numeric-owner 2>/dev/null \
    | sed 's/^/member /' || true
  printf '# ar\n'
  if command -v ar > /dev/null 2>&1; then ar tv "$deb" 2>/dev/null | sed 's/^/ar /' || true; fi
} > "$manifest"
echo "   manifest $(basename "$manifest"): $(grep -c '^file ' "$manifest" || true) files, $(grep -c '^control-file ' "$manifest" || true) control files"

rm -rf "$work"
bytes=$(stat -c %s "$deb")
mb=$(( (bytes + 1048575) / 1048576 ))
echo "   $deb"
echo "   $(sha256sum "$deb" | cut -d' ' -f1)  ${mb} MB"

# A size limit, not a note. The image carries this package on every install, and
# a package that grows past what the image can afford has to stop here rather
# than at the point where somebody notices the download.
max_mb=${ZIENT_WINE_MAX_DEB_MB:-120}
if [ "$mb" -gt "$max_mb" ]; then
  echo "package.sh: the package is ${mb} MB, over the ${max_mb} MB limit" >&2
  echo "package.sh: the largest files in it:" >&2
  dpkg-deb -c "$deb" | awk '$3 > 0 {printf "   %6.1f MB  %s\n", $3/1048576, $6}' \
    | sort -rn | sed -n '1,10p' >&2 || true
  exit 1
fi
