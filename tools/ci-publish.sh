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
# Three cases, and they are not the same thing:
#
#   nothing to show      no frames, or a frame whose bytes or hash cannot be
#                        read: the job FAILS, the last good artefacts stay on
#                        the branch, and the message names what was wrong.
#   nothing new          the artefacts are identical to what the branch already
#                        holds, so there is nothing to push: reported once, and
#                        the job succeeds. A quiet run is not a broken one.
#   refused              auth, a protected branch, a non-fast-forward: the job
#                        FAILS and the remote's own words are printed. A run
#                        that did not publish did not succeed.
set -eu

TOKEN=${TOKEN:-}
REPOSITORY=${REPOSITORY:-}
RUN=${RUN:-}
BRANCH=${BRANCH:-ci-results}
BLOCKED="${RUNNER_TEMP:-/tmp}/ci-push-blocked"

say() { printf 'zient: %s\n' "$*"; }
warn() { printf '::warning::%s\n' "$*"; }

# No token is the auth case: nothing can be published, so nothing succeeded.
[ -n "$TOKEN" ] || { printf '::error title=zient-ci::no token in the environment, so nothing can be published\n'; exit 1; }
[ -n "$REPOSITORY" ] || { printf '::error title=zient-ci::no repository in the environment, so nothing can be published\n'; exit 1; }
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
    # Two faults cost an evening of frames, and both were silent successes:
    # a publish that wrote "final: 0 screenshots" while its own capture log
    # listed the window as present, and a run that died before capture
    # replacing the last good publish with an empty one. Both are refusals
    # now, with the names, rather than a line nobody reads.
    expected=$(sed -n 's/^zient: *\([^:]*\.png\): present,.*/\1/p' screenshots/capture.log 2>/dev/null || true)
    found=$(ls -1 screenshots/*.png 2>/dev/null | wc -l)
    found_names=$(ls -1 screenshots/*.png 2>/dev/null | sed 's|.*/||' | tr '\n' ' ')
    # A frame with no bytes, or one whose hash cannot be read, is not a picture.
    # Publishing it would replace a good frame from an earlier run with a file
    # that only has the right name.
    unreadable=""
    for shot in screenshots/*.png; do
        [ -e "$shot" ] || continue
        if [ ! -s "$shot" ]; then
            unreadable="$unreadable $(basename "$shot")(empty)"
            continue
        fi
        sha256sum "$shot" >/dev/null 2>&1 || unreadable="$unreadable $(basename "$shot")(unreadable-hash)"
    done
    if [ -n "$unreadable" ]; then
        say "these frames are empty or cannot be hashed:$unreadable"
        say "the previous publish is left as it was"
        printf '::error title=zient-ci::frames that cannot be read, so nothing was published:%s\n' "$unreadable"
        exit 1
    fi
    absent=""
    for name in $expected; do
        [ -f "screenshots/$name" ] || absent="$absent $name"
    done
    if [ -n "$absent" ]; then
        say "the capture log names these frames as present and the publish does not have them:$absent"
        say "publish has: ${found_names:-nothing}"
        printf 'expected by the capture log: %s\npublish has: %s\n' "$expected" "${found_names:-nothing}" \
            > ci-push-failure.txt 2>/dev/null || true
        printf '::error title=zient-ci::the capture log and the publish disagree about:%s\n' "$absent"
        exit 1
    fi
    if [ "$found" -eq 0 ] && [ -z "$expected" ]; then
        # Nothing was captured. The branch is one commit by design, so pushing
        # a new frame set now would destroy the last good run's pictures to say
        # that this one had none - the pictures stay. The build's own tail is a
        # different matter: a failed build whose log stays in the job log is a
        # failure nobody can read, and that has cost this project several runs
        # in one afternoon. It is published under its own name, so nobody can
        # mistake it for a picture of the last good run.
        say "no frames were captured in this run: the pictures on $BRANCH stay as they are, and the build tail is published on its own"
        FRAMES_ABSENT=1
    fi

    # The branch only ever holds this run's pictures: a shot renamed between
    # runs would otherwise sit there for ever next to the new ones, and a
    # reader cannot tell which of the two is the current picture.
    if [ "${FRAMES_ABSENT:-0}" = 0 ]; then
        rm -f "$repo"/*.png "$repo"/*.webm
        for shot in screenshots/*.png screenshots/*.webm; do
            [ -e "$shot" ] && cp "$shot" "$repo/"
        done
        [ -f mkosi-build.log ] && tail -200 mkosi-build.log > "$repo/build-tail.txt"
    else
        # Named for what it is. build-tail.txt belongs to the last run that had
        # pictures; this file belongs to the run that failed.
        [ -f mkosi-build.log ] && tail -200 mkosi-build.log > "$repo/build-tail-failed-run.txt"
        {
            printf 'run: %s\n' "${RUN:-unknown}"
            printf 'commit: %s\n' "${SHA:-${GITHUB_SHA:-unknown}}"
            printf 'stage reached: %s\n' "$(tail -1 ci-status.txt 2>/dev/null || echo 'no status line was written')"
            printf 'frames: none; the pictures on this branch are from the last run that took them\n'
        } > "$repo/last-failed-run.txt"
    fi
    # What is inside the tree repart refused to fit, measured where it exists.
    # Without it a run that dies at repart tells us the size and nothing about
    # what the size is, which is the question that decides what to cut.
    [ -f ci-facts/rootfs-du.txt ] && cp ci-facts/rootfs-du.txt "$repo/rootfs-du.txt"
    # What the icon masker did, which the 200-line build tail never reaches: it
    # runs early in the post-install and the log ends at repart.
    [ -f ci-facts/masker.txt ] && cp ci-facts/masker.txt "$repo/masker.txt"
    [ -f screenshots/vm.log ] && tail -200 screenshots/vm.log > "$repo/vm-tail.txt"
    [ -f screenshots/console.log ] && tail -200 screenshots/console.log > "$repo/console-tail.txt"
    # The capture script's own account of where it got to. Without it a run
    # that dies before its first photograph leaves nothing to read.
    [ -f screenshots/capture.log ] && tail -400 screenshots/capture.log > "$repo/capture-log.txt"
    # The guest's own account of how far it got, one line per stage.
    # Every text file the guest wrote for us: the stage markers, the session
    # facts, the wizard's header tree, and the markers the unit and the opener
    # leave behind. Published because the questions a frame cannot answer are
    # answered in these files.
    for produced in screenshots/*.txt; do
        [ -f "$produced" ] || continue
        cp "$produced" "$repo/$(basename "$produced")"
    done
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

# One commit, every time. Cloning the branch and committing on top kept every
# run's pictures in its history, and the repository went from 6 MB to 207 MB in
# two days on a public repo the owner pays to serve. The tree below is exactly
# what it was; the history is this run and nothing older. status.md is read
# before this, so a run still adds its stages to one page.
git -C "$repo" checkout -q --orphan "publish-${RUN:-run}" 2>/dev/null \
    || git -C "$repo" checkout -q --orphan "publish-$$"
git -C "$repo" add -A
if ! git -C "$repo" commit -q -m "run ${RUN:-unknown}: $STAGE" 2>/dev/null; then
    # Nothing new: the tree this run would publish is the tree the branch already
    # holds. That is a no-op, not a failure - a quiet run is not a broken one.
    say "nothing new to publish for $STAGE: the branch already holds these artefacts"
    exit 0
fi

# The branch is rebuilt, not appended to, so this is a force push: the old tip
# is the run before this one and keeping it is the thing being fixed. A failure
# here is a permission or a network problem rather than a race, so it is retried
# a few times and then reported rather than rebased around.
pushed=no
attempt=1
while [ "$attempt" -le 4 ]; do
    if git -C "$repo" push --force origin "HEAD:$BRANCH" 2>"$work/push.err"; then
        pushed=yes
        break
    fi
    say "push to $BRANCH failed ($attempt): $(tr '\n' ' ' < "$work/push.err" | cut -c1-200)"
    attempt=$((attempt + 1))
    sleep "${PUSH_RETRY_SLEEP:-$((attempt * 2))}"
done

if [ "$pushed" = yes ]; then
    say "published $STAGE to $BRANCH"
    if [ "${FRAMES_ABSENT:-0}" = 1 ]; then
        printf '::error title=zient-ci::no frames were captured, so %s still holds the last run that took them; this run published its build tail as build-tail-failed-run.txt\n' "$BRANCH"
        exit 1
    fi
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
# The run did not publish, so it did not succeed.
exit 1
