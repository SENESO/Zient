#!/bin/sh
# Build the Zient image on a host that can.
#
# UNTESTED. This script has never built the image, because the machine it was
# written on has no root (sudo refuses with the no_new_privs flag) and no mkosi.
# It is here so the host that does have root runs one command instead of
# reading a checklist. The first run either produces mkosi.output/*.raw or tells
# you which precondition failed.
#
#   tools/build-image.sh              build with the repo's mkosi.conf
#   tools/build-image.sh --force      rebuild from scratch
#   tools/build-image.sh --min-free-gb 45   lower the disk bar (CI reports the
#                                           real number first, then passes it)
set -eu

say() { printf 'zient: %s\n' "$*"; }
die() { printf 'zient: %s\n' "$*" >&2; exit 1; }

MIN_FREE_GB=60
ARGS=""
while [ $# -gt 0 ]; do
    case $1 in
        --min-free-gb) MIN_FREE_GB=$2; shift 2 ;;
        *) ARGS="$ARGS $1"; shift ;;
    esac
done

[ "$(id -u)" -eq 0 ] || die "mkosi builds as root: run this with sudo, or as root"

command -v mkosi >/dev/null 2>&1 || die "mkosi is not installed: apt install mkosi (version 26 or newer)"

version=$(mkosi --version 2>/dev/null | awk '{print $2}' | cut -d. -f1)
case "$version" in
    ''|*[!0-9]*) die "cannot read the mkosi version from 'mkosi --version'" ;;
esac
[ "$version" -ge 26 ] || die "mkosi $version is too old: mkosi.conf needs MinimumVersion=26"

free_gb=$(df -Pk "$(dirname "$0")/.." | awk 'NR==2 {printf "%d", $4/1024/1024}')
[ "$free_gb" -ge "$MIN_FREE_GB" ] \
    || die "need ${MIN_FREE_GB} GB free for the output and the package cache, this has ${free_gb} GB"

mem_mb=$(awk '/^MemTotal:/ {printf "%d", $2/1024}' /proc/meminfo)
[ "$mem_mb" -ge 2000 ] || die "need 2 GB of memory for the build, this has ${mem_mb} MB"

# The host the build will actually download from, read from mkosi.conf rather
# than named here: the archive is pinned to a snapshot date, and a check that
# still named archive.ubuntu.com would pass while the build talked to a
# different host entirely.
mirror_host=$(sed -n 's|^Mirror=[a-z]*://\([^/]*\)/.*|\1|p' mkosi.conf | head -1)
[ -n "$mirror_host" ] || die "mkosi.conf has no Mirror= line, so the build does not know where to download from"
getent hosts "$mirror_host" >/dev/null 2>&1 \
    || die "no DNS for $mirror_host (the mirror in mkosi.conf): the build downloads every package"
say "mirror: $mirror_host"

cd "$(dirname "$0")/.."
say "building in $(pwd) with mkosi $version, ${free_gb} GB free, ${mem_mb} MB memory"

# Every script this build runs has to be there, and the ones it runs by their
# own shebang have to carry the executable bit. A file committed through the web
# editor lands mode 644: run 172 stopped on "Permission denied" without a line
# naming the file or its mode, so this names both before mkosi reads anything.
for script in tools/build-image.sh tools/capture-screenshots.sh \
              iso/build-iso-chassis.sh; do
    [ -f "$script" ] || die "$script does not exist, and the build runs it by its shebang"
    [ -x "$script" ] \
        || die "$script is mode $(stat -c '%a' "$script"), and the build runs it by its shebang; it needs its executable bit"
done
# These are run through python3, here and in the image's post-install, so only
# their presence matters; a missing one is still a build that cannot finish.
for script in tools/package-list.py tools/catalog-desktop-ids.py \
              tools/mask-app-icons.py tools/iconplate.py; do
    [ -f "$script" ] || die "$script does not exist, and the build runs it"
done

# What apt is about to be asked for, with each name resolved, printed before
# mkosi starts. Run 144 died ten minutes in on "E: Unable to locate package"
# for a name we all believed had been replaced; this prints the list mkosi
# actually merges and stops by name when one has no candidate, or when the list
# comes back empty and there is nothing to check.
# Run through python3 because the file carries no executable bit in the tree:
# run 172 stopped here on "Permission denied" before mkosi ever started.
profile=$(printf '%s\n' "$ARGS" | sed -n 's/.*--profile=\([^ ]*\).*/\1/p' | head -1)
if [ -n "$profile" ]; then
    python3 tools/package-list.py --profile "$profile" || exit 1
else
    python3 tools/package-list.py || exit 1
fi
# mkosi has no retry of its own. Two failures are worth another attempt rather
# than a report: a package index the archive is still writing ("Some index files
# failed to download"), and the archive answering 5xx for the packages
# themselves, which is what run 50201845581 died of eighty-five minutes in -
# apt exit 100, sixteen "503  Service Unavailable" lines, and not one package
# installed. At most two extra attempts, each one announced, because a silent
# second attempt would hide a mirror that is persistently broken.
#
# What is not retried is a build that had started installing packages: apt
# fetches every archive before it unpacks the first, so a failure after
# "Unpacking" is not a fetch the archive can be asked for again, and a second
# attempt would throw away everything that got that far and start from an empty
# workspace.
# mkosi is a python program, and python buffers its output when it is writing to
# a pipe - which it is here, because the job console and the published log are
# both pipes. A wedged build then shows its last line as the one before the
# buffer filled, not the one it stopped on. This is the cheapest way to make
# every line appear as it is written.
export PYTHONUNBUFFERED=1

