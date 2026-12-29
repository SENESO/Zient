#!/usr/bin/env bash
# Make a step's failure readable without a token.
#
#   source zient/ci/step-log.sh <name>
#
# A workflow step that fails with a bare exit code leaves one line in the check
# annotation - "Process completed with exit code 1" - and the log behind it needs
# a token nobody here holds. apt-repo run 48 failed exactly that way: the gate
# had passed, the packages were there, and the only thing anybody could say about
# the failure was that it happened.
#
# So a step sources this first. Everything it prints goes to a file as well as to
# the log; on failure the tail of that file goes into $GITHUB_STEP_SUMMARY, which
# the API does expose, and - when a record branch is named - into that branch's
# run directory, so it survives the next push too.
#
# Sourced, not run: it has to change the shell it is sourced into.
step_name=${1:-step}
step_log="${RUNNER_TEMP:-/tmp}/step-${step_name}.log"
: > "$step_log"
exec > >(tee -a "$step_log") 2>&1

on_step_error() {
  rc=$?
  {
    printf '### %s exited %s\n\n```\n' "$step_name" "$rc"
    tail -60 "$step_log" 2>/dev/null
    printf '```\n'
  } >> "${GITHUB_STEP_SUMMARY:-/dev/null}"

  if [ -n "${ZIENT_RECORD_BRANCH:-}" ] && [ -f "${GITHUB_WORKSPACE:-.}/zient/ci/record.sh" ]; then
    keep=$(mktemp -d)
    cp "$step_log" "$keep/${step_name}.log" 2>/dev/null || true
    printf 'run %s\ncommit %s\nstep %s\nexit %s\n' \
      "${GITHUB_RUN_NUMBER:-?}" "${GITHUB_SHA:-?}" "$step_name" "$rc" > "$keep/run.txt"
    bash "${GITHUB_WORKSPACE:-.}/zient/ci/record.sh" \
      --branch "$ZIENT_RECORD_BRANCH" \
      --staging "$keep" \
      --repo-url "https://x-access-token:${GH_TOKEN:-${GITHUB_TOKEN:-}}@github.com/${GITHUB_REPOSITORY}.git" \
      --run-id "${GITHUB_RUN_ID:-0}" \
      --run-number "${GITHUB_RUN_NUMBER:-0}" \
      --commit "${GITHUB_SHA:-unknown}" \
      --status "failed: ${step_name}" || true
  fi
  exit "$rc"
}
trap on_step_error ERR
