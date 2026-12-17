#!/bin/bash
# Is the pinned archive serving, before a build slot is spent finding out?
#
# Every build needs mkosi.conf's Mirror= first: mkosi reads the package indexes
# from it before it installs anything, and finding out the index is missing costs
# a runner and a queue slot. Three runs were lost to this in one morning:
# 50010202078 died twenty seconds into "Build the image" on an HTTP 503,
# 50014051301 then sat in the same step for 27 minutes, and 50020468387 crawled
# for 30 more - and its log, the first one a cancel ever published, showed why:
# 214 "Ign:" lines against 29 fetches, with "500 Internal Server Error" and
# "Connection timed out" from snapshot.ubuntu.com itself.
#
# That is the lesson this file is built on. Reachable is not the question;
# serving is. Asking for the Release file answered 200 in a second while the same
# service was handing out 500s for the packages the build actually needs, so this
# asks for a real index - the Packages file apt downloads - and it is a budget,
# not a liveness test: a few seconds for a file that size, or it fails.
#
# Usage: tools/check-mirror.sh [mkosi.conf]
#   --print-url   print the index URL it would fetch and exit, for tests
#
# Environment:
#   CHECK_MIRROR_SECONDS   the budget in seconds (default 20)
#   CHECK_MIRROR_TIMEOUT   the hard timeout for the request (default 30)
set -eu

conf=mkosi.conf
print_url=0
for arg in "$@"; do
    case $arg in
        --print-url) print_url=1 ;;
        -h|--help) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) conf=$arg ;;
    esac
done

if [ ! -f "$conf" ]; then
    printf 'check-mirror: %s is not here, so the pinned archive cannot be read\n' "$conf" >&2
    exit 2
fi

# The last Mirror= wins: mkosi.conf.d/ files and later lines override earlier
# ones, and a check that read the first line would test an archive the build
# does not use.
mirror=$(sed -n 's/^[[:space:]]*Mirror=\([^[:space:]]*\).*$/\1/p' "$conf" | tail -1)
if [ -z "${mirror:-}" ]; then
    printf 'check-mirror: %s has no Mirror= line, so there is nothing to check\n' "$conf" >&2
    exit 2
fi

# mkosi names the family Distribution= (ubuntu) and the codename Release=
# (resolute), and the archive path is built from the release.
codename=$(sed -n 's/^[[:space:]]*Release=\([^[:space:]]*\).*$/\1/p' "$conf" | tail -1)
codename=${codename:-resolute}

# The build does not read one index, it reads one per suite: run 331's log has
# "resolving against ... for resolute, resolute-updates, resolute-security" and
# then "cannot read .../dists/resolute-updates/main/binary-amd64/Packages.gz
# (HTTP Error 500)". Checking only the codename's index said the archive was
# healthy in 1.4 seconds while the index the build needs next was 500ing, so the
# gate passes and the build dies eighty seconds later. Every suite the build
# resolves is checked here, and the one that is not serving is named.
suite_list=${CHECK_MIRROR_SUITES:-"$codename $codename-updates $codename-security"}

url="${mirror%/}/dists/${codename}/main/binary-amd64/Packages.xz"

if [ "$print_url" = 1 ]; then
    printf '%s\n' "$url"
    exit 0
fi

# Twenty, not ten. Ten was calibrated against a 1.4-second index; the same file
# at the same size now takes eight to eleven seconds when the archive is having a
# slow hour, and a gate that stops every build for that is not protecting
# anything - the build has its own 45-minute budget and the crawl diagnosis that
# named the 503s in run 328. Twenty still catches what matters: the thirty-second
# hang, the 5xx, the short body and the dead service.
budget=${CHECK_MIRROR_SECONDS:-20}
timeout=${CHECK_MIRROR_TIMEOUT:-30}

# One request, timed. --retry is deliberately absent: a budget is what is being
# measured, and retrying inside it would report the mirror as healthy for a
# second attempt while the first one took thirty seconds.
# -L because the pin is written http:// and the service redirects to https://;
# apt follows that redirect, so a check that did not would call a healthy mirror
# broken. The time measured is the whole chain, which is what apt pays too.
degraded=0
slow=0
for suite in $suite_list; do
    url="${mirror%/}/dists/${suite}/main/binary-amd64/Packages.xz"
    result=$(curl -sSL -o /dev/null -w '%{http_code} %{time_total} %{size_download}\n' \
        --max-time "$timeout" "$url" 2>/dev/null || true)
    code=$(printf '%s\n' "$result" | awk 'NF {print $1}' | tail -1)
    seconds=$(printf '%s\n' "$result" | awk 'NF {print $2}' | tail -1)
    bytes=$(printf '%s\n' "$result" | awk 'NF {print $3}' | tail -1)
    code=${code:-000}
    seconds=${seconds:-0}

    # awk compares, because bash cannot do floating point and this has to say
    # the real number rather than a rounded one.
    too_slow=$(awk -v s="$seconds" -v b="$budget" 'BEGIN { print (s + 0 > b + 0) ? "yes" : "no" }')

    if [ "$code" = 404 ]; then
        # A pocket this snapshot does not carry is not an outage: the build's own
        # package-list check decides what to do about it, and inventing a failure
        # here would stop builds for something the archive never promised.
        printf 'check-mirror: %s is not published on this snapshot (404), so it is not counted against the archive\n' "$suite"
        continue
    fi

    if [ "$code" != 200 ] || [ "${bytes:-0}" -lt 1000 ]; then
        printf 'check-mirror: %s answered %s in %ss (%s bytes), and the budget is %ss for it.\n' \
            "$url" "$code" "$seconds" "${bytes:-0}" "$budget" >&2
        degraded=1
        break
    fi

    if [ "$too_slow" = yes ]; then
        # A 200 that took longer than the budget is a slow archive, not a broken
        # one, and saying "degraded" here sends the next reader looking for an
        # outage that is not there. It still stops the build: the point of the
        # gate is not to spend twenty minutes on an archive this slow.
        printf 'check-mirror: %s answered 200 in %ss (%s bytes), over the %ss budget: the archive is slow, not broken.\n' \
            "$url" "$seconds" "${bytes:-0}" "$budget" >&2
        slow=1
        break
    fi

    printf 'check-mirror: %s answered 200 in %ss, %s bytes, inside the %ss budget\n' \
        "$url" "$seconds" "$bytes" "$budget"
done

if [ "$slow" = 1 ]; then
    printf 'check-mirror: the pinned snapshot is serving but too slowly for a build to start now. Nothing in the repository is wrong; this check passes again when it answers inside the budget.\n' >&2
    exit 1
fi

if [ "$degraded" = 1 ]; then
    printf 'check-mirror: the pinned snapshot is degraded, not merely slow, so no build can run until it serves again. Nothing in the repository is wrong and nothing here should be changed to work around it.\n' >&2
    exit 1
fi
