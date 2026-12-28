# Cisco IOS-XE Advanced BGP Command Selection Guide

> **Study companion for "Advanced BGP (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested on IOL-XE 26.02.1 in CML. For the policy basics (local preference, MED, communities, conditional advertisement), see the BGP Policy lab's guide.

Start with the requirement, pick the command, then place it in the correct mode. Most of these features change **which paths a router knows** (best-external, add-paths, ORF) or **how the AS looks from outside** (confederation, local-as), so verify them in `show ip bgp <prefix>` and in a neighbor's view, not only in the running config.

## 1. Where commands go

```ios
router bgp 65001                              ! the sub-AS number, not 100
 bgp confederation identifier 100            ! what the outside world sees
 bgp confederation peers 65002               ! only on routers that peer with that sub-AS
 bgp cluster-id 0.0.0.22                     ! RR only
 neighbor 198.18.1.2 fall-over bfd           ! session-level, not per address family
 neighbor 198.18.5.2 local-as 64999 no-prepend replace-as
 address-family ipv4
  bgp advertise-best-external
  bgp dampening 10 750 2000 40
  bgp additional-paths select all             ! RR: compute extra paths
  bgp additional-paths install                ! receiver: PIC backup in CEF
  neighbor 10.255.0.4 route-reflector-client
  neighbor 10.255.0.4 additional-paths send
  neighbor 10.255.0.4 advertise additional-paths all
  neighbor 10.255.0.4 capability orf prefix-list receive
  neighbor 198.18.5.2 maximum-prefix 5 80 restart 5
!
interface Ethernet0/0
 bfd interval 300 min_rx 300 multiplier 3    ! BFD timers live on the interface
```

| `router bgp` (global) | `address-family ipv4` | Interface |
| --- | --- | --- |
| `bgp confederation identifier`, `bgp confederation peers` | `bgp advertise-best-external` | `bfd interval <tx> min_rx <rx> multiplier <n>` |
| `bgp cluster-id` | `bgp dampening <half> <reuse> <suppress> <max>` | |
| `neighbor <x> fall-over bfd` | `bgp additional-paths select / send / receive / install` | |
| `neighbor <x> local-as <as> [no-prepend [replace-as]]` | `neighbor <x> additional-paths send / receive`, `advertise additional-paths` | |
| | `neighbor <x> capability orf prefix-list send / receive` | |
| | `neighbor <x> maximum-prefix <n> [<pct>] [restart <min> \| warning-only]` | |

### Placement traps

- **Confederation eBGP keeps the next hop,** like eBGP between ASes would not. R3 has to set `next-hop-self` toward R2, or R2 gets an ISP next hop it can't reach.
- **`replace-as` only exists after `no-prepend`.** `local-as 64999 replace-as` is rejected.
- **`no-prepend` affects routes coming in from the customer** (hides 64999 from the rest of the world). **`replace-as` affects routes going out to the customer** (hides 100 from the customer). The task needs both.
- **Best-external only matters when the external path isn't the best.** R1 still uses R3's path (local preference 200), but advertises its own ISP path so the RR has a second exit.
- **Add-paths needs both ends.** The sender needs `select` plus `send` plus `advertise`, and the receiver needs `receive`. `install` is what makes PIC: a precomputed repair path in CEF.
- **ORF needs a local inbound prefix list on the sender of the ORF.** `capability orf prefix-list send` pushes the list used by `neighbor x prefix-list <name> in`.
- **BFD timers are an interface command;** `fall-over bfd` only registers the BGP session with BFD.

## 2. Command selection

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Split one AS into sub-ASes | `router bgp <sub-as>` + `bgp confederation identifier <as>` | global | Every member router |
| Peer across sub-ASes | `bgp confederation peers <other-sub-as>` + `neighbor <x> remote-as <other-sub-as>` | global | Next hop isn't changed |
| Reflect inside a sub-AS | `neighbor <x> route-reflector-client` (+ `bgp cluster-id`) | AF | Clients don't peer with each other |
| Advertise an external backup path | `bgp advertise-best-external` | AF | Shows `advertise-best-external` on the path |
| Send more than the best path | `bgp additional-paths select all` + `neighbor <x> additional-paths send` + `neighbor <x> advertise additional-paths all` | RR AF | Per neighbor: negotiate only where needed |
| Fast failover (PIC) | `bgp additional-paths install` (+ `neighbor <x> additional-paths receive`) | receiver AF | CEF shows `repair` |
| Peer filters at the source | `neighbor <x> capability orf prefix-list send` + `prefix-list <l> in` (receiver side: `... receive`) | AF | RR has no outbound filter of its own |
| Dampen flapping eBGP routes | `bgp dampening 10 750 2000 40` | AF | Only eBGP paths are dampened |
| Sub-second failure detection | `bfd interval ...` + `neighbor <x> fall-over bfd` | interface + global | Both ends |
| Migrate an AS | `neighbor <x> local-as <old> no-prepend replace-as` | global | Check AS paths on both sides |
| Limit a customer's prefixes | `neighbor <x> maximum-prefix <n> <pct> restart <min>` | AF | `warning-only` would keep the session up |

## 3. Common designs

### Why best-external and add-paths go together

With local preference 200 on R3, every router's best path exits through R3, so without best-external R1 never advertises its ISP path and the RR only ever knows one exit. Best-external gives the RR a second path. Add-paths then lets the RR send both to R4, and `install` puts the second one into CEF as a repair path. If R3's link fails, R4 switches in CEF without waiting for BGP.

### What each side of the migration sees

| Viewer | Without `local-as` tricks | With `local-as 64999 no-prepend replace-as` |
| --- | --- | --- |
| CUST sees ISP routes as | (session fails: CUST expects AS 64999) | `64999 200` |
| ISP sees CUST's route as | – | `100 300` |

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Sub-AS and session state | `show ip bgp summary` (local AS shows the sub-AS) |
| Paths, cluster list, path IDs, flags | `show ip bgp <prefix>` |
| Is the backup in CEF? | `show ip cef <prefix> detail` (look for `repair`) |
| What did a neighbor push as ORF? | `show ip bgp neighbors <x> received prefix-filter` |
| What do I send a neighbor? | `show ip bgp neighbors <x> advertised-routes` |
| Dampening settings and flaps | `show ip bgp dampening parameters`, `show ip bgp dampening flap-statistics` |
| BFD | `show bfd neighbors`, `show ip bgp neighbors <x> \| include BFD` |
| Prefix limit | `show ip bgp neighbors <x> \| include Maximum\|Threshold` |

| Symptom | Check first |
| --- | --- |
| R2's ISP paths not valid | `next-hop-self` missing on R3 toward R2 (confed eBGP keeps the next hop) |
| RR has only one path | `bgp advertise-best-external` missing on R1 |
| R4 has one path | Add-paths not negotiated: check `send` on R2 and `receive` on R4 |
| No `repair` in CEF | `bgp additional-paths install` missing on R4 |
| R2 still sends 200.0.1.0/24 | ORF capability not negotiated (send and receive), or the session wasn't refreshed |
| CUST session won't come up | `local-as 64999` missing |
| ISP sees `100 64999 300` | `no-prepend` missing |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Advanced BGP (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** ISP and CUST final, no ISP/CUST links in OSPF, no static routes, Loopback0 sessions except R2–R3

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: R4 only receives what it keeps | `neighbor 10.255.0.2 capability orf prefix-list send` | R4 AF | R2 filters with R4's own list | Outbound prefix list on R2 (forbidden) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut the ISP–R3 link | R4 switches to the R1 path at once (PIC); BFD drops the session within a second |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
