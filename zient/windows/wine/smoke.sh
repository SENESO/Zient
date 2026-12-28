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

echo "== our wineboot takes --quiet"
if ! zient-wine wineboot --help 2>&1 | grep -q -- '--quiet'; then
  fail "wineboot does not list --quiet, so the quiet patch is not in the build"
fi

echo "== a prefix is created with no dialog"
# --init forces the prefix build; --quiet is our patch. Without it wineboot
# refuses the option and exits 1, so this failing means the patch is gone.
if ! xvfb-run -a zient-wine wineboot --init --quiet; then
  fail "wineboot --init --quiet did not finish"
fi
[ -d "$WINEPREFIX/drive_c/windows" ] || fail "no prefix at $WINEPREFIX after wineboot"

echo "== the prefix records the runtime that built it"
runtime=$(zient-wine reg query 'HKLM\Software\Zient' /v WineRuntime 2>/dev/null || true)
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
ver=$(xvfb-run -a zient-wine cmd /c ver 2>/dev/null | tr -d '\r' || true)
echo "   $ver"
case "$ver" in
  *"10.0."*|*"Windows 10"*) ;;
  *) fail "cmd /c ver printed '$ver', which is not the Windows 10 version string this build reports" ;;
esac

echo "smoke: every check passed"
