#!/bin/sh
# Zient repository checks. Run from anywhere: `./tests/run.sh`.
set -eu
cd "$(dirname "$0")/.."

# mkosi.extra is copied into the image byte for byte, so a __pycache__ written
# next to a module there would be shipped to users. The tests import those
# modules and py_compile compiles them; this sends every cache to /tmp instead.
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPYCACHEPREFIX="${TMPDIR:-/tmp}/zient-pycache"

echo "== shell syntax"
sh -n mkosi.postinst.chroot
sh -n tests/run.sh
echo "   ok"

echo "== python syntax"
for script in \
    mkosi.extra/usr/lib/zient/hwd/zient-hwd \
    mkosi.extra/usr/lib/zient/firstboot/zient-firstboot \
    mkosi.extra/usr/lib/zient/wine/zient-wine; do
    python3 -m py_compile "$script"
done
echo "   ok"

echo "== unit tests"
# The counts are printed as a line with a fixed prefix, and .github/workflows/
# tests.yml greps for it. A suite that collects nothing - an import that fails
# into a skip, a discovery path that matches no file - prints no "Ran N tests"
# line, and a job that cannot say what ran must fail rather than pass quietly.
unit_log="${TMPDIR:-/tmp}/zient-unittest.log"
if ! python3 -m unittest discover -s tests -p 'test_*.py' >"$unit_log" 2>&1; then
    cat "$unit_log"
    echo "ZIENT-TESTS-FAILED the unit tests did not pass"
    exit 1
fi
cat "$unit_log"
ran=$(sed -n 's/^Ran \([0-9][0-9]*\) tests\{0,1\}.*/\1/p' "$unit_log" | tail -1)
skipped=$(sed -n 's/.*skipped=\([0-9][0-9]*\).*/\1/p' "$unit_log" | tail -1)
if [ -z "$ran" ]; then
    echo "ZIENT-TESTS-NO-SUMMARY the unit tests printed no 'Ran N tests' line, so what ran cannot be said"
    exit 1
fi
[ -n "$skipped" ] || skipped=0
echo "ZIENT-TESTS-RAN ran=$ran skipped=$skipped"

echo "== preflight (repository only)"
find mkosi.extra -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
./tools/preflight.py --repository-only >/dev/null
echo "   ok"

echo "== apt chains (local half: the key, the signature, the pinning)"
./tools/verify-repos.py --offline >/dev/null
echo "   ok"

echo "== recipes"
python3 mkosi.extra/usr/lib/zient/wine/zient-wine \
    --runtimes mkosi.extra/usr/share/zient/wine/runtimes.json \
    --recipes-dir mkosi.extra/usr/share/zient/wine/recipes \
    validate

echo "== mkosi configuration"
if python3 -c 'import mkosi' 2>/dev/null; then
    mkosi summary >/dev/null && echo "   mkosi summary: ok"
else
    echo "   mkosi not importable here; skipping (docs/verification.md records what was checked)"
fi
