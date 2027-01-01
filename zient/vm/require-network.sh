#!/bin/sh
# The guest's network, asked before anything expensive needs it.
#
#   require-network.sh [host] [url]
#
# Prints one line per step and exits non-zero when the network is not there,
# with the resolver's own words, because the alternative is what run 166 did:
# spend forty-five minutes and a run's worth of wall clock learning one line.
# The proof needs the network twice - apt for the scaffolding, and umu's 599 MB
# GE-Proton download - and nothing had ever exercised it in a guest.
#
# NET_RESOLVE and NET_FETCH exist so that zient/ci/check-the-checks.sh can drive
# both answers without a network.
set -u
host=${1:-github.com}
url=${2:-https://github.com/robots.txt}
resolve=${NET_RESOLVE:-getent}
fetch=${NET_FETCH:-curl}

if ! out=$("$resolve" hosts "$host" 2>&1); then
    echo "cannot resolve $host: $out"
    exit 1
fi
echo "resolved $host: $(printf '%s\n' "$out" | sed -n '1p')"

if command -v "$fetch" > /dev/null 2>&1; then
    if ! err=$(timeout 20 "$fetch" -fsS -o /dev/null "$url" 2>&1); then
        echo "cannot fetch $url: $err"
        exit 1
    fi
    echo "fetched $url"
else
    # A bare image may carry neither curl nor wget. A TCP connect to the port is
    # still a real answer about reachability, and it says which test ran.
    case $url in
        https://*) port=443 ;;
        http://*) port=80 ;;
        *) port=443 ;;
    esac
    if ! err=$(timeout 10 bash -c "exec 3<>/dev/tcp/$host/$port" 2>&1); then
        echo "cannot open $host:$port: $err"
        exit 1
    fi
    echo "no $fetch on this image; connected to $host:$port instead"
fi
exit 0
