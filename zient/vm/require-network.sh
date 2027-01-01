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
    # An address with no default route is what one manager writing a static
    # address while another waits for a lease looks like, so the link, the route
    # table's own default view, both managers' states and the lease files go in
    # beside the address. Run 179 resolved and run 185 resolved; run 188 got an
    # address on enp0s2 and no gateway and never recovered in 120 seconds, on the
    # same guest and the same qemu line - so the next run has to say which
    # manager took the interface rather than leave it to be guessed.
    iface=$(printf '%s\n' "$addr" | awk '/inet /{for(i=1;i<=NF;i++) if($i=="inet"){print $(i-1); exit}}')
    default=$(timeout 10 ip route show default 2>&1)
    link=$(timeout 10 ip -o link show "${iface:-lo}" 2>&1)
    netctl=$(timeout 15 networkctl status "${iface:-lo}" 2>&1)
    nmcli=$(timeout 15 nmcli device show "${iface:-lo}" 2>&1)
    managers=$(timeout 15 systemctl is-active NetworkManager systemd-networkd \
      netplan-configure.service networkd-dispatcher.service systemd-resolved 2>&1)
    resolv=$(timeout 10 cat /etc/resolv.conf 2>&1)
    echo "--- the guest's own networking, at the moment of failure ---"
    printf '%s\n' "$addr" | sed 's/^/   | /'
    printf '%s\n' "$route" | sed 's/^/   | /'
    printf '%s\n' "$dns" | sed 's/^/   | /'
    echo "--- the default route, asked for on its own ---"
    if [ -n "$default" ]; then printf '%s\n' "$default" | sed 's/^/   | /'; else echo "   | (no default route in the table)"; fi
    echo "--- the interface carrying the address: ${iface:-none} ---"
    printf '%s\n' "$link" | sed 's/^/   | /'
    printf '%s\n' "$netctl" | head -20 | sed 's/^/   | /'
    printf '%s\n' "$nmcli" | head -20 | sed 's/^/   | /'
    echo "--- the managers, by unit, in this order: NetworkManager systemd-networkd netplan-configure networkd-dispatcher systemd-resolved ---"
    printf '%s\n' "$managers" | sed 's/^/   | /'
    echo "--- /etc/resolv.conf as it stands ---"
    printf '%s\n' "$resolv" | head -6 | sed 's/^/   | /'
    echo "--- the leases the guest holds ---"
    leases_seen=no
    for lease in /run/systemd/netif/leases/*; do
      [ -f "$lease" ] || continue
      leases_seen=yes
      echo "   | $lease"
      sed 's/^/   |    /' "$lease" 2>/dev/null | head -12
    done
    [ "$leases_seen" = yes ] || echo "   | (no lease file under /run/systemd/netif/leases)"
    timeout 10 ls -l /var/lib/NetworkManager 2>&1 | head -8 | sed 's/^/   | /'
    has_addr=no
    has_route=no
    # Loopback does not count. Run 188's "ip -4 addr" held only 127.0.0.1 on lo -
    # enp0s2 had no address at all - and this verdict read the loopback line as
    # "an address", then blamed the default route for a link that never got one.
    ipv4_ifaces=$(printf '%s\n' "$addr" | awk '/inet /{for(i=1;i<=NF;i++) if($i=="inet"){print $(i-1)}}' | grep -v '^lo$' | tr '\n' ' ')
    [ -n "$ipv4_ifaces" ] && has_addr=yes
    case $route in *"default via"*) has_route=yes ;; esac
    if [ "$has_addr" = no ]; then
        why="no IPv4 address on any interface except loopback (addresses found on: none)"
    elif [ "$has_route" = no ]; then
        why="an address on ${ipv4_ifaces% } and no default route"
    else
        why="an address on ${ipv4_ifaces% } and a default route, and the resolver still answered nothing ($last)"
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
