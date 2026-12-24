# Cisco IOS-XE MP-BGP VRF Route Leaking Command Selection Guide

> **Study companion for "MP-BGP VRF Route Leaking (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. Almost every leaking decision in this lab is made in one of three places: the **VRF definition** (route targets, import/export maps), a **route-map** (which prefixes, which RTs to add), or **BGP** (what gets originated and who peers with whom).

## 1. Where commands go

```ios
vrf definition SHARED
 rd 10.0.0.3:99                             ! identity of the route (uniqueness only)
 address-family ipv4
  route-target export 65000:99              ! RTs attached to everything this VRF exports
  route-target import 65000:1               ! RTs this VRF accepts
  import map SHARED-IMPORT                  ! filter on what the imports above let in
  export map SHARED-EXPORT                  ! change RTs (or filter) per prefix on export
  import ipv4 unicast map GLOBAL-TO-VRF     ! global BGP table -> this VRF
  export ipv4 unicast map VRF-TO-GLOBAL     ! this VRF -> global BGP table
!
router bgp 65000
 no bgp default ipv4-unicast                ! no accidental IPv4 sessions
 neighbor 10.0.0.100 remote-as 65000
 neighbor 10.0.0.100 update-source Loopback0
 address-family vpnv4
  neighbor 10.0.0.100 activate
  neighbor 10.0.0.100 send-community extended   ! RTs are extended communities
 address-family ipv4 vrf SHARED
  network 10.99.1.0 mask 255.255.255.0      ! originate VRF prefixes here
```

| `vrf definition` → `address-family ipv4` | `route-map` | `router bgp` |
| --- | --- | --- |
| `rd` (directly under `vrf definition`) | `match ip address prefix-list` | `neighbor ... remote-as`, `update-source` |
| `route-target import/export/both` | `match extcommunity <list>` | `address-family vpnv4`: `activate`, `send-community extended`, `route-reflector-client` |
| `import map`, `export map` | `set extcommunity rt <rt> additive` | `address-family ipv4 vrf <v>`: `network`, `neighbor` (PE–CE) |
| `import ipv4 unicast map`, `export ipv4 unicast map` | | `address-family ipv4`: `network` (global prefixes for leaking) |

`route-replicate` lives somewhere else: `vrf definition <dst>` → `address-family ipv4 unicast`, or `global-address-family ipv4 unicast` for the global table.

### Placement traps

- **`rd` goes directly under `vrf definition`,** not under the address family.
- **RD isn't RT.** The RD only makes a VPNv4 route unique. Nothing imports by RD.
- **An `import map` can only narrow.** It filters what the `route-target import` lines already let in. If no RT matches, the map never sees the route.
- **`set extcommunity rt` without `additive` replaces every RT** on the route, including the VRF's own export RT. Use `additive` to tag one prefix with an extra RT.
- **`import ipv4 unicast map` reads the global *BGP* table,** not the RIB. Connected or IGP prefixes must be originated into `address-family ipv4` first (`network`).
- **`export ipv4 unicast map` needs an export RT on IOL-XE.** With no `route-target export` on the VRF, the export map's prefix count stays at 0 and nothing reaches the global table. An export RT that no VRF imports keeps the VRF local.

## 2. Command selection

### MP-BGP core

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| PEs peer only with the RR | `neighbor <rr> remote-as`, `update-source Loopback0` | BGP | Loopbacks must be reachable in the IGP, with labels (LDP) |
| VPNv4 only, no IPv4 session | `no bgp default ipv4-unicast` | BGP | Needed on every core router, before the neighbors |
| RTs carried to the RR | `send-community extended` | AF vpnv4 | Without it, every import fails silently |
| RR reflects VPNv4 | `neighbor <pe> route-reflector-client` | AF vpnv4 (RR) | A peer-group keeps it short |
| Unique route per site | `rd <PE-Lo0>:<vrf-id>` (type 1) | vrf definition | Same RD on two PEs hides one path at the RR |

### Leaking between VRFs

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Two VRFs share everything | `route-target import <other-rt>` | vrf AF | Works between PEs and on the same PE |
| Share **one** prefix with other VRFs | export map: `match` the prefix, `set extcommunity rt <x> additive` | route-map + `export map` | Other VRFs import `<x>`, not the source's own RT |
| Accept routes but drop some | `import map` with `deny` + `permit` sequences | route-map + `import map` | The last sequence must permit, or nothing is imported |
| Only accept routes from certain VRFs | `match extcommunity <list>` in the import map | `ip extcommunity-list standard <n> permit rt <rt>` | |
| Hub-and-spoke | hub: export `hub-rt`, import `spoke-rt`; spokes: the opposite | vrf AF | Spokes never import `spoke-rt`, so they never see each other |
| Imported route re-exported? | No | | Routes imported into a VRF keep their original RTs and aren't re-exported |

