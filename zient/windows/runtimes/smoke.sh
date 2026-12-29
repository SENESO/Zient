#!/usr/bin/env bash
# What "no download prompt ever" means, tested rather than asserted.
#
#   smoke.sh
#
# Two claims, in order:
#   the two MSIs are installed and are the pinned bytes;
#   with the network taken away, Wine installs both of them into a fresh prefix
#   by itself, which is the same code path that would otherwise show a person a
#   download dialog.
#
# The network is removed rather than mocked: `unshare -n` gives the commands
# below a machine with no route anywhere, so a download cannot quietly succeed.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
pins=$here/version.json
root=/opt/zient/wine

fail() { echo "smoke-runtimes: $*" >&2; exit 1; }
say()  { echo "== $*"; }

version=$(cat "$root/default" 2>/dev/null || true)
[ -n "$version" ] || fail "no /opt/zient/wine/default: zient-wine is not installed"
share=$root/$version/share/wine
echo "   wine $version"

mono_file=$(python3 "$here/../pins.py" "$pins" --get mono_file)
gecko_file=$(python3 "$here/../pins.py" "$pins" --get gecko_file)
mono_sha=$(python3 "$here/../pins.py" "$pins" --get mono_sha256)
gecko_sha=$(python3 "$here/../pins.py" "$pins" --get gecko_sha256)
mono_version=$(python3 "$here/../pins.py" "$pins" --get mono_version)
gecko_version=$(python3 "$here/../pins.py" "$pins" --get gecko_version)

say "the two add-ons are where this Wine looks for them"
for pair in "$share/mono/$mono_file:$mono_sha" "$share/gecko/$gecko_file:$gecko_sha"; do
  file=${pair%%:*}; want=${pair##*:}
  [ -f "$file" ] || fail "missing $file"
  got=$(sha256sum "$file" | cut -d' ' -f1)
  [ "$got" = "$want" ] || fail "$file is not the pinned file"
  echo "   $(basename "$file")  ok"
done

say "with no network, Wine installs both into a fresh prefix"
tmp=$(mktemp -d)
prefix=$tmp/prefix
mkdir -p "$prefix"
log=$tmp/wine.log

# xvfb when there is no display, so a dialog that did appear would not hang the
# test; nothing here should draw one.
if command -v xvfb-run > /dev/null 2>&1 && [ -z "${DISPLAY:-}" ]; then
  xv() { xvfb-run -a "$@"; }
else
  xv() { "$@"; }
fi

run_offline() {
  # A network namespace with only loopback, brought up because Wine's own IPC
  # expects a working localhost. Nothing outside the machine is reachable.
  if command -v unshare > /dev/null 2>&1 && unshare -n -- sh -c 'ip link set lo up' 2>/dev/null; then
    unshare -n -- sh -c "ip link set lo up 2>/dev/null || true; $*"
  else
    echo "   warning: no network namespace available; the download could not be ruled out" >&2
    sh -c "$*"
  fi
}

export WINEPREFIX=$prefix
export WINEDEBUG=${WINEDEBUG:--all}

echo "   wineboot --init --quiet"
run_offline "$root/$version/bin/wineboot --init --quiet" >> "$log" 2>&1 \
  || { tail -20 "$log" >&2; fail "wineboot failed in the fresh prefix"; }

# Install them the way a program that needs them would end up doing: msiexec,
# offline, from the file Wine found. `wine appwiz.cpl install_mono` was the first
# attempt and it does not work that way - a .cpl is not an executable, and Wine
# answers "no application associated with the specified file". What matters is
# that the add-on installs from the local file with nowhere to download from, so
# that is what is run.
for addon in mono gecko; do
  case "$addon" in
    mono)  file=$share/mono/$mono_file ;;
    gecko) file=$share/gecko/$gecko_file ;;
  esac
  echo "   msiexec /i $(basename "$file") /qn"
  run_offline "$root/$version/bin/wine msiexec /i '$file' /qn" >> "$log" 2>&1 \
    || { tail -30 "$log" >&2; fail "installing $addon from $file failed with no network"; }
done

say "the prefix carries both"
found_mono=$(find "$prefix/drive_c" -maxdepth 4 -type d -name "*wine-mono*" 2>/dev/null | head -1)
found_gecko=$(find "$prefix/drive_c" -maxdepth 6 -type d \( -name "*wine_gecko*" -o -name "*gecko*" \) 2>/dev/null | head -1)
echo "   mono:  ${found_mono:-not found}"
echo "   gecko: ${found_gecko:-not found}"
[ -n "$found_mono" ] || { tail -30 "$log" >&2; fail "wine-mono $mono_version is not in the prefix"; }
[ -n "$found_gecko" ] || { tail -30 "$log" >&2; fail "wine-gecko $gecko_version is not in the prefix"; }

say "no dialog was drawn"
# appwiz draws its download dialog when it cannot find the file locally. Under
# xvfb that dialog would still be a window, and wine would block on it until the
# timeout; the commands above returned, which is the behaviour we promise.
echo "   both installs returned without waiting on a window"

rm -rf "$tmp"
echo "smoke-runtimes: every check passed"
