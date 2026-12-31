# Cisco IOS-XE Multicast Command Selection Guide, Part 3

> **Study companion for "Multicast Part 3: BSR, Anycast, SSM, Auto-RP (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every behavior described here was tested, with real multicast traffic, on IOL-XE 26.02.1 in CML.

Three questions decide every multicast task: **does every router know the right RP for this group**, **does every RPF check point at a PIM interface**, and **what is allowed to cross this interface**? Part 3 adds a fourth, because two RP protocols run at once: **which protocol owns which range?**

## 1. Where commands go

```ios
ip multicast-routing                                   ! global, every router
ip pim ssm default                                     ! global, every router (232.0.0.0/8)
ip pim autorp listener                                 ! global: Auto-RP groups over sparse-mode interfaces
ip pim bsr-candidate Loopback0 <hash-mask> <priority>  ! candidate BSR
ip pim rp-candidate Loopback1 group-list <std-acl>     ! candidate RP, announced to the BSR
ip pim send-rp-announce Loopback0 scope 16 group-list <std-acl>   ! Auto-RP candidate RP
ip pim send-rp-discovery Loopback0 scope 16            ! Auto-RP mapping agent
ip pim rp-announce-filter rp-list <acl> group-list <acl>          ! on the mapping agent
ip msdp peer <lo0> connect-source Loopback0
ip msdp originator-id Loopback0
!
interface Ethernet0/x
 ip pim sparse-mode
 ip pim dr-priority <n>
 ip igmp version 3
 ip igmp access-group <std-acl>
 ip multicast boundary <std-acl>
```

### Placement traps

- **BSR priority has no default winner you want.** A candidate BSR with no priority advertises 0, and the highest IP breaks the tie. In this lab R6 (10.255.0.6) beats R1 until R1 sets a priority above 0.
- **The anycast RP is one address for two routers.** Put `rp-candidate` on Loopback1 (the shared address) on both RPs. Put MSDP on Loopback0 (the unique address). Swapping them breaks one or the other.
- **`originator-id` is not proven by traffic.** IOS accepted SAs naming the anycast address as their RP, and delivery still worked. Check `show ip msdp sa-cache` instead: each entry should show `RP 10.255.0.2` or `RP 10.255.0.3`, never `RP 10.255.0.100`.
- **Group lists are standard ACLs that match group ranges.** `permit 225.0.0.0 0.255.255.255`, not an extended ACL.
- **A boundary must not block the protocols it sits on.** A boundary ACL that denies 224.0.1.39 and 224.0.1.40 on the R3–R6 link stops R6's announcements reaching the mapping agent and the discovery messages reaching R6. Every router then loses 225.0.0.0/8, and the video group stops everywhere, not just at the legacy site.
- **`filter-autorp` is not needed here.** Its job is stripping denied ranges out of Auto-RP messages; the scoped range here (239.192.0.0/14) is never announced by Auto-RP. In one test layout, a mapping agent with `filter-autorp` on its own boundary interface stopped receiving a permitted announcement, so keep the plain boundary unless a task asks for it.
- **The IGMP filter must leave room for the other services.** A filter that only permits 239.0.0.0/8 also blocks 225.1.1.1 and the SSM join for 232.1.1.1. Deny the one range and permit the rest.

## 2. Command selection

### RP design

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| Elect a BSR | `ip pim bsr-candidate Loopback0 0 <priority>` | global | Highest priority, then highest IP |
| Candidate RP through BSR | `ip pim rp-candidate Loopback1 group-list <acl>` | global | Unicast to the elected BSR, which floods the RP set hop by hop |
| Anycast RP | Same `rp-candidate` address on two routers, plus MSDP between them | global | BSR shows one RP; OSPF picks the nearest copy |
| Share sources between anycast RPs | `ip msdp peer <other lo0> connect-source Loopback0` | global | One peer passes the peer-RPF check on its own |
| Name the real RP in SAs | `ip msdp originator-id Loopback0` | global | Without it, SAs carry the anycast address |

### Auto-RP next to BSR

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| Auto-RP without dense mode | `ip pim autorp listener` | global, every router | Floods 224.0.1.39/40 in dense mode only |
| Candidate RP | `ip pim send-rp-announce Loopback0 scope 16 group-list <acl>` | global | The interface needs PIM first |
| Mapping agent | `ip pim send-rp-discovery Loopback0 scope 16` | global | Longest match wins between ranges |
| Ignore a rogue candidate | `ip pim rp-announce-filter rp-list <rogue> group-list <deny-all>` | global, mapping agent | An RP no filter's rp-list matches is still accepted |

