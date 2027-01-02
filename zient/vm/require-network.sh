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
# NET_IP exists for the same reason NET_RESOLVE does: so the checks can feed a
# machine with no NIC, a machine with a NIC and no route, and a machine with both,
# without needing one of each.
ipcmd=${NET_IP:-ip}

# A guest that has only just reached multi-user has no upstream resolver yet:
# run 172's check ran seconds after netplan-configured, resolv.conf was still
# systemd-resolved's stub at 127.0.0.53 with nothing behind it, and the first
# answer was "cannot resolve". The link comes up a few seconds later, so the
# question is asked again, bounded, and the last answer is what fails the proof.
# The system may still be coming up when this is asked. Run 204's debug prompt
# appeared at console line 553, basic.target was not reached until line 640 and
# NetworkManager started at line 654 - all inside the 120s this check was spending
# - so it gave up while the system was still starting and the answer depended on
# how fast TCG happened to boot that day. The budget starts after the system says
# it is up, and the wait is bounded and says what it waited for.
boot_wait=${NET_BOOT_WAIT:-120}
if [ "$boot_wait" -gt 0 ] && command -v systemctl > /dev/null 2>&1; then
    waited=0
    reached=no
    while [ "$waited" -lt "$boot_wait" ]; do
        if systemctl is-active --quiet multi-user.target 2>/dev/null; then
            reached=yes
            break
        fi
        sleep 5
        waited=$((waited + 5))
    done
    if [ "$reached" = yes ]; then
        echo "the system reached multi-user.target after ${waited}s"
    else
        # A unit that is part of reaching multi-user.target cannot wait for it to
        # be reached. Say so rather than pretend the wait succeeded.
        echo "multi-user.target was still not active after ${boot_wait}s; asking anyway"
    fi
fi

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
    addr=$(timeout 10 "$ipcmd" -4 addr 2>&1)
    route=$(timeout 10 "$ipcmd" route 2>&1)
    dns=$(timeout 10 resolvectl dns 2>&1)
    # An address with no default route is what one manager writing a static
    # address while another waits for a lease looks like, so the link, the route
    # table's own default view, both managers' states and the lease files go in
    # beside the address. Run 179 resolved and run 185 resolved; run 188 got an
    # address on enp0s2 and no gateway and never recovered in 120 seconds, on the
    # same guest and the same qemu line - so the next run has to say which
    # manager took the interface rather than leave it to be guessed.
    # The interface name is on the "2: enp0s2: <...>" line, not on the inet line.
    # This used to take the field before "inet", which on an indented inet line is
    # field zero - the whole line - and passed that to ip link show as a device
    # name, so run 204's block read 'Device "    inet 127.0.0.1/8 scope host lo"
    # does not exist' and could not say whether the machine had a NIC at all.
    all_ifaces=$(printf '%s\n' "$addr" | awk '/^[0-9]+: /{name=$2; sub(/:$/,"",name); print name}')
    addrs=$(printf '%s\n' "$addr" | awk '/^[0-9]+: /{name=$2; sub(/:$/,"",name); next} /inet /{if (name != "") print name}')
    iface=$(printf '%s\n' "$addrs" | grep -v '^lo$' | head -1)
    [ -n "$iface" ] || iface=$(printf '%s\n' "$all_ifaces" | grep -v '^lo$' | head -1)
    default=$(timeout 10 "$ipcmd" route show default 2>&1)
    all_links=$(timeout 10 "$ipcmd" -o link show 2>&1)
    link=$(timeout 10 "$ipcmd" -o link show "${iface:-lo}" 2>&1)
    netctl=$(timeout 15 networkctl status "${iface:-lo}" 2>&1)
    nmcli=$(timeout 15 nmcli device show "${iface:-lo}" 2>&1)
    managers=$(timeout 15 systemctl is-active NetworkManager systemd-networkd \
      netplan-configure.service networkd-dispatcher.service systemd-resolved 2>&1)
    resolv=$(timeout 10 cat /etc/resolv.conf 2>&1)
    echo "--- the guest's own networking, at the moment of failure ---"
    printf '%s\n' "$addr" | sed 's/^/   | /'
    printf '%s\n' "$route" | sed 's/^/   | /'
    printf '%s\n' "$dns" | sed 's/^/   | /'
    echo "--- every interface on this machine, with or without an address ---"
    printf '%s\n' "$all_links" | sed 's/^/   | /'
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
    ipv4_ifaces=$(printf '%s\n' "$addrs" | grep -v '^lo$' | sort -u | tr '\n' ' ')
    [ -n "$ipv4_ifaces" ] && has_addr=yes
    case $route in *"default via"*) has_route=yes ;; esac
    if [ "$has_addr" = no ]; then
        why="no IPv4 address on any interface except loopback (interfaces present: $(printf '%s' "${all_ifaces:-none}" | tr '\n' ' '); addresses on loopback only: $(printf '%s' "$addrs" | sort -u | tr '\n' ' '))"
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