### Leaking with the global table

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Global prefixes into a VRF | `import ipv4 unicast map <rm>` | vrf AF | Prefix must be in the global BGP table (`network` in AF ipv4) |
| VRF prefixes into global | `export ipv4 unicast map <rm>` | vrf AF | IOL-XE: needs a `route-target export` on the VRF |
| Copy RIB routes without BGP | `route-replicate from vrf <src> unicast <proto> route-map <rm>` | `global-address-family ipv4 unicast` or destination vrf AF | RIB only, one direction. Traffic needs the reverse leak too |
| Static leaking | `ip route vrf <v> <pfx> <mask> <if> <nh> global` | global | Banned in this lab |

## 3. Common designs

### Extranet with an extra RT

```ios
ip prefix-list DNS seq 5 permit 10.99.1.0/24
route-map SHARED-EXPORT permit 10
 match ip address prefix-list DNS
 set extcommunity rt 65000:999 additive
route-map SHARED-EXPORT permit 20          ! everything else keeps only 65000:99
```

Customers import 65000:999. They never import 65000:99, so the internal service (10.99.2.0/24) stays invisible. SHARED imports the customers' RTs for the return path. The two customers stay isolated because neither imports the other's RT and imported routes aren't re-exported.

### Why the RR shows everything and a PE doesn't

A route reflector keeps every VPNv4 route, because its clients might need any of them. A PE without RR configuration drops routes that no local VRF imports (automatic RT filtering). So `show bgp vpnv4 unicast all <prefix>` on PE2 saying "not in table" means "no VRF on PE2 imports its RTs", which is how you prove GUEST stayed local.

### Hub-and-spoke caveat

This lab checks route visibility only. In a production hub-and-spoke VPN, spoke-to-spoke traffic is forced through a hub CE, which needs two VRFs (or two interfaces) on the hub PE: one importing the spoke routes, one exporting a summary or default back to the spokes.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| VPNv4 sessions and prefix counts | `show bgp vpnv4 unicast all summary` |
| Is a peer an RR client? | `show bgp vpnv4 unicast all neighbors <ip> \| include Route-Reflector` |
| Which RTs does a route carry? | `show bgp vpnv4 unicast rd <rd> <prefix>/<len>` (look for `Extended Community`) |
| What's in a VRF, by RD? | `show bgp vpnv4 unicast vrf <v>` |
| Are import/export maps matching? | `show bgp vpnv4 unicast vrf <v> \| include Map` (prefix count per map) |
| What reached the VRF's RIB? | `show ip route vrf <v> bgp` |
| Was a route replicated? | `show ip route <prefix>` (`replicated from topology(<vrf>)`) |
| Is an IPv4 session up by mistake? | `show bgp ipv4 unicast summary` |

| Symptom | Check first |
| --- | --- |
| No VPNv4 prefixes received | `send-community extended`, `activate` under AF vpnv4 |
| Prefix at the RR, missing in a VRF | The VRF's `route-target import`, then the import map |
| Extra RT missing on the RR | Export map not applied, or `set extcommunity rt` without `additive` replaced the RTs |
| SHARED learns nothing after adding an import map | No final `permit` sequence in the route-map |
| Export map count 0/1000 | IOL-XE: add a `route-target export` to the VRF |
| Global prefix not imported into the VRF | It isn't in `show bgp ipv4 unicast`; originate it with `network` |
| Spokes see each other | A spoke imports the spoke RT |
| Customers see each other | A customer imports the other's RT, or SHARED's own RT |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** MP-BGP VRF Route Leaking (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no static routes, don't configure CE1, RR has no VRFs, customers never import 65000:99, SHARED filtering on PE3 only

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: customers see only the DNS prefix | export map adding `65000:999 additive` | vrf SHARED + route-map | Tags one prefix; customers import 999 | Customers import 65000:99; banned, and leaks 10.99.2.0/24 |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: remove `additive` from the export map | On RR, 10.99.1.0/24 carries only RT:65000:999 |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
