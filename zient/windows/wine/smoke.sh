#!/usr/bin/env bash
# What the package has to do on a machine that has just installed it.
#
# The same script runs in two places, and that is the point: at the end of the
# package build, and again in the repository gate on the bytes that arrived.
# Every check here runs a program. A package that installs and then does nothing
# is the failure this catches.
#
#   smoke.sh
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$here/version.mk"

# The repository gate installs as root, and Wine wants a prefix owned by the
# user running it. Step down to the build user before anything creates one, and
# stay root only when there is no such user to step down to.
if [ "$(id -u)" = 0 ]; then
  target=${SUDO_USER:-runner}
  if [ "$target" != root ] && id "$target" > /dev/null 2>&1; then
    exec sudo -u "$target" -H env "PATH=$PATH" bash "$0" "$@"
  fi
fi

fail() { echo "smoke: $*" >&2; exit 1; }

# Wine needs a display even for wineboot, and this machine has none. Every wine
# command goes through xvfb: run 6 failed here because the first one did not,
# and the prefix creation it triggered had nowhere to draw.
xv() { xvfb-run -a "$@"; }

[ -n "${ZIENT_DEB:-}" ] && echo "smoke: testing $ZIENT_DEB"

work=$(mktemp -d)
# The prefix this test builds and then reads back. It is its own directory
# because the first command below creates it deliberately: see the note there.
fresh="$work/fresh"
mkdir -p "$fresh"
export WINEPREFIX="$work/prefix"
export WINEDEBUG=-all
export WINEDLLOVERRIDES="mscoree,mshtml="   # no mono or gecko download prompts in a smoke test

echo "== the package is installed"
dpkg -s zient-wine > /dev/null || fail "zient-wine is not installed"
[ -x /usr/bin/zient-wine ] || fail "no /usr/bin/zient-wine"
installed=$(dpkg-query -W -f '${Version}' zient-wine)
echo "   zient-wine $installed"
case "$installed" in
  "$WINE_VERSION"-*) ;;
  *) fail "the installed package is $installed, which is not a $WINE_VERSION build" ;;
esac

echo "== it is our Wine, at our version"
v=$(zient-wine --version 2>/dev/null || true)
echo "   $v"
case "$v" in
  *"$WINE_VERSION"*) ;;
  *) fail "zient-wine --version printed '$v', which is not $WINE_VERSION" ;;
esac

echo "== a prefix exists"
# Created without --quiet on purpose. When the prefix directory is empty or
# missing, Wine's loader creates it itself and runs wineboot --init with its own
# arguments, so the first dialog comes from the loader and not from the call we
# make. That is why the quiet option is proved below, on a prefix that already
# exists, where nothing else can put a window on the screen.
if ! out=$(WINEPREFIX="$fresh" xv zient-wine wineboot --init 2>&1); then
  printf '%s\n' "$out" | tail -20 | sed 's/^/   /'
  fail "wineboot --init did not finish"
fi
[ -d "$fresh/drive_c/windows" ] || fail "no prefix at $fresh after wineboot"

echo "== the installed wineboot is the one we built"
# Printed before the behaviour below, because if the behaviour fails this is what
# says whether the package carries the patch or the wrong program answered.
wb=/opt/zient/wine/$WINE_VERSION/lib/wine/x86_64-windows/wineboot.exe
if [ -f "$wb" ]; then
  echo "   $(sha256sum "$wb" | cut -d' ' -f1)  $(stat -c %s "$wb") bytes"
  echo "   $(strings "$wb" 2>/dev/null | grep -c "wait dialog" || true) single-byte, $(strings -el "$wb" 2>/dev/null | grep -c "wait dialog" || true) UTF-16 matches for the option"
else
  echo "   no $wb in the package"
fi

echo "== wineboot --quiet is accepted, and puts nothing on the screen"
# --update runs the same update_wineprefix() path the first run does. Unpatched,
# wineboot rejects --quiet and prints its usage; patched, it exits 0 with no
# dialog. Both facts are checked, and the window count is differential because a
# bare X server always reports one window that is not ours.
WINEPREFIX="$fresh" xvfb-run -a bash -c '
  base=$(xdotool search --onlyvisible --name ".*" 2>/dev/null | wc -l)
  zient-wine wineboot --update --quiet & pid=$!
  extra=0
  while kill -0 "$pid" 2>/dev/null; do
    n=$(xdotool search --onlyvisible --name ".*" 2>/dev/null | wc -l)
    d=$((n - base))
    [ "$d" -gt "$extra" ] && extra=$d
    sleep 0.2
  done
  wait "$pid"; rc=$?
  echo "extra_windows=$extra rc=$rc"
