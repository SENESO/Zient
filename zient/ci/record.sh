#!/usr/bin/env bash
# Keep one record per run on a record branch, and never overwrite the last one.
#
#   record.sh --branch ci-build --staging DIR --repo-url URL \
#             --run-id ID --run-number N --commit SHA --status STATUS
#
# Why this exists: every record branch used to hold exactly one run's files at
# its root, force-pushed each time, so the next run erased the previous one. Run
# 130 of build erased run 129's PAM and cgroup capture, and render-proof run 2
# erased run 1's log. Evidence that only survives until the next push is not
# evidence.
#
# So a run's files live under runs/<run id>/<job>/, one directory per job, and
# latest.txt names the newest run and the jobs it holds, without anyone having to
# list the branch. The branch keeps the last $ZIENT_RECORD_KEEP runs (twenty by
# default) and drops the rest, which keeps a 6-hour build's log readable after the
# next build has run.
#
# One directory per job, because a run publishes several times: the ISO job, then
# the boot job, then the facts job, then the game job, each into the same run. Run
# 198 published three times - iso: failure, installed-facts: success,
# installed-game: failure - and after the third publish its run directory held
# only what the last job had written: job-status.txt and installed-game/. The ISO
# job's own logs, including the game-in-image log that said why the run failed,
# were gone. A publish therefore stages only the files it produced, one path at a
# time, and never stages a deletion; a pathspec add would take the carried files
# under that path with it, because this worktree holds nothing but this job.
set -euo pipefail

branch=""
staging=""
repo_url=""
run_id=""
run_number=""
commit=""
status="unknown"
job=""
upstream=""
final=0
keep=${ZIENT_RECORD_KEEP:-20}

while [ $# -gt 0 ]; do
  case "$1" in
    --branch) branch=$2; shift 2 ;;
    --staging) staging=$2; shift 2 ;;
    --repo-url) repo_url=$2; shift 2 ;;
    --run-id) run_id=$2; shift 2 ;;
    --run-number) run_number=$2; shift 2 ;;
    --commit) commit=$2; shift 2 ;;
    --status) status=$2; shift 2 ;;
    --job) job=$2; shift 2 ;;
    --upstream) upstream=$2; shift 2 ;;
    --final) final=1; shift ;;
    --keep) keep=$2; shift 2 ;;
    *) echo "record: unknown argument $1" >&2; exit 2 ;;
  esac
done

[ -n "$branch" ] || { echo "record: --branch is required" >&2; exit 2; }
[ -n "$repo_url" ] || { echo "record: --repo-url is required" >&2; exit 2; }
[ -n "$run_id" ] || { echo "record: --run-id is required" >&2; exit 2; }

# Resolve the staging directory before changing directory: a relative path given
# by the caller is relative to where the caller was, not to the scratch repo.
if [ -n "$staging" ]; then
  staging=$(cd "$staging" 2>/dev/null && pwd) || { echo "record: no such staging directory" >&2; exit 2; }
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
git init -q .
git remote add origin "$repo_url"

# Carry the branch as it stands, so this run is added to the last twenty rather
# than replacing them. A branch that does not exist yet is not an error: the
# first run creates it.
#
# The blobs are not fetched. This branch holds every frame of every recent run -
# 2236 pictures and 1.1 GB at the time of writing - and a publish only needs to
# add one directory to the tree that already references them. Downloading them
# was the whole cost of a publish: run 190's publish step ran for two hours and
# was still going when the job was cut off. With --filter=blob:none the trees
# come down (about 200 KB) and the blobs stay on the remote, which already has
# them. The index is built from the fetched tree with read-tree instead of a
# checkout, so nothing is materialised and no blob is asked for.
have_branch=no
if git fetch -q --depth 1 --filter=blob:none origin "$branch" 2>/dev/null; then
  have_branch=yes
  git symbolic-ref HEAD "refs/heads/$branch"
  git update-ref "refs/heads/$branch" FETCH_HEAD
  git read-tree FETCH_HEAD
  echo "record: carried $branch at $(git rev-parse --short FETCH_HEAD), without its blobs"
else
  git symbolic-ref HEAD "refs/heads/$branch"
  echo "record: $branch did not exist; this run creates it"
fi

# One-time clean of the old scheme. Before this, every record branch kept one
# run's files at its root, so a branch that has been through both schemes holds
# two naming schemes at once and someone will eventually read the stale one and
# believe it is current. The first run of this scheme therefore drops everything
# at the root except the record directory and the pointer, and leaves a marker so
# it never does it again.
marker=".record-scheme"
# The marker is looked for in the index, not the worktree: this publish never
# checks the branch out, so a carried marker is in the index and nowhere else.
if ! git ls-files --error-unmatch "$marker" > /dev/null 2>&1; then
  echo "record: first run of the per-run scheme on $branch; dropping the old root-level names"
  for entry in $(git ls-tree --name-only FETCH_HEAD 2>/dev/null || true); do
    case "$entry" in
      runs|latest.txt|"$marker") continue ;;
    esac
    echo "record: dropping old $entry"
    git rm -r -q --cached --ignore-unmatch "$entry"
  done
  printf 'one directory per job under runs/<run id>/<job>/; latest.txt names the newest\n' > "$marker"
