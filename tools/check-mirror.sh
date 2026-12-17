#!/bin/bash
# Does the pinned archive answer, before a build slot is spent finding out?
#
# Every build needs mkosi.conf's Mirror= first: mkosi reads the package indexes
# from it before it installs anything, and the check that stops the build when
# the index is missing costs a runner and a queue slot to run. Two runs were lost
# to it in one morning: 50010202078 died twenty seconds into "Build the image"
# with "HTTP Error 503: Service Unavailable", and 50014051301 then sat in the
# same step for 27 minutes because the mirror answered when it was dispatched and
# had gone away by the time apt asked it for packages.
#
# So the same question is asked here, in seconds, with the answer named. This
# does not decide anything about the image: a 200 here means the archive is
# reachable now, not that the build will succeed.
#
# Usage: tools/check-mirror.sh [mkosi.conf]
#   --print-url   print the Release URL it would fetch and exit, for tests
set -eu

conf=mkosi.conf
print_url=0
for arg in "$@"; do
    case $arg in
        --print-url) print_url=1 ;;
        -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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

# The distribution the Release file is asked for. mkosi defaults it when the
# file does not name one; the image is resolute, so that is the default here.
# mkosi names the family Distribution= (ubuntu) and the codename Release=
# (resolute), and the archive path is built from the release.
codename=$(sed -n 's/^[[:space:]]*Release=\([^[:space:]]*\).*$/\1/p' "$conf" | tail -1)
codename=${codename:-resolute}

url="${mirror%/}/dists/${codename}/Release"

if [ "$print_url" = 1 ]; then
    printf '%s\n' "$url"
    exit 0
fi

timeout=${CHECK_MIRROR_TIMEOUT:-20}
# --retry prints one code per attempt, so the last line is the answer that counts.
code=$(curl -sS -o /dev/null -w '%{http_code}\n' --max-time "$timeout" \
    --retry 2 --retry-delay 2 "$url" 2>/dev/null | tail -1 || true)
code=${code:-000}

if [ "$code" != 200 ]; then
    printf 'check-mirror: %s answered %s, not 200.\n' "$url" "$code" >&2
    printf 'check-mirror: the pinned snapshot is not serving %s, so no build can run until it does. Nothing in the repository is wrong and nothing here should be changed to work around it.\n' "$codename" >&2
    exit 1
fi

printf 'check-mirror: %s answers 200\n' "$url"