' > "$work/quiet.log" 2>&1 || true
sed 's/^/   /' "$work/quiet.log"
grep -q 'rc=0' "$work/quiet.log" \
  || fail "wineboot --update --quiet did not finish cleanly (an unpatched wineboot refuses the option and prints its usage)"
grep -q 'extra_windows=0' "$work/quiet.log" \
  || fail "wineboot --update --quiet put a window on the screen while it worked"

echo "== and the option it accepted is in its usage text"
help=$(xv zient-wine wineboot --help 2>&1 || true)
if ! printf '%s\n' "$help" | grep -q -- '--quiet'; then
  printf '%s\n' "$help" | tail -20 | sed 's/^/   /'
  fail "wineboot takes --quiet but does not list it in its usage text"
fi

echo "== the prefix records the runtime that built it"
runtime=$(WINEPREFIX="$fresh" zient-wine reg query 'HKLM\Software\Zient' /v WineRuntime 2>/dev/null || true)
echo "   $runtime"
case "$runtime" in
  *"$WINE_VERSION"*) ;;
  *) fail "HKLM\\Software\\Zient\\WineRuntime does not say $WINE_VERSION (got '$runtime')" ;;
esac
case "$runtime" in
  *@PACKAGE_VERSION@*) fail "the prefix got the unsubstituted placeholder instead of a version" ;;
esac

echo "== the launcher opens a Windows program from its file"
# A real PE program that ships with Wine, so this is the launcher doing its job
# on a Windows program and not on a fixture made for the test.
pe_dir=/opt/zient/wine/$WINE_VERSION/lib/wine/x86_64-windows
decision=$(zient-wine-run --dry-run "$pe_dir/notepad.exe" 2>&1 || true)
case "$decision" in
  *'"runtime": "wine"'*) echo "   notepad.exe is planned as a Wine program" ;;
  *) fail "the launcher does not plan a real Windows program for Wine (it said: $decision)" ;;
esac
echo "== a game is planned through Proton, from the pins this package ships"
# Dry run only. The point here is that the launcher reads the pin and builds the
# umu command; fetching 599 MB of Proton is not something a package build does,
# and umu itself is proved by its own package's smoke test.
pin=$(python3 -c "import json;print(json.load(open('/usr/share/zient/windows/proton.json'))['proton_version'])")
game=$(zient-wine-run --dry-run --proton "$pe_dir/notepad.exe" 2>&1 || true)
case "$game" in
  *'"runtime": "proton"'*) echo "   runtime: proton" ;;
  *) fail "the launcher does not plan a game through Proton (it said: $game)" ;;
esac
case "$game" in
  *"$pin"*) echo "   proton build: $pin" ;;
  *) fail "the plan does not name the pinned Proton $pin (it said: $game)" ;;
esac
case "$game" in
  *'umu-run'*) echo "   started by umu-run" ;;
  *) fail "the plan does not start umu-run (it said: $game)" ;;
esac
case "$game" in
  *prefixes/proton*) echo "   its own prefix" ;;
  *) fail "a game does not get its own prefix (it said: $game)" ;;
esac

launched=$(ZIENT_WINE_PREFIX="$fresh" xv zient-wine-run "$pe_dir/cmd.exe" /c ver 2>&1 | tr -d '\r' || true)
echo "   $launched"
case "$launched" in
  *"10.0."*) ;;
  *) fail "the launcher did not run a Windows program (it said: $launched)" ;;
esac

echo "== a Windows program runs and says what it is"
# Wine's cmd prints the Windows version, not the Wine one: this is the check
# that a real Windows program started and answered.
ver=$(WINEPREFIX="$fresh" xv zient-wine cmd /c ver 2>/dev/null | tr -d '\r' || true)
echo "   $ver"
case "$ver" in
  *"10.0."*|*"Windows 10"*) ;;
  *) fail "cmd /c ver printed '$ver', which is not the Windows 10 version string this build reports" ;;
esac

echo "smoke: every check passed"
