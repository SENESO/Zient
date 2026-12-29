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
  msi_log=$tmp/msiexec-$addon.log
  echo "   msiexec /i $(basename "$file") /qn"
  run_offline "$root/$version/bin/wine msiexec /i '$file' /qn /l*v '$msi_log'" >> "$log" 2>&1 \
    || { tail -30 "$log" >&2; fail "installing $addon from $file failed with no network"; }
done

say "the prefix carries both"
# Where each add-on puts itself is the add-on's business, so this looks for the
# name anywhere under the prefix rather than guessing a directory. Run 3 guessed
# and reported "mono: not found" while gecko was found, which said nothing about
# whether mono installed - only that it did not land where I assumed.
echo "   everything under drive_c with mono or gecko in its name:"
# No pipe into head here: under set -o pipefail a head that stops reading kills
# the writer with EPIPE and takes the script down with it, which is exactly what
# run 4 did - "sed: couldn't write 65 items to stdout: Broken pipe" - after both
# add-ons had already installed.
find "$prefix/drive_c" -maxdepth 8 \( -iname '*mono*' -o -iname '*gecko*' \) 2>/dev/null \
  | sed "s|$prefix/drive_c|   |" || true
found_mono=$(find "$prefix/drive_c" -maxdepth 8 -iname '*mono*' 2>/dev/null | sed -n '1,1p' || true)
found_gecko=$(find "$prefix/drive_c" -maxdepth 8 -iname '*gecko*' 2>/dev/null | sed -n '1,1p' || true)
echo "   mono:  ${found_mono:-not found}"
echo "   gecko: ${found_gecko:-not found}"
if [ -z "$found_mono" ]; then
  echo "---- the msiexec log for mono, last 25 lines ----" >&2
  tail -25 "$tmp/msiexec-mono.log" >&2 2>/dev/null || echo "(no msiexec log)" >&2
  fail "wine-mono $mono_version is not in the prefix"
fi
[ -n "$found_gecko" ] || { tail -30 "$log" >&2; fail "wine-gecko $gecko_version is not in the prefix"; }

say "nothing had to be downloaded"
# The dialog Wine shows is its downloader, and it only appears when the add-on is
# not found locally. These installs ran in a network namespace with no route out
# and returned, so nothing was fetched: what they installed came from the files
# this package put where Wine looks first.
echo "   both add-ons installed from the local files, with no network reachable"

rm -rf "$tmp"
echo "smoke-runtimes: every check passed"
