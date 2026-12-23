#!/usr/bin/env bash
# What the package has to do on a machine that has just installed it.
#
# Runs after `dpkg -i` in the workflow. Every check here is a program that
# actually runs, not a file that exists: a package that installs and does
# nothing is the failure this catches.
#
#   smoke.sh
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$here/version.mk"

fail() { echo "smoke: $*" >&2; exit 1; }

work=$(mktemp -d)
export WINEPREFIX="$work/prefix"
export WINEDEBUG=-all
export WINEDLLOVERRIDES="mscoree,mshtml="   # no mono or gecko download prompts in a smoke test

echo "== the package is installed"
dpkg -s zient-wine > /dev/null || fail "zient-wine is not installed"
[ -x /usr/bin/zient-wine ] || fail "no /usr/bin/zient-wine"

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
# --init forces the prefix build; --quiet is our patch. Without it, wineboot
# refuses the option and exits 1, so this line failing means the patch is gone.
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
ver=$(xvfb-run -a zient-wine cmd /c ver 2>/dev/null | tr -d '\r' || true)
echo "   $ver"
case "$ver" in
  *"Windows 10"*) ;;
  *) fail "cmd /c ver printed '$ver', which is not a Windows 10 version string" ;;
esac

echo "smoke: every check passed"
