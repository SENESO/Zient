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
# The whole output, and its exit code. Run 3 of umu-package lost the cause of a
# failure to a `| head -1`, which turned a Python traceback into one harmless
# looking line. A test that hides why it failed costs a whole run.
set +e
v=$(umu-run --version 2>&1)
rc=$?
set -e
echo "   exit $rc"
printf '%s\n' "$v" | sed 's/^/   | /'
if [ "$rc" -ne 0 ]; then
  case "$v" in
    *"pyzstd module"*|*"matches the architecture/OS/Python"*)
      # umu ships compiled extensions tagged for one Python version, and the
      # .deb is built per suite. A resolute build on a 24.04 machine fails
      # exactly here, and says so in a paragraph rather than in one line.
      built_for=$(dpkg -L python3-umu-launcher 2>/dev/null | grep -o 'cpython-3[0-9]*' | sed -n '1,1p' || true)
      have=$(python3 -c 'import sys; print("cpython-%d%d" % sys.version_info[:2])')
      fail "umu-run cannot import its compiled extensions: the package is built for ${built_for:-a Python this machine does not name} and this machine's python3 is $have. The build for this suite is a different .deb, not a missing dependency."
      ;;
  esac
  fail "umu-run --version failed with exit $rc; the whole output is above"
fi
case "$v" in
  *"$want"*) ;;
  *) fail "umu-run --version does not name $want; the whole output is above" ;;
esac

echo "== it can see a Proton build and a prefix without one"
# The launcher sets these; the check is that umu accepts them as inputs, not
# that it runs a game, which needs a 599 MB Proton and a GPU.
tmp=$(mktemp -d)
set +e
out=$(PROTONPATH="$tmp" WINEPREFIX="$tmp/prefix" GAMEID=zient-smoke umu-run --help 2>&1 | sed -n '1,3p')
set -e
echo "   ${out%%$'\n'*}"
[ -n "$out" ] || fail "umu-run produced nothing for --help"

echo "smoke-umu: every check passed"

# This line is a deliberate trigger, not litter: apt-repo can only publish from a
# successful package run, its half-hourly cron produced no runs at all in this
# repository (zero runs of event=schedule), and this workflow is the cheapest
# package run we have. Touching it is how a publish is requested on purpose.

# Second deliberate trigger, for the same reason as the first: apt-repo answers
# only to a successful package run and its cron has never fired here. This one
# asks for a publish after the rebuild-collision fix in publish.sh.
