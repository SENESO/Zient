#!/bin/sh
# Publish one line of CI status to the ci-results branch.
#
# UNTESTED: no workflow has run on the machine this was written on. It exists so
# a run is readable within seconds of starting instead of only when it ends: the
# very first call after checkout also proves whether the workflow token may push
# at all, which is the one failure that would leave a reader blind.
#
#   tools/ci-publish.sh disk        append what the stage measured
#   tools/ci-publish.sh --final     add the screenshots and the log tail
#
# Nothing here is allowed to fail the job: a run that cannot publish still has
# its artifact, and the log says why the push failed.
set -eu

TOKEN=${TOKEN:-}
REPOSITORY=${REPOSITORY:-}
RUN=${RUN:-}
BRANCH=${BRANCH:-ci-results}
BLOCKED="${RUNNER_TEMP:-/tmp}/ci-push-blocked"

say() { printf 'zient: %s\n' "$*"; }
warn() { printf '::warning::%s\n' "$*"; }

[ -n "$TOKEN" ] || { warn "no token in the environment, skipping the ci-results push"; exit 0; }
[ -n "$REPOSITORY" ] || { warn "no repository in the environment, skipping the ci-results push"; exit 0; }
if [ -e "$BLOCKED" ]; then
    say "a push to $BRANCH was refused earlier in this run, not trying again"
    exit 0
fi

STAGE=${1:?pass a stage name, or --final}
FINAL=0
[ "$STAGE" = "--final" ] && FINAL=1

work=$(mktemp -d)
remote="https://x-access-token:${TOKEN}@github.com/${REPOSITORY}.git"
git config --global user.name "zient-ci" 2>/dev/null || true
git config --global user.email "ci@zient.invalid" 2>/dev/null || true

if ! git clone --depth 1 --branch "$BRANCH" "$remote" "$work/repo" 2>/dev/null; then
    git clone --depth 1 "$remote" "$work/repo" || { warn "cannot clone $REPOSITORY"; exit 0; }
    git -C "$work/repo" checkout --orphan "$BRANCH"
    git -C "$work/repo" rm -rf . >/dev/null 2>&1 || true
fi
repo=$work/repo

