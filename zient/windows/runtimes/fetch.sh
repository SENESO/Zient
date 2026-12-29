#!/usr/bin/env bash
# Fetch wine-mono and wine-gecko, and refuse anything that is not the pinned file.
#
#   fetch.sh --out DIR
#   fetch.sh --check DIR
#
# Wine asks for these two by name and version when a program needs .NET or an
# embedded browser. Without them beside it, Wine shows a download dialog, which
# is exactly the thing a person should never see. They are not built by us: they
# are WineHQ's own releases, so they are taken whole and pinned by sha256.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
pins=$here/version.json
mode=fetch
dir=""
while [ $# -gt 0 ]; do
  case "$1" in
    --out)   mode=fetch; dir=$2; shift 2 ;;
    --check) mode=check; dir=$2; shift 2 ;;
    *) echo "fetch.sh: unknown argument $1" >&2; exit 2 ;;
  esac
done
[ -n "$dir" ] || { echo "fetch.sh: --out or --check DIR is required" >&2; exit 2; }
mkdir -p "$dir"

fail() { echo "fetch.sh: $*" >&2; exit 1; }

# The keys this script reads, named once. A key the pins file does not carry is
# an error here, before anything is downloaded.
for key in mono_file mono_url mono_sha256 mono_bytes gecko_file gecko_url gecko_sha256 gecko_bytes; do
  python3 "$here/../pins.py" "$pins" --get "$key" > /dev/null \
    || fail "the pins file is missing $key"
done

take() {
  local file url sha bytes target
  file=$(python3 "$here/../pins.py" "$pins" --get "$1_file")
  url=$(python3 "$here/../pins.py" "$pins" --get "$1_url")
  sha=$(python3 "$here/../pins.py" "$pins" --get "$1_sha256")
  bytes=$(python3 "$here/../pins.py" "$pins" --get "$1_bytes")
  target=$dir/$file
  if [ "$mode" = fetch ] && [ ! -f "$target" ]; then
    echo "== $file"
    echo "   from $url"
    curl -fsSL --retry 3 --retry-delay 5 -o "$target.part" "$url" || fail "could not download $url"
    mv "$target.part" "$target"
  fi
  [ -f "$target" ] || fail "$target is not there"
  local got size
  got=$(sha256sum "$target" | cut -d' ' -f1)
  size=$(stat -c %s "$target")
  if [ "$got" != "$sha" ]; then
    fail "$file is not the pinned file: sha256 $got, pinned $sha"
  fi
  if [ "$size" != "$bytes" ]; then
    fail "$file is $size bytes, pinned $bytes"
  fi
  echo "   $file  $size bytes  sha256 ${sha:0:16}...  ok"
}

take mono
take gecko
echo "fetch.sh: both runtimes are the pinned files"
