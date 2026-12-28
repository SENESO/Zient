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

echo "== a prefix is created with no dialog"
# Behaviour, not a usage string. Two things have to be true, and neither can be
# read out of wineboot --help:
#   the option is accepted (unpatched wineboot rejects it and exits 1), and
#   nothing appears on the screen while the prefix is built.
# The directory is created first on purpose: when the prefix does not exist at
# all, Wine's loader creates it itself and runs wineboot --init without --quiet,
# so the dialog comes from the loader and not from the call. The launcher does
# the same thing, and this is where that is recorded.
fresh="$work/fresh"
mkdir -p "$fresh"
WINEPREFIX="$fresh" xvfb-run -a bash -c '
  # Count windows that appear while wineboot runs, not windows in total: a bare
  # X server always reports one, and that one is not ours.
  base=$(xdotool search --onlyvisible --name ".*" 2>/dev/null | wc -l)
  zient-wine wineboot --init --quiet & pid=$!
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
  || fail "wineboot --init --quiet did not finish cleanly (its output is above; an unpatched wineboot refuses the option)"
grep -q 'extra_windows=0' "$work/quiet.log" \
  || fail "wineboot --init --quiet put a window on the screen while it worked"
[ -d "$fresh/drive_c/windows" ] || fail "wineboot --init --quiet did not create a prefix"

echo "== and the option it accepted is in its usage text"
# Secondary, and only after the behaviour above has passed: a usage line that
# lies about an option is a small thing, but it is the thing a person reads.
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