# Which failure, if any, is worth another attempt. One word, because the
# caller says the sentence: "index" for an index the archive was still writing,
# "download" for 5xx on the packages themselves before anything was installed,
# "installed" for the same 5xx after packages had begun to go in, and "other"
# for everything a retry would only repeat. Read from the log, never from the
# exit code: apt answers 100 for every one of them.
retry_reason() {
    log=$1
    if grep -q "Some index files failed to download" "$log" 2>/dev/null; then
        printf 'index\n'
        return 0
    fi
    if grep -qE "Failed to fetch|503  Service Unavailable|HTTP Error 50[0-9]" "$log" 2>/dev/null; then
        if grep -qE "Unpacking |Setting up " "$log" 2>/dev/null; then
            printf 'installed\n'
        else
            printf 'download\n'
        fi
        return 0
    fi
    # A fetch the build makes itself, outside apt: the Colloid theme, and
    # anything else a post-install script pulls. Run 367 died on
    # "curl: (35) Recv failure: Connection reset by peer" while fetching the
    # theme, which is the archive's bad minutes reaching a different host, not a
    # build error. Worth one more whole attempt, and the caller caps it at one.
    if grep -qE "curl: \((28|35|56)\)|Connection reset by peer|Recv failure|Could not resolve host" "$log" 2>/dev/null; then
        printf 'network\n'
        return 0
    fi
    printf 'other\n'
}

attempt=1
network_retry_spent=0
attempt_log=$(mktemp)
while :; do
    status_file=$(mktemp)
    # shellcheck disable=SC2086
    { set +e; mkosi build $ARGS; printf '%s\n' "$?" > "$status_file"; } 2>&1 \
        | tee -a "$attempt_log"
    code=$(cat "$status_file" 2>/dev/null || echo 1)
    rm -f "$status_file"
    if [ "$code" -eq 0 ]; then
        break
    fi
    if [ "$attempt" -ge 3 ]; then
        say "mkosi failed on attempt $attempt and there is no attempt left"
        rm -f "$attempt_log"
        exit "$code"
    fi
    case $(retry_reason "$attempt_log") in
        index)
            say "attempt $attempt failed on a package index the archive was still writing"
            ;;
        download)
            say "attempt $attempt failed on package downloads the archive answered with 5xx"
            ;;
        network)
            if [ "$network_retry_spent" -eq 1 ]; then
                say "attempt $attempt failed on a network fetch again, and the one whole-build retry for that is already spent: not retrying"
                rm -f "$attempt_log"
                exit "$code"
            fi
            network_retry_spent=1
            # The line is quoted so the second attempt is attributable: a retry
            # that does not say what it is retrying is indistinguishable from a
            # build that silently ran twice.
            say "attempt $attempt failed on a network fetch, not on the build; the log says: $(grep -E 'curl: \((28|35|56)\)|Connection reset by peer|Recv failure|Could not resolve host' "$attempt_log" 2>/dev/null | tail -1 | cut -c1-200)"
            ;;
        installed)
            say "mkosi failed on attempt $attempt fetching packages after packages had begun to install: not retrying, because a second attempt would start from an empty workspace and lose the work that got this far"
            rm -f "$attempt_log"
            exit "$code"
            ;;
        *)
            say "mkosi failed on attempt $attempt, and not on a package index or a failed package download: not retrying"
            rm -f "$attempt_log"
            exit "$code"
            ;;
    esac
    attempt=$((attempt + 1))
    # Sixty seconds, not fifteen. apt's own retries are immediate and were all
    # spent inside one bad minute of the archive (run 50201845581); the pause
    # between whole attempts is the only delay there is, so it has to outlast a
    # bad minute rather than sit inside it.
    say "attempt $attempt of 3 follows in 60 seconds"
    sleep 60
done
rm -f "$attempt_log"

for compressed in mkosi.output/*.raw.zst; do
    [ -e "$compressed" ] || continue
    say "decompressing $compressed"
    zstd -d --rm "$compressed"
done

image=$(ls -1t mkosi.output/*.raw 2>/dev/null | head -1 || true)
[ -n "$image" ] || die "mkosi finished but mkosi.output has no .raw image"
# This script runs as root and qemu does not, so the image has to be readable by
# the user who boots it.
chmod 755 mkosi.output 2>/dev/null || true
chmod 644 "$image" 2>/dev/null || true
# chmod alone has not been enough on the runner: give the invoking user the file
# outright when we know who that is.
if [ -n "${SUDO_UID:-}" ]; then
    chown "${SUDO_UID}:${SUDO_GID:-$SUDO_UID}" "$image" 2>/dev/null || true
    chown "${SUDO_UID}:${SUDO_GID:-$SUDO_UID}" mkosi.output 2>/dev/null || true
fi
say "image readable by: $(stat -c '%U:%G %a' "$image" 2>/dev/null || echo unknown)"
say "image: $(pwd)/$image"
say "next: tools/run-vm.sh --image $image"
