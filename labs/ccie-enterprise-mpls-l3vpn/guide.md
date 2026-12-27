# Cisco IOS-XE MPLS L3VPN PE-CE Routing Command Selection Guide

> **Study companion for "MPLS L3VPN PE-CE Routing (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. Every PE-CE protocol follows the same pattern: **run the protocol in the VRF**, then **redistribute both ways** between it and BGP (except BGP PE-CE, where the CE is simply a BGP neighbor in the VRF address family).

## 1. Where commands go

```ios
router ospf 10 vrf RED                       ! one OSPF process per VRF
 area 0 sham-link 10.255.0.1 10.255.0.2 cost 10
 redistribute bgp 65000                      ! VPN routes -> CE
 network 100.64.1.0 0.0.0.3 area 0
!
router eigrp CUST                            ! named mode
 address-family ipv4 unicast vrf GREEN autonomous-system 100
  network 100.64.3.0 0.0.0.3
  topology base
   redistribute bgp 65000 metric 10000 100 255 1 1500   ! EIGRP needs a seed metric
!
router bgp 65000
 address-family vpnv4
  neighbor 10.0.0.100 activate
  neighbor 10.0.0.100 send-community extended
 address-family rtfilter unicast              ! route-target constraint
  neighbor 10.0.0.100 activate
 address-family ipv4 vrf RED
  network 10.255.0.1 mask 255.255.255.255    ! sham-link endpoint: BGP, never OSPF
  redistribute ospf 10 match internal external 1 external 2
 address-family ipv4 vrf BLUE
  neighbor 100.64.2.2 remote-as 65010
  neighbor 100.64.2.2 activate
  neighbor 100.64.2.2 as-override
 address-family ipv4 vrf GREEN
  redistribute eigrp 100 route-map GREEN-TO-BGP
```

| `router ospf <pid> vrf <v>` | `router eigrp <name>` → `address-family ipv4 unicast vrf <v> autonomous-system <as>` | `router bgp` → `address-family ipv4 vrf <v>` |
| --- | --- | --- |
| `area <a> sham-link <src> <dst> cost <c>` | `network` | `neighbor <ce> remote-as`, `activate` |
| `redistribute bgp <as>` | `topology base` → `redistribute bgp <as> metric ...` | `neighbor <ce> as-override` / `allowas-in` |
| `domain-id`, `capability vrf-lite` (CE) | | `neighbor <ce> maximum-prefix <n> [<pct>] [warning-only]` |
| | | `redistribute ospf <pid> match ...`, `redistribute eigrp <as> route-map` |

### Placement traps

- **The sham-link endpoint is a VRF loopback advertised in BGP, not in OSPF.** If OSPF also learns it, the PE has an OSPF route to the far endpoint and the sham link flaps or never comes up.
- **EIGRP named mode puts redistribution under `topology base`,** not directly under the address family.
- **`redistribute ospf` into BGP only takes internal routes by default.** Add `match internal external 1 external 2` if the customer has externals.
- **Re-entering `redistribute eigrp 100` without the route-map doesn't remove the route-map.** Use `no redistribute eigrp 100` first.
- **Route-target constraint is its own address family** (`rtfilter unicast`), activated on both the PE and the RR. The RR also needs `route-reflector-client` in that address family.

## 2. Command selection

### Core

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| VPNv4 only, no IPv4 session | `no bgp default ipv4-unicast` | BGP | On every core router |
| RR sends each PE only what it imports | `address-family rtfilter unicast` + `activate` (+ `route-reflector-client` on the RR) | BGP | Without it, the RR sends everything and the PE drops what it doesn't import |
| VRF identity and membership | `rd <Lo0>:<id>`, `route-target export/import` | vrf definition | RD under `vrf definition`, RTs under the address family |

### OSPF PE-CE (RED)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| VPN routes reach the CE | `redistribute bgp 65000` | router ospf vrf | Arrive as type 3 (same domain ID) or type 5 |
| CE routes enter the VPN | `redistribute ospf <pid> match internal external 1 external 2` | AF ipv4 vrf | |
| A backdoor link wins (intra-area beats inter-area) | `area 0 sham-link <local> <remote> cost <c>` | router ospf vrf | Endpoints are /32 VRF loopbacks in BGP; check the backdoor cost is higher than the sham-link path |
| Different OSPF process IDs on the PEs | `domain-id <value>` | router ospf vrf | Same domain ID keeps routes type 3 instead of type 5 |
| A CE runs OSPF in a VRF (VRF-lite) | `capability vrf-lite` | CE router ospf vrf | Pre-configured on CE1/CE2: a VRF OSPF process otherwise behaves like a PE and ignores LSAs with the down bit set |

