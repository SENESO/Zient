#!/bin/sh
# Publish one stage of the installer run to the installer's own results branch.
#
#   iso/ci/publish.sh <stage> <file>...
#
# The branch is ci-results-installer and it belongs to this workflow alone. It
# used to share ci-results with the desktop workflow, which publishes its own
# screenshots there: two workflows pushing to one branch on their own schedules
# means one of them regularly loses the race and a green run publishes nothing.
# Separate branches cannot collide.
#
# Everything this writes goes under installer/.
set -eu

STAGE=${1:?pass a stage name}
shift

: "${TOKEN:?TOKEN must be set: the workflow token with contents: write}"
: "${REPOSITORY:?REPOSITORY must be set: owner/name}"
RUN=${RUN:-0}
# The installer workflow's own results branch. ci-results belongs to the
# desktop workflow and is not written here.
BRANCH=${BRANCH:-ci-results-installer}

WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT INT TERM
URL="https://x-access-token:${TOKEN}@github.com/${REPOSITORY}.git"

say() { printf 'publish: %s\n' "$*"; }

# The token is in the URL, so git's own output has to be filtered before it
# reaches a log: one failed push should not print a credential.
#
# The exit status is the command's, not the filter's. As a plain pipeline this
# returned tail's status, which is always 0, so every failed clone and every
# failed push looked like success: the first publish to a branch that did not
# exist yet cloned nothing, then died adding files to a directory that was not
# a repository, and the run published nothing while reporting nothing wrong.
quiet() {
    out=$("$@" 2>&1)
    rc=$?
    printf '%s\n' "$out" | sed "s|${TOKEN}|<token>|g" | tail -5
    return "$rc"
}

if ! quiet git clone --depth 1 --branch "$BRANCH" "$URL" "$WORK/branch" >/dev/null; then
    say "no $BRANCH branch yet; creating it"
    quiet git clone --depth 1 "$URL" "$WORK/branch" || exit 1
    git -C "$WORK/branch" checkout --orphan "$BRANCH"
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

# Push first, rebase only if that fails. On the very first publish the branch
# does not exist yet, and pulling a branch that is not there fails - which, with
# the pull first, meant the push never ran and every run died at its first
# publish.
attempt=1
while [ "$attempt" -le 6 ]; do
    if quiet git -C "$WORK/branch" push origin "$BRANCH" >/dev/null; then
        say "published $STAGE to $BRANCH/installer"
        exit 0
    fi
    say "push attempt $attempt failed; rebasing onto the branch and trying again"
    quiet git -C "$WORK/branch" pull --rebase --autostash origin "$BRANCH" >/dev/null 2>&1 || true
    if quiet git -C "$WORK/branch" push origin "$BRANCH" >/dev/null; then
        say "published $STAGE to $BRANCH/installer"
        exit 0
    fi
    sleep 5
    attempt=$((attempt + 1))
done

say "could not publish $STAGE"
exit 1
