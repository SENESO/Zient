#!/bin/sh
# Pull Canonical's updates, snapshot them, merge Zient's own packages, publish
# the result signed with Zient's key.
#
# This is the whole point of owning a repository: the user's machine talks to
# repo.zient.io and to nothing else for the packages Zient pins to itself.
# Canonical still writes the security fixes; this script is what carries them.
#
# Usage:
#   repo/scripts/zient-repo-sync.sh              # do it
#   repo/scripts/zient-repo-sync.sh --dry-run    # print the commands and stop
#
# Environment:
#   APTLY_CONF   default repo/aptly/aptly.conf
#   SERIES       default resolute (Ubuntu 26.04)
#   KEEP         how many merged snapshots to keep, default 10
#   GNUPGHOME    where the signing key lives, default /srv/zient-repo/gnupg

set -eu

APTLY_CONF=${APTLY_CONF:-$(dirname "$0")/../aptly/aptly.conf}
SERIES=${SERIES:-resolute}
KEEP=${KEEP:-10}
GNUPGHOME=${GNUPGHOME:-/srv/zient-repo/gnupg}
export GNUPGHOME

DRY_RUN=0
[ "${1:-}" = "--dry-run" ] && DRY_RUN=1

say() { printf 'zient-repo-sync: %s\n' "$*" >&2; }

run() {
    if [ "$DRY_RUN" = "1" ]; then
        printf '  would run: %s\n' "$*" >&2
        return 0
    fi
    "$@"
}

aptly_() { aptly -config="$APTLY_CONF" "$@"; }

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
FILTER=$(grep -v '^#' "$(dirname "$0")/../policy/mirror-filter.txt" | tr -d '\n')

say "series $SERIES, stamp $STAMP, dry run $DRY_RUN"

# 1. mirrors, one per pocket we republish
for pocket in "${SERIES}-security" "${SERIES}-updates"; do
    mirror="ubuntu-$pocket"
    if [ "$DRY_RUN" = "1" ] || ! aptly_ mirror show "$mirror" >/dev/null 2>&1; then
        url=http://archive.ubuntu.com/ubuntu
        [ "$pocket" = "${SERIES}-security" ] && url=http://security.ubuntu.com/ubuntu
        run aptly_ mirror create -architectures=amd64 -filter="$FILTER" \
            "$mirror" "$url" "$pocket" main universe
    fi
    run aptly_ mirror update "$mirror"
    run aptly_ snapshot create "$mirror-$STAMP" from mirror "$mirror"
done

# 2. Zient's own packages
run aptly_ repo create -distribution="$SERIES" -component=main zient-local
if ls /srv/zient-repo/local/*.deb >/dev/null 2>&1; then
    run aptly_ repo add zient-local /srv/zient-repo/local
fi
run aptly_ snapshot create "zient-local-$STAMP" from repo zient-local

# 3. one snapshot that is the release: Canonical's pockets plus ours
run aptly_ snapshot merge "zient-$STAMP" \
    "ubuntu-${SERIES}-security-$STAMP" \
    "ubuntu-${SERIES}-updates-$STAMP" \
    "zient-local-$STAMP"

# 4. publish it under Zient's key
FINGERPRINT=$(GNUPGHOME="$GNUPGHOME" gpg --list-keys --with-colons \
    "Zient Archive Signing Key" 2>/dev/null | awk -F: '/^fpr:/ {print $10; exit}')
if [ -z "${FINGERPRINT:-}" ] && [ "$DRY_RUN" = "0" ]; then
    say "no signing key found in $GNUPGHOME; run repo/scripts/zient-repo-key.sh first"
    exit 1
fi
say "signing with ${FINGERPRINT:-<dry run>}"

run aptly_ publish switch -batch -component=main -distribution="$SERIES" \
    -gpg-key="${FINGERPRINT:-DRYRUN}" zient "zient-$STAMP"

# 5. keep the last KEEP merged snapshots, drop the rest
if [ "$DRY_RUN" = "0" ]; then
    aptly_ snapshot list -raw | grep "^zient-" | sort | head -n "-$KEEP" | while read -r old; do
        say "dropping old snapshot $old"
        aptly_ snapshot drop "$old" || true
    done
fi

say "published zient-$STAMP for $SERIES"
