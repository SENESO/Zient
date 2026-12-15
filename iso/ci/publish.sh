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
# The branch is rebuilt, not added to. Every publish used to be a commit on top
# of the last one, and nothing was ever removed, so the branch kept every run's
# frames forever and grew to 101 MB of a 207 MB repository - most of it pictures
# taken seconds apart with identical bytes. Each publish now builds one orphan
# commit holding only this run's files and force-pushes it, so the branch is
# always one commit and never grows a run's history.
#
# status.md is the exception: it is the record a person reads across runs, so it
# is carried forward from the branch before the rebuild and appended to.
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
URL=${PUBLISH_URL:-https://x-access-token:${TOKEN}@github.com/${REPOSITORY}.git}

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

# The last run's status.md, before anything is thrown away.
if quiet git clone --depth 1 --branch "$BRANCH" "$URL" "$WORK/old" >/dev/null; then
    if [ -f "$WORK/old/installer/status.md" ]; then
        cp "$WORK/old/installer/status.md" "$WORK/status.md"
    fi
else
    say "no $BRANCH branch yet; starting one"
fi

mkdir -p "$WORK/new/installer"
[ -f "$WORK/status.md" ] && cp "$WORK/status.md" "$WORK/new/installer/status.md"

# The last few runs' install evidence, before anything is thrown away.
#
# The orphan rebuild above is right for the current run's files: they are one
# run's stages and the earlier run's copies are noise. It was wrong for failure
# evidence. Run 87 failed at the install, published install.txt and its serial
# log at 09:23, and by 09:59 the next run's build publish had wiped them - the
# one thing worth reading about a failed install lasted 36 minutes. So the
# install stage keeps a copy under installer/runs/<run>/, and the three newest
# are carried across the rebuild. Three, not all of them: the branch stopped
# growing for a reason, and a failure only has to survive the next run or two.
if [ -d "$WORK/old/installer/runs" ]; then
    cp -a "$WORK/old/installer/runs" "$WORK/new/installer/runs"
fi

# The run publishes stage by stage - build, then install, then alongside, then
# update - and each stage has to see what the stage before it published. So the
# files of THIS run are carried forward and the files of any earlier run are
# not. The run number is in the status.md entry each publish appends.
previous_run=$(sed -n 's/^ *run \([0-9][0-9]*\),.*/\1/p' "$WORK/status.md" 2>/dev/null | tail -1)
if [ "${previous_run:-none}" = "$RUN" ]; then
    for old_file in "$WORK"/old/installer/*; do
        [ -f "$old_file" ] || continue
        case $(basename "$old_file") in
            status.md) continue ;;
        esac
        cp "$old_file" "$WORK/new/installer/"
    done
    say "carrying forward this run's earlier stage"
fi

# One copy of each distinct picture. A name with a time in it is the proof
# waiting for something to happen, and when such a frame has the same bytes as a
# frame already kept, it is dropped. When two names carry the same bytes, the
# one without a time in it is the one that stays.
timestamped() { printf '%s' "$1" | grep -Eq -- '-[0-9]{6}\.[a-z]+$'; }

index="$WORK/index"
: > "$index"
kept=0
for file in "$@"; do
    [ -f "$file" ] || continue
    base=$(basename "$file")
    sum=$(sha256sum "$file" | cut -d' ' -f1)
    duplicate=0
    while read -r seen_sum seen_name; do
        [ "$seen_sum" = "$sum" ] || continue
        if timestamped "$seen_name" && ! timestamped "$base"; then
            # The copy kept so far is the timed one and this one is the stable
            # name for the same picture: drop the timed name instead.
            rm -f "$WORK/new/installer/$seen_name"
            grep -v " $seen_name\$" "$index" > "$index.tmp" || true
            mv "$index.tmp" "$index"
            continue
        fi
        duplicate=1
    done < "$index"
    if [ "$duplicate" = "1" ]; then
        say "same bytes as a frame already published, not kept: $base"
        continue
    fi
    cp "$file" "$WORK/new/installer/$base"
    printf '%s %s\n' "$sum" "$base" >> "$index"
    kept=$((kept + 1))
done
say "kept $kept file(s), dropped $(( $# - kept )) as repeats"

# The install stage is the one whose files are worth keeping after this run's
# branch is rebuilt: a failed install is diagnosed from its frames and its
# serial log, and those are exactly what the next publish would delete.
if [ "$STAGE" = install ]; then
    run_dir="$WORK/new/installer/runs/$RUN"
    mkdir -p "$run_dir"
    while read -r seen_sum seen_name; do
        cp "$WORK/new/installer/$seen_name" "$run_dir/$seen_name"
    done < "$index"
    {
        printf 'run %s, %s\n' "$RUN" "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
        printf 'head %s\n' "${GITHUB_SHA:-unknown}"
        printf 'stage install\n'
    } > "$run_dir/run.txt"
    # Three newest, by run number: the run numbers only ever go up, so a numeric
    # sort is the age order. The run being published is the largest, so it is
    # never the one removed.
    ls -1 "$WORK/new/installer/runs" | sort -n | head -n -3 | while read -r stale; do
        rm -rf "$WORK/new/installer/runs/$stale"
        say "dropped the evidence of run $stale; three runs are kept"
    done
    say "kept this run's install evidence under installer/runs/$RUN"
fi

{
    printf '\n### %s UTC  %s\n\n' "$(date -u +%H:%M:%S)" "$STAGE"
    printf '     run %s, %s\n' "$RUN" "$(date -u +%Y-%m-%d)"
    while read -r seen_sum seen_name; do
        printf '     %-40s %s\n' "$seen_name" "$(wc -c < "$WORK/new/installer/$seen_name") bytes"
    done < "$index"
    if [ "$kept" -lt "$#" ]; then
        printf '     (%d file(s) dropped: identical to one already kept)\n' "$(( $# - kept ))"
    fi
} >> "$WORK/new/installer/status.md"

git -C "$WORK/new" init -q
git -C "$WORK/new" checkout -q --orphan "$BRANCH"
git -C "$WORK/new" add installer
git -C "$WORK/new" -c user.name=zient-ci -c user.email=ci@zient.invalid \
    commit -q -m "installer run $RUN: $STAGE"
say "one commit, $(du -sh "$WORK/new/installer" | cut -f1) under installer/"

# Forced: this branch is this workflow's own, and the commit above is the whole
# of what it should contain. A push that loses a race with itself is retried
# after a rebase that has nothing to rebase onto, so it simply tries again.
attempt=1
while [ "$attempt" -le 6 ]; do
    if quiet git -C "$WORK/new" push --force "$URL" "$BRANCH" >/dev/null; then
        say "published $STAGE to $BRANCH/installer"
        exit 0
    fi
    say "push attempt $attempt failed; trying again"
    sleep 5
    attempt=$((attempt + 1))
done

say "could not publish $STAGE"
exit 1
