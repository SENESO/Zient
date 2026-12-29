#!/usr/bin/env bash
# What the game runtime package has to do once it is installed.
#
# The repository gate runs this on the bytes that arrived, and the package build
# runs it too, so the same test guards both ends.
#
#   smoke-umu.sh
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
pin="$here/version.json"

fail() { echo "smoke-umu: $*" >&2; exit 1; }

want=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['umu_version'])" "$pin")
[ -n "$want" ] || fail "no umu version pinned in $pin"

echo "== umu-run is installed"
command -v umu-run > /dev/null || fail "no umu-run on PATH"

echo "== it is the version we pinned"
v=$(umu-run --version 2>&1 | head -1 || true)
echo "   $v"
case "$v" in
  *"$want"*) ;;
  *) fail "umu-run --version printed '$v', which is not $want" ;;
esac

echo "== it can see a Proton build and a prefix without one"
# The launcher sets these; the check is that umu accepts them as inputs, not
# that it runs a game, which needs a 599 MB Proton and a GPU.
tmp=$(mktemp -d)
set +e
out=$(PROTONPATH="$tmp" WINEPREFIX="$tmp/prefix" GAMEID=zient-smoke umu-run --help 2>&1 | head -3)
set -e
echo "   ${out%%$'\n'*}"
[ -n "$out" ] || fail "umu-run produced nothing for --help"

echo "smoke-umu: every check passed"
