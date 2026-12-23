# Cisco IOS/IOS-XE DMVPN with EIGRP Command Selection Guide

> **Study companion for "DMVPN Phase 3 with EIGRP (CCNP Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study.

Start with the requirement, pick the command, then place it in the correct mode. DMVPN is mostly tunnel-interface configuration: NHRP, multicast mapping, protection and EIGRP behaviour all live on `interface Tunnel0`.

## 1. Where commands go

Ask one question: **is this about the overlay link, or about the routing process?** Overlay link: the tunnel interface. Process-wide: `router eigrp`.

```ios
! 1. GLOBAL CONFIG: IKEv1 + IPsec objects
crypto isakmp policy 10
 encryption aes 256
 hash sha512
 authentication pre-share
 group 20
crypto isakmp key <key> address 0.0.0.0
crypto ipsec transform-set TS esp-aes 256 esp-sha512-hmac
 mode transport
crypto ipsec profile DMVPN-IPSEC
 set transform-set TS
!
! 2. TUNNEL INTERFACE: the overlay
interface Tunnel0
 ip nhrp network-id 1
 ip nhrp authentication <string>
 tunnel mode gre multipoint
 tunnel protection ipsec profile DMVPN-IPSEC
 ip summary-address eigrp 1 192.168.0.0 255.255.0.0
!
! 3. ROUTER EIGRP: which interfaces, stub, passive
router eigrp 1
 network 172.16.0.0 0.0.0.255
 passive-interface Ethernet0/0
```

| Global config | `interface Tunnel0` | `router eigrp` |
| --- | --- | --- |
| `crypto isakmp policy`, `crypto isakmp key` | `tunnel mode gre multipoint`, `tunnel source` | `network` |
| `crypto ipsec transform-set` (`mode transport`) | `ip nhrp network-id`, `ip nhrp authentication` | `passive-interface` |
| `crypto ipsec profile` | `ip nhrp map multicast dynamic` (hub) | `eigrp stub` (spokes) |
|  | `ip nhrp nhs ... nbma ... multicast` (spokes) |  |
|  | `ip nhrp redirect` (hub), `ip nhrp shortcut` (spokes) |  |
|  | `ip summary-address eigrp`, `no ip split-horizon eigrp` |  |
|  | `ip mtu`, `ip tcp adjust-mss`, `tunnel protection` |  |

### Placement traps

- **EIGRP summaries are per interface.** `ip summary-address eigrp` goes on Tunnel0, not under `router eigrp`.
- **Split horizon is per interface too.** On the hub, `no ip split-horizon eigrp 1` goes on Tunnel0. With a summary in place you don't need it; without one, spokes never learn each other's /24s.
- **`map multicast dynamic` is the hub's default on IOS-XE** and is hidden from the running config. Configure it anyway when the task asks; just don't expect to see it.
- **Phase 3 is two commands on two kinds of router:** `ip nhrp redirect` on the hub, `ip nhrp shortcut` on the spokes.
- **`eigrp stub` defaults to `connected summary`.** When a task says "only connected", use `eigrp stub connected`.

## 2. Command selection

### Overlay

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Multipoint tunnel | `tunnel mode gre multipoint` | INT | No `tunnel destination` |
| Hub accepts dynamic registrations | `ip nhrp network-id`, `ip nhrp authentication` | INT (hub) | Network ID is local; authentication must match |
| Hub sends multicast to registered spokes | `ip nhrp map multicast dynamic` | INT (hub) | Default, hidden in running config |
| Spoke registers with the hub | `ip nhrp nhs <hub-tunnel> nbma <hub-wan> multicast` | INT (spoke) | `multicast` sends EIGRP hellos to the hub |
| Protect every overlay packet | `tunnel protection ipsec profile <p>` | INT | Same on every router |
| One PSK for any peer | `crypto isakmp key <k> address 0.0.0.0` | Global | Spokes' public addresses aren't known in advance |
| ESP in transport mode | `mode transport` | transform set | GRE already adds the outer header |

### Routing

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| EIGRP on tunnel + LAN only | `network` statements with wildcards | EIGRP | A classful `network 1.0.0.0` would enable the WAN |
| No hellos on a LAN | `passive-interface` | EIGRP |  |
| Hub never queries spokes | `eigrp stub` | EIGRP (spokes) |  |
| Spokes advertise only connected | `eigrp stub connected` | EIGRP (spokes) | Plain `eigrp stub` also advertises summaries |
| Hub advertises only a summary | `ip summary-address eigrp 1 <net> <mask>` | INT Tunnel0 (hub) | Suppresses the /24s toward spokes |
| Spokes learn each other's /24s via the hub | `no ip split-horizon eigrp 1` | INT Tunnel0 (hub) | Not needed when the hub summarizes |

### Phase 3

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Hub tells spokes a better path exists | `ip nhrp redirect` | INT (hub) |  |
| Spoke installs the shortcut | `ip nhrp shortcut` | INT (spokes) | Works with a hub summary; Phase 2 doesn't |

### MTU

| Situation | Command | Mode |
| --- | --- | --- |
| Leave room for GRE + ESP | `ip mtu 1400` | INT Tunnel0 |
| Fix TCP over the overlay | `ip tcp adjust-mss 1360` | INT Tunnel0 |

## 3. Common designs

### Why Phase 3 works with a summary

In Phase 2, a spoke needs the other spoke's exact /24, with the other spoke as next hop, before it builds a direct tunnel. So the hub can't summarize and must disable split horizon. In Phase 3, the spoke follows the summary to the hub, the hub sends an NHRP redirect, and the spoke installs an NHRP shortcut route (`H` in the routing table) for the other spoke's /24. Summaries and direct paths both work.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Are the spokes registered? | `show dmvpn` (hub) |
| What's in the NHRP cache? | `show ip nhrp` |
| Did a shortcut get installed? | `show ip route nhrp`, `show ip nhrp shortcut` |
| Is IPsec up to each peer? | `show crypto isakmp sa`, `show crypto ipsec sa` |
| Which EIGRP neighbors exist? | `show ip eigrp neighbors` |
| Is the spoke a stub, and what kind? | `show ip eigrp neighbors detail` (on the hub) |
| What does the spoke learn? | `show ip route eigrp` |

| Symptom | Check first |
| --- | --- |
| Spoke not registered | NBMA address, NHRP authentication, IPsec |
| Registered, no EIGRP neighbor | `multicast` missing on the spoke's `nhs` line |
| Spokes can't reach each other | No summary and split horizon still on |
| Traffic always goes through the hub | `redirect`/`shortcut` missing; check with `traceroute` after a few packets |
| Hub queries a spoke during convergence | `eigrp stub` missing on that spoke |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** DMVPN Phase 3 with EIGRP (CCNP Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no static routes, don't configure ISPA or ISPB, keep the hub summary

| Requirement                              | Command                | Mode  | Why                        | Rejected alternative                    |
| ---------------------------------------- | ---------------------- | ----- | -------------------------- | --------------------------------------- |
| Example: spokes advertise only connected | `eigrp stub connected` | EIGRP | Exactly what the task says | `eigrp stub`; also advertises summaries |
|                                          |                        |       |                            |                                         |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: ping BR2 LAN from BR1 LAN, then `show ip route nhrp` | Shortcut `H` route to 192.168.3.0/24 via BR2 |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
