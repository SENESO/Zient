#!/bin/sh
# Publish one stage of the installer run to the ci-results branch, where a run
# that is still going is visible while it goes.
#
#   iso/ci/publish.sh <stage> <file>...
#
# Everything this writes goes under installer/, so a run of the desktop workflow
# writing its own screenshots at the top of the branch and a run of this one
# never fight over the same paths. Pushes are rebased and retried: the desktop
# workflow pushes to this branch too, and losing the race must not lose the
# photos.
set -eu

STAGE=${1:?pass a stage name}
shift

: "${TOKEN:?TOKEN must be set: the workflow token with contents: write}"
: "${REPOSITORY:?REPOSITORY must be set: owner/name}"
RUN=${RUN:-0}

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT INT TERM
URL="https://x-access-token:${TOKEN}@github.com/${REPOSITORY}.git"

say() { printf 'publish: %s\n' "$*"; }

# The token is in the URL, so git's own output has to be filtered before it
# reaches a log: one failed push should not print a credential.
quiet() { "$@" 2>&1 | sed "s|${TOKEN}|<token>|g" | tail -5; }

if ! quiet git clone --depth 1 --branch ci-results "$URL" "$WORK/branch" >/dev/null; then
    say "no ci-results branch yet; creating it"
    quiet git clone --depth 1 "$URL" "$WORK/branch" || exit 1
    git -C "$WORK/branch" checkout --orphan ci-results
    git -C "$WORK/branch" rm -rf . >/dev/null 2>&1 || true
fi

mkdir -p "$WORK/branch/installer"
for file in "$@"; do
    [ -f "$file" ] || continue
    cp "$file" "$WORK/branch/installer/"
done

{
    printf '\n### %s UTC  %s\n\n' "$(date -u +%H:%M:%S)" "$STAGE"
    printf '     run %s, %s\n' "$RUN" "$(date -u +%Y-%m-%d)"
    for file in "$@"; do
        [ -f "$file" ] || continue
        printf '     %-40s %s\n' "$(basename "$file")" "$(wc -c < "$file") bytes"
    done
} >> "$WORK/branch/installer/status.md"

git -C "$WORK/branch" add installer
git -C "$WORK/branch" -c user.name=zient-ci -c user.email=ci@zient.invalid \
    commit -q -m "installer run $RUN: $STAGE" || { say "nothing changed"; exit 0; }

attempt=1
while [ "$attempt" -le 6 ]; do
    if quiet git -C "$WORK/branch" pull --rebase --autostash origin ci-results >/dev/null 2>&1 \
       && quiet git -C "$WORK/branch" push origin ci-results >/dev/null; then
        say "published $STAGE to ci-results/installer"
        exit 0
    fi
    say "push attempt $attempt lost the race or failed; retrying"
    sleep 5
    attempt=$((attempt + 1))
done

say "could not publish $STAGE"
exit 1