Both protocols coexist when their ranges don't overlap: 239.0.0.0/8 through BSR, 225.0.0.0/8 through Auto-RP. The rogue R5 announces 225.1.0.0/16, a more specific range, so without a filter it wins 225.1.1.1 by longest match. Traffic still flows, through R5 as the RP, which is why the grader checks the mappings and not just delivery.

### Services and the receiver LAN

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| SSM for 232.0.0.0/8 | `ip pim ssm default` | global, every router | Without it, an IGMPv3 (S,G) join builds a `(*, 232.1.1.1)` with RP 0.0.0.0 and nothing arrives |
| Accept (S,G) reports | `ip igmp version 3` | LAN interface, both routers | |
| Choose the DR | `ip pim dr-priority <n>` | LAN interface | Default 1. R4 wins on its higher address until R5 raises its priority |
| Limit joined groups | `ip igmp access-group <std-acl>` | LAN interface, both routers | A standard ACL filters IGMPv3 reports by group |
| Scope a range | `ip multicast boundary <std-acl>` | interface, both ends | Deny 239.192.0.0 0.3.255.255, permit 224.0.0.0 15.255.255.255 |

## 3. Common designs

### How the anycast RP works here

R1 has equal-cost paths to 10.255.0.100, so its register goes to R2 or R3. RCV's DR (R5) joins toward R3, and R4 would join toward R2. Whichever RP has the source sends an SA to the other, and the other joins the source tree.

### Why the scoped range needs both ends

The boundary on R3 Ethernet0/3 stops R3 forwarding 239.192.1.1 toward R6 and drops R6's join. The boundary on R6 Ethernet0/0 stops anything arriving the other way. Each end protects its own direction.

### A test that lies

An IOS ping to a group sends a copy out of every PIM interface on the sending router. A receiver directly attached to the source router can answer even through a boundary on that link. This lab keeps R6 two hops from the source so the ping test is honest.

## 4. Verification and troubleshooting

| Symptom | Check | Likely cause |
| --- | --- | --- |
| R6 is the BSR | `show ip pim bsr-router` on R1 | R1 has priority 0. `BSR Priority:` must show a value above 0 |
| 239/8 maps to the wrong RP or none | `show ip pim rp mapping` | `rp-candidate` on Loopback0 instead of Loopback1, or no BSR |
| SA shows `RP 10.255.0.100` | `show ip msdp sa-cache` | No `ip msdp originator-id Loopback0` |
| MSDP peer down | `show ip msdp summary` | The peer address and `connect-source` must match the other side |
| 225.1.0.0/16 maps to R5 | `show ip pim rp mapping` on R1 | No deny-all `rp-announce-filter` for R5 |
| No 225/8 mapping anywhere | `show ip pim autorp` on R1: RP Announce received count | No `autorp listener`, or a boundary blocking 224.0.1.39/40 |
| Nothing for 232.1.1.1 | `show ip mroute 232.1.1.1` on the DR | `(*, 232.1.1.1)` with RP 0.0.0.0 means SSM isn't on |
| R4 is the DR | `show ip pim interface Ethernet0/1 detail` | No `dr-priority` on R5 |
| 239.200.1.1 in `show ip igmp groups` | `show ip igmp interface Ethernet0/1` | No `Inbound IGMP access group` line on that router |
| R6 receives 239.192.1.1 | `show ip mroute 239.192.1.1` on R3 | Ethernet0/3 still in the outgoing list: boundary missing on R3 |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Multicast Part 3: BSR, Anycast, SSM, Auto-RP (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** sparse mode only, no static RPs or mroutes, R5's legacy Auto-RP and R6's candidate BSR untouched, rogue filter on the mapping agent only

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: R1 wins the BSR election | `ip pim bsr-candidate Loopback0 0 200` | global | Priority beats address | Remove R6's candidate (forbidden), `bsr-border` (R6 would never hear R1 and would elect itself) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: add `deny 224.0.1.39` and `deny 224.0.1.40` to the boundary ACL | 225/8 disappears from every router; 225.1.1.1 stops |  |
|  |  |  |