### BGP PE-CE (BLUE)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Both sites use the same AS, and only the PE may change | `neighbor <ce> as-override` | AF ipv4 vrf | The PE replaces the customer AS with 65000 |
| Same AS, and the CE may change | `neighbor <pe> allowas-in` on the CE | CE | Not allowed in this lab: CE config is final |
| Warn, but don't drop, above N prefixes | `neighbor <ce> maximum-prefix <n> warning-only` | AF ipv4 vrf | Without `warning-only`, the session shuts down |

### EIGRP PE-CE (GREEN)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| VPN routes reach the CE | `redistribute bgp 65000 metric <bw> <dly> <rel> <load> <mtu>` | named AF → `topology base` | No metric, no routes |
| Remote site routes stay internal | Same AS on both PEs | | The EIGRP extended communities carried in BGP rebuild the internal route; `D EX` means the AS or the redistribution doesn't match |
| PE-CE links stay out of the VPN | `redistribute eigrp 100 route-map <rm>` that denies 100.64.0.0/16 le 32 | AF ipv4 vrf | The PE's own connected link is in EIGRP, so plain redistribution carries it |

## 3. Common designs

### Why the sham link changes the path

Without a sham link, the PEs turn each site's routes into BGP and back into OSPF, so the remote LAN reaches the CE as an **inter-area** (type 3) route via the PE. The backdoor carries the same prefix as an **intra-area** route, and OSPF always prefers intra-area, whatever the cost. The sham link makes the MPLS path look like an intra-area link (an OSPF adjacency between the PEs), so the two paths compete on cost: the sham link at 10 beats the backdoor at 100.

### Route-target constraint

The RR normally sends every VPNv4 route to every PE, and each PE throws away what no local VRF imports. With RT constraint, each PE advertises its import RTs to the RR in the `rtfilter` address family, and the RR only sends matching routes. `show bgp rtfilter unicast all` on the RR shows which RTs each PE asked for.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| VPNv4 and RT constraint sessions | `show bgp vpnv4 unicast all summary`, `show bgp rtfilter unicast all summary` |
| Which RTs did each PE request? | `show bgp rtfilter unicast all` (on the RR) |
| Is the sham link up, at what cost? | `show ip ospf sham-links` |
| Which path does the CE use? | `show ip route vrf RED <prefix>` (type intra area, via the PE subinterface) |
| VRF OSPF adjacencies | `show ip ospf neighbor` (lists every process) |
| Is the AS overridden? | `show ip bgp vpnv4 vrf BLUE <prefix>` on the PE, `show ip route vrf BLUE bgp` on the CE |
| Maximum-prefix setting | `show bgp vpnv4 unicast vrf BLUE neighbors <ce> \| include Maximum prefixes` |
| Internal or external EIGRP? | `show ip route vrf GREEN eigrp` (`D` vs `D EX`) |

| Symptom | Check first |
| --- | --- |
| Sham link stays down | Endpoint /32s in BGP and reachable in the VRF; endpoints not in OSPF |
| CE still uses the backdoor | Sham link down, or its cost plus the PE-CE costs is higher than the backdoor |
| BLUE routes received by the PE but missing on the CE | AS-path loop: add `as-override` |
| EIGRP CE has no remote routes | `redistribute bgp` has no metric, or it isn't under `topology base` |
| Remote EIGRP routes are `D EX` | Different AS numbers, or the route came in through another protocol |
| PE-CE link subnets at the other site | Missing route-map on `redistribute eigrp` (or `redistribute connected`) |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** MPLS L3VPN PE-CE Routing (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no static routes, don't configure CE1/CE2, P has no VRFs, core OSPF and LDP unchanged

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: BLUE sites share AS 65010 | `neighbor <ce> as-override` | PE AF ipv4 vrf BLUE | Only the PE may change | `allowas-in` on the CE; CE config is final |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut PE1's Et0/1.10 | RED site 1 reaches site 2 over the backdoor; restores to MPLS when it comes back |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
