#!/bin/sh
# What a package read actually said.
#
#   read-package.sh <package> [seconds]
#
# Prints one of four things, and they are four different facts:
#   <version>         the package is installed, at that version
#   absent            dpkg answered, and has no such package
#   reader-failed ... the reader could not run at all
#   blocked ...       the read never answered, because something else held the
#                     dpkg lock
#
# Run 166 is why this exists. The guest script sat inside `dpkg-query -W
# zient-wine` for the rest of the run, because zient-probe had started on the
# same boot and held the dpkg lock. A read that never answered was one `||` away
# from being reported as a package that was not installed, which is the same
# fault as every other one this week: a check that did not run wearing the answer
# of a check that did.
#
# The lock usually clears, so a blocked read is retried before it is called
# blocked. READ_PACKAGE_QUERY and READ_PACKAGE_TRIES exist so that
# zient/ci/check-the-checks.sh can drive all four answers without dpkg.
set -u
pkg=${1:?usage: read-package.sh <package> [seconds]}
limit=${2:-20}
query=${READ_PACKAGE_QUERY:-dpkg-query}
tries=${READ_PACKAGE_TRIES:-3}

n=1
while :; do
    out=$(timeout "$limit" "$query" -W -f '${Version}' "$pkg" 2>/dev/null)
    rc=$?
    case $rc in
        0)
            if [ -n "$out" ]; then printf '%s\n' "$out"; else printf 'absent\n'; fi
            exit 0
            ;;
        1)
            printf 'absent\n'
            exit 0
            ;;
        124|137)
            if [ "$n" -ge "$tries" ]; then
                printf 'blocked after %s tries of %ss: something else holds the dpkg lock\n' "$tries" "$limit"
                exit 0
            fi
            n=$((n + 1))
            sleep 5
            ;;
        *)
            printf 'reader-failed rc=%s\n' "$rc"
            exit 0
            ;;
    esac
done