if [ "$FINAL" -eq 1 ]; then
    # The branch only ever holds this run's pictures: a shot renamed between
    # runs would otherwise sit there for ever next to the new ones, and a
    # reader cannot tell which of the two is the current picture.
    rm -f "$repo"/*.png "$repo"/*.webm
    for shot in screenshots/*.png screenshots/*.webm; do
        [ -e "$shot" ] && cp "$shot" "$repo/"
    done
    [ -f mkosi-build.log ] && tail -200 mkosi-build.log > "$repo/build-tail.txt"
    [ -f screenshots/vm.log ] && tail -200 screenshots/vm.log > "$repo/vm-tail.txt"
    [ -f screenshots/console.log ] && tail -200 screenshots/console.log > "$repo/console-tail.txt"
    # The capture script's own account of where it got to. Without it a run
    # that dies before its first photograph leaves nothing to read.
    [ -f screenshots/capture.log ] && tail -400 screenshots/capture.log > "$repo/capture-log.txt"
    # The guest's own account of how far it got, one line per stage.
    [ -f screenshots/stage.txt ] && cp screenshots/stage.txt "$repo/stage.txt"
    # The guest's own account of the session: which theme it resolved, which
    # extensions loaded, and the wizard's widget tree. Published because the
    # questions the frames cannot answer are answered in these two files.
    [ -f screenshots/session.txt ] && cp screenshots/session.txt "$repo/session.txt"
    [ -f screenshots/header-tree.txt ] && cp screenshots/header-tree.txt "$repo/header-tree.txt"
    # The whole session, with the terminal's escape codes stripped: tail -100
    # cut it off inside the failed-units table, so the journal and the
    # application logs never reached the branch at all.
    if [ -f screenshots/console-session.log ]; then
        sed 's/\x1b\[[0-9;?]*[a-zA-Z]//g' screenshots/console-session.log \
            | sed 's/\x1b\][^\x07]*\x07//g' > "$repo/console-session.txt"
    fi
    line="final: $(ls -1 screenshots/*.png 2>/dev/null | wc -l) screenshots, build log tail $( [ -f mkosi-build.log ] && wc -l < mkosi-build.log || echo 0) lines"
else
    # The measured numbers, whatever exists by now.
    line=""
    for fact in ci-facts/*.txt; do
        [ -e "$fact" ] || continue
        line="$line $(tr '\n' ' ' < "$fact")"
    done
    last=$(tail -1 ci-status.txt 2>/dev/null || true)
    [ -n "$last" ] && line="$line | last: $last"
    [ -n "$line" ] || line="no measurements yet"
fi

{
    printf '\n### %s UTC  %s\n\n' "$(date -u +%H:%M:%S)" "${STAGE#--}"
    printf '%s\n' "$line" | fold -s -w 100 | sed 's/^/    /'
} >> "$repo/status.md"

{
    printf '# Zient CI, run %s\n\n' "${RUN:-unknown}"
    printf 'The newest lines are at the bottom of status.md. Screenshots and the\n'
    printf 'tail of the logs land when the run reaches --final.\n'
} > "$repo/README.md"

git -C "$repo" add -A
if ! git -C "$repo" commit -q -m "run ${RUN:-unknown}: $STAGE" 2>/dev/null; then
    say "nothing changed to publish for $STAGE"
    exit 0
fi

# The installer workflow publishes to this same branch, so a push that lands
# while it is publishing is rejected as non-fast-forward and the loser loses its
# pictures. Run 87's screenshots went that way at 14:05. A rejection like that
# is a race, not a permission problem: rebase onto what landed and try again.
pushed=no
attempt=1
while [ "$attempt" -le 6 ]; do
    if git -C "$repo" push origin "HEAD:$BRANCH" 2>"$work/push.err"; then
        pushed=yes
        break
    fi
    if ! grep -qiE "rejected|non-fast-forward|fetch first|stale info" "$work/push.err"; then
        break
    fi
    say "push rejected by a concurrent publisher, rebasing and retrying ($attempt)"
    git -C "$repo" fetch -q origin "$BRANCH" || true
    if ! git -C "$repo" rebase -q "origin/$BRANCH" >/dev/null 2>&1; then
        # Both runs touched the same status files. Keep this run's tree and put
        # it on top of what landed; the newer run's numbers are the ones worth
        # keeping anyway.
        git -C "$repo" rebase --abort >/dev/null 2>&1 || true
        git -C "$repo" reset -q --soft "origin/$BRANCH" || true
        git -C "$repo" commit -q -m "run ${RUN:-unknown}: $STAGE" || true
    fi
    attempt=$((attempt + 1))
    sleep $((attempt * 2))
done

if [ "$pushed" = yes ]; then
    say "published $STAGE to $BRANCH"
    exit 0
fi

{
    printf 'stage: %s\n' "$STAGE"
    printf 'branch: %s\n' "$BRANCH"
    printf 'repository: %s\n\n' "$REPOSITORY"
    printf 'git push said:\n'
    cat "$work/push.err"
} > ci-push-failure.txt 2>/dev/null || true

if grep -qiE "403|denied|not permitted|protected|permission" "$work/push.err"; then
    say "---- git push said ----"
    cat "$work/push.err"
    say "-----------------------"
    printf '::error title=zient-ci::cannot push to %s, so this run is only visible in its artifacts. Open Settings, Actions, General, Workflow permissions and choose Read and write permissions.\n' "$BRANCH"
    : > "$BLOCKED"
else
    say "---- git push said ----"
    cat "$work/push.err"
    say "-----------------------"
    printf '::error title=zient-ci::pushing %s failed for another reason, see ci-push-failure.txt\n' "$BRANCH"
fi
exit 0
