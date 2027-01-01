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

# A guest that has only just reached multi-user has no upstream resolver yet:
# run 172's check ran seconds after netplan-configured, resolv.conf was still
# systemd-resolved's stub at 127.0.0.53 with nothing behind it, and the first
# answer was "cannot resolve". The link comes up a few seconds later, so the
# question is asked again, bounded, and the last answer is what fails the proof.
tries=${NET_RETRIES:-12}
gap=${NET_GAP:-10}
n=1
last=""
while [ "$n" -le "$tries" ]; do
    if out=$("$resolve" hosts "$host" 2>&1); then
        echo "resolved $host: $(printf '%s\n' "$out" | sed -n '1p')"
        break
    fi
    last=$out
    n=$((n + 1))
    if [ "$n" -le "$tries" ]; then sleep "$gap"; fi
done
if [ "$n" -gt "$tries" ]; then
    # The evidence goes in before the verdict. Run 172 printed "cannot resolve
    # github.com:" with nothing after the colon, because getent printed nothing -
    # and "asked three seconds after the link came up" and "never got a lease"
    # produce that same line. Which one it was is the whole question, so it is
    # answered from the interface, the route table and the resolver, here, rather
    # than guessed in the caller's failure message.
    addr=$(timeout 10 ip -4 addr 2>&1)
    route=$(timeout 10 ip route 2>&1)
    dns=$(timeout 10 resolvectl dns 2>&1)
    echo "--- the guest's own networking, at the moment of failure ---"
    printf '%s\n' "$addr" | sed 's/^/   | /'
    printf '%s\n' "$route" | sed 's/^/   | /'
    printf '%s\n' "$dns" | sed 's/^/   | /'
    has_addr=no
    has_route=no
    case $addr in *"inet "*) has_addr=yes ;; esac
    case $route in *"default via"*) has_route=yes ;; esac
    if [ "$has_addr" = no ]; then
        why="no IPv4 address on any interface"
    elif [ "$has_route" = no ]; then
        why="an address but no default route"
    else
        why="an address and a default route, and the resolver still answered nothing ($last)"
    fi
    echo "cannot resolve $host after $tries attempts over $((tries * gap))s: $why"
    exit 1
fi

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