fi

# The job's own directory. A publish may add to its own and to nothing else.
job_dir=${job:-job}
run_dir="runs/$run_id/$job_dir"
mkdir -p "$run_dir"
if [ -n "$staging" ] && [ -d "$staging" ]; then
  cp -a "$staging"/. "$run_dir"/
fi
# The run's status, not this job's. Run 146 was recorded as "status success" while
# GitHub concluded the run as a failure: the ISO half failed, then the boot half
# ran and wrote its own job status over the run's, because both callers passed
# --status "${{ job.status }}". A record that calls a failed run a success is worse
# than a red build - everything known about the product comes out of this file.
run_status=success
failed=""
if [ "$status" = "failure" ] || [ "$status" = "cancelled" ]; then
  run_status=failure
  failed="${job:-this job} ($status)"
fi
if [ -n "$upstream" ]; then
  IFS=',' read -ra pairs <<< "$upstream"
  for pair in "${pairs[@]}"; do
    name=${pair%%=*}
    result=${pair#*=}
    case "$result" in
      failure|cancelled)
        run_status=failure
        failed="${failed:+$failed, }$name ($result)"
        ;;
    esac
  done
fi
# A job that is not the last one cannot claim the run succeeded: the half that has
# not run yet may still fail. "success-so-far" says exactly that.
if [ "$final" != "1" ] && [ "$run_status" = "success" ]; then
  run_status=success-so-far
fi
{
  echo "run ${run_number:-unknown} ($run_id)"
  echo "commit ${commit:-unknown}"
  echo "this job: ${job:-unknown} ${status}"
  if [ -n "$upstream" ]; then echo "upstream: $upstream"; fi
  echo "run status: $run_status"
  if [ -n "$failed" ]; then echo "failed: $failed"; fi
} > "$run_dir/job-status.txt"
# Only the files this job produced are staged, one path at a time, and a deletion
# is never staged. A bare "git add -A" stages every carried file as deleted, and a
# pathspec add of "$run_dir" does the same to every carried file under it, because
# the worktree holds nothing but this job - the rest of the branch exists only in
# the index. That is what emptied run 198's run directory down to its last job.
find "$run_dir" -type f -print0 | xargs -0 -r -n1 git add --
# Which jobs this run holds, read from the index: this job's own directory was
# just added and the carried ones came in with the tree, so the index is the only
# place that knows the whole run. Without this line the entry point would name the
# run and leave the reader to guess what it can read there.
# Directories only: a carried run from the older scheme also has job-status.txt at
# its root, and that is a file, not a job.
run_jobs=$(git ls-files --stage "runs/$run_id" 2>/dev/null | awk -F'\t' '{print $2}' \
             | awk -F/ 'NF >= 4 {print $3}' | sort -u | tr '\n' ' ')
printf 'run %s\nid %s\ncommit %s\nstatus %s\njob %s\njob_status %s\nrun_status %s\nupstream %s\ndir %s\njobs %s\n' \
  "${run_number:-unknown}" "$run_id" "${commit:-unknown}" "$status" \
  "${job:-unknown}" "$status" "$run_status" "${upstream:-none}" "$run_dir" \
  "${run_jobs:-$job_dir }" > latest.txt

[ -f latest.txt ] && git add -- latest.txt
[ -f "$marker" ] && git add -- "$marker"
# Drop everything older than the newest $keep runs. Run ids are numeric and grow,
# so a version sort is the right order; a branch with fewer runs keeps them all.
# --cached because those files are in the index and not in the worktree.
if [ "$have_branch" = yes ]; then
  # Read from the index, which now holds this run as well as the carried ones: the
  # carried tree alone is one run short, and pruning from it leaves one run more
  # than $keep on the branch every time.
  for old in $(git ls-files --stage runs/ 2>/dev/null | awk '{print $4}' \
                 | cut -d/ -f1-2 | sort -uV | head -n -"$keep"); do
    echo "record: dropping $old"
    git rm -r -q --cached "$old"
  done
fi

git -c user.name=zient-ci -c user.email=ci@zient.invalid \
  commit -q --allow-empty -m "record: run ${run_number:-?} (job ${job:-?}: $status; run: $run_status)"
git push -q --force origin "HEAD:$branch"
git ls-remote --exit-code --heads origin "$branch" > /dev/null \
  || { echo "record: the push reported success and $branch is not on the remote" >&2; exit 1; }
echo "record: $branch now holds $run_dir ($(git rev-parse --short HEAD))"
