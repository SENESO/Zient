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
# So a run's files live under runs/<run id>/, latest.txt names the newest run
# without anyone having to list the branch, and the branch keeps the last
# $ZIENT_RECORD_KEEP runs (twenty by default) and drops the rest, which keeps a
# 6-hour build's log readable after the next build has run.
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
if git fetch -q --depth 1 origin "$branch" 2>/dev/null; then
  git checkout -q -B "$branch" FETCH_HEAD
  echo "record: carried $branch at $(git rev-parse --short HEAD)"
else
  git checkout -q -b "$branch"
  echo "record: $branch did not exist; this run creates it"
fi

# One-time clean of the old scheme. Before this, every record branch kept one
# run's files at its root, so a branch that has been through both schemes holds
# two naming schemes at once and someone will eventually read the stale one and
# believe it is current. The first run of this scheme therefore drops everything
# at the root except the record directory and the pointer, and leaves a marker so
# it never does it again.
marker=".record-scheme"
if [ ! -f "$marker" ]; then
  echo "record: first run of the per-run scheme on $branch; dropping the old root-level names"
  for entry in $(git ls-tree --name-only HEAD 2>/dev/null || true); do
    case "$entry" in
      runs|latest.txt|"$marker") continue ;;
    esac
    echo "record: dropping old $entry"
    git rm -r -q --ignore-unmatch "$entry"
  done
  printf 'one directory per run under runs/<run id>/; latest.txt names the newest\n' > "$marker"
fi

run_dir="runs/$run_id"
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
printf 'run %s\nid %s\ncommit %s\nstatus %s\njob %s\njob_status %s\nrun_status %s\nupstream %s\ndir %s\n' \
  "${run_number:-unknown}" "$run_id" "${commit:-unknown}" "$status" \
  "${job:-unknown}" "$status" "$run_status" "${upstream:-none}" "$run_dir" > latest.txt

git add -A
# Drop everything older than the newest $keep runs. Run ids are numeric and grow,
# so a version sort is the right order; a branch with fewer runs keeps them all.
if [ -d runs ]; then
  ls -1d runs/*/ 2>/dev/null | sort -V | head -n -"$keep" | while read -r old; do
    echo "record: dropping $old"
    git rm -r -q "$old"
  done
fi

git -c user.name=zient-ci -c user.email=ci@zient.invalid \
  commit -q --allow-empty -m "record: run ${run_number:-?} (job ${job:-?}: $status; run: $run_status)"
git push -q --force origin "HEAD:$branch"
git ls-remote --exit-code --heads origin "$branch" > /dev/null \
  || { echo "record: the push reported success and $branch is not on the remote" >&2; exit 1; }
echo "record: $branch now holds $run_dir ($(git rev-parse --short HEAD))"
