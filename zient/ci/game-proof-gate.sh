#!/bin/sh
# Should this build run the game proof, and was the marker understood?
#
#   zient/ci/game-proof-gate.sh [git directory]
#
# Exit 0: the head commit asks for the proof - run it.
# Exit 3: nobody asked - not a failure, the normal case.
# Exit 1: the marker is in the history of this push but not on the head. The step
#         used to skip in that case, and a skip is indistinguishable from "not
#         asked for", so a push that meant to ask and put the marker one commit
#         back did nothing and said nothing. Run 159 did exactly that.
#
# zient/ci/check-the-checks.sh builds the three cases as real repositories and
# watches this refuse the middle one.
dir=${1:-.}
head_msg=$(git -C "$dir" log -1 --format=%B 2>/dev/null || true)
history_msg=$(git -C "$dir" log -20 --format=%B 2>/dev/null || true)
case $head_msg in
  *'[game-proof]'*)
    echo "game-proof-gate: the head commit asks for the proof; running it"
    exit 0
    ;;
esac
case $history_msg in
  *'[game-proof]'*)
    echo "::error title=build::the [game-proof] marker is in this push's history but not on its head commit"
    echo "game-proof-gate: the marker was found in an earlier commit of this push and ignored, so the proof did not run."
    echo "game-proof-gate: the build reads only the head commit's message; put the marker on the commit that is pushed last."
    exit 1
    ;;
esac
echo "game-proof-gate: no [game-proof] marker; the proof was not asked for"
exit 3
