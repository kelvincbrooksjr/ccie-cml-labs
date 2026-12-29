# Cisco IOS-XE IPv4 Multicast Command Selection Guide

> **Study companion for "IPv4 Multicast: PIM, RP Design, SSM, Bidir (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested, with real multicast traffic, on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. Multicast troubleshooting always comes back to two questions: **does every router know the RP for this group**, and **does every RPF check point at a PIM interface**?

## 1. Where commands go

```ios
ip multicast-routing                          ! global, every router
ip pim ssm default                            ! 232.0.0.0/8 is SSM
ip pim bidir-enable                           ! on by default in recent IOS-XE; harmless to set
ip pim rp-address 10.255.255.1 GRP-ANYCAST    ! static RP for an ACL's groups
ip pim rp-address 10.255.0.2 GRP-BIDIR bidir  ! static bidir RP
ip pim bsr-candidate Loopback0 0 200          ! hash-mask 0, priority 200
ip pim rp-candidate Loopback0 group-list GRP-BSR-2
ip msdp peer 10.255.0.3 connect-source Loopback0
ip msdp originator-id Loopback0
ip mroute 10.0.0.0 255.0.0.0 10.0.24.2        ! static RPF route, multicast only
!
interface Ethernet0/0
 ip pim sparse-mode                           ! per interface
interface Loopback1
 ip igmp version 3                            ! needed for source-specific joins
 ip igmp join-group 232.1.1.1 source 10.1.1.1
```

| Global                                              | Interface                             | Show                                                    |
| --------------------------------------------------- | ------------------------------------- | ------------------------------------------------------- |
| `ip multicast-routing`                              | `ip pim sparse-mode`                  | `show ip pim interface`, `show ip pim neighbor`         |
| `ip pim rp-address <rp> [<acl>] [bidir] [override]` | `ip igmp version 3`                   | `show ip pim rp mapping`, `show ip pim rp-hash <group>` |
| `ip pim bsr-candidate <if> <hash-mask> <priority>`  | `ip igmp join-group <g> [source <s>]` | `show ip pim bsr-router`                                |
| `ip pim rp-candidate <if> group-list <acl> [bidir]` | `ip pim bsr-border`                   | `show ip mroute <group>`                                |
| `ip pim ssm default \| range <acl>`                 | `ip multicast boundary <acl>`         | `show ip rpf <source>`                                  |
| `ip msdp peer`, `ip msdp originator-id`             |                                       | `show ip msdp summary`, `show ip msdp sa-cache`         |
| `ip mroute <prefix> <mask> <next-hop>`              |                                       | `show ip pim interface df`                              |

### Placement traps

- **Group lists are standard ACLs that match group addresses.** `ip pim rp-address`, `ip pim rp-candidate ... group-list`, `ip pim ssm range` and `ip multicast boundary` all take a standard ACL whose permit lines are group ranges, for example `permit 239.10.0.0 0.0.255.255`. An extended ACL, or one written with source addresses in mind, doesn't give the mapping you intended. Check the result with `show ip pim rp mapping`.
- **An ACL named `BIDIR` breaks `ip pim rp-address ... BIDIR bidir`.** The parser reads it as the `bidir` keyword and returns `% Ambiguous command`. Name it something like `GRP-BIDIR`.
- **`ip pim bsr-candidate <if> <hash> <priority>`: the first number is the hash-mask length, not the priority.** `ip pim bsr-candidate Loopback0 200` doesn't set priority 200 (the hash mask is 0–32). Higher priority wins, and highest IP breaks a tie.
- **An `ip pim rp-candidate` without a `group-list` advertises 224.0.0.0/4.** That would make R2 or R3 the RP for every group, including your anycast and bidir ranges.
- **Dynamic mappings (BSR, Auto-RP) beat static ones for the same group, unless the static uses `override`.** In this lab the BSR ranges and static ranges don't overlap, so no `override` is needed.
- **The SSM join needs IGMPv3 on the interface.** With the default IGMPv2 the source-specific join doesn't work.
- **The MSDP originator-id matters with anycast RP.** Without it, SAs carry the shared anycast address as the RP, which the peer also owns, so you can't tell which RP originated a source and the peer may discard it.

## 2. Command selection

### PIM and RPF

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Enable multicast forwarding | `ip multicast-routing` | global | Without it, `ip pim` is accepted but nothing forwards |
| PIM on a link | `ip pim sparse-mode` | interface | Both ends, and the loopbacks used for RP/BSR/sources |
| Keep PIM off a link | leave `ip pim` off | interface | The RPF check still points there unless you fix RPF |
| Multicast must take a different path from unicast | `ip mroute <prefix> <mask> <next-hop>` | global | Distance 0 by default: it wins RPF over OSPF. Covers sources, RPs **and** the BSR |
| Alternative for multicast-only routing | MBGP `address-family ipv4 multicast` | BGP | Overkill when one static fixes it |

### RP discovery

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| BSR candidate with priority | `ip pim bsr-candidate Loopback0 0 <prio>` | global | Hash mask first, priority second |
| Candidate RP for a range | `ip pim rp-candidate Loopback0 group-list <acl>` | global | No group-list = all groups |
| Static RP for a range | `ip pim rp-address <rp> <acl>` | global | Needed on **every** router, including the RPs |
| Static bidir RP | `ip pim rp-address <rp> <acl> bidir` | global | ACL name must not be `BIDIR` |
| Anycast RP | same /32 on two loopbacks + MSDP between unique loopbacks | interface + global | Advertise the /32 into the IGP; peer on Lo0, not the anycast address |
| MSDP SA originator | `ip msdp originator-id Loopback0` | global | Otherwise the SA's RP field is the shared anycast address |

### SSM and bidir

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Enable SSM range 232/8 | `ip pim ssm default` | global | Every router, or a shared tree can form for 232/8 |
| Source-specific join | `ip igmp version 3` + `ip igmp join-group <g> source <s>` | interface | IGMPv3 first |
| Bidir range | `ip pim rp-address <rp> <acl> bidir` (or `rp-candidate ... bidir`) | global | Every router needs the same mapping, or forwarding loops / drops |

## 3. Common designs

### Why R4 needs a static mroute

PIM forwards only along the reverse path to the source (or the RP, or the BSR). The OSPF costs make R4 reach everything through R3, over the link that doesn't run PIM. So every RPF check fails: R4 drops BSR messages arriving from R2, sends no joins to R2, and drops data from R2. One `ip mroute 10.0.0.0 255.0.0.0 10.0.24.2` changes only the multicast RPF table. `show ip rpf <address>` then reports `RPF type: multicast (static)`, while `show ip route` still points at R3.

### Anycast RP with MSDP

R1 registers with the closest copy of 10.255.255.1, which is R3 (cost 10 vs 20). R5's joins go to R2, because R4's RPF to the anycast address uses the mroute toward R2. The traffic only arrives because R3 sends R2 an MSDP SA for (10.1.1.1, 239.10.10.10), and R2 then joins the source tree. `show ip msdp sa-cache` on R2 shows the SA with **RP 10.255.0.3**, which proves the originator-id is set.

The SA passes the MSDP peer-RPF check on R2 without `ip msdp rpf-peer`, a mesh group or a static mroute. The SA's originator, 10.255.0.3, is the MSDP peer that sent it, and R2 has only that one MSDP peer; either fact alone is enough for IOS to accept it. The peer-RPF check follows unicast routing to the originator, not PIM. (Unicast between the R2 and R3 loopbacks goes via R1, cost 30 against 110 via R4.) If R2 is missing the SA, look at the MSDP session and the originator-id, not at RPF.

### Bidirectional PIM

Bidir has no source trees and no registers. Traffic flows up to the RP and down the shared tree. Each link elects a designated forwarder (DF), the router with the best path to the RP. `show ip mroute` shows only `(*, G)` entries with flag `B`, and `show ip pim interface df` shows the DF per link.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Where does PIM run, and in which mode? | `show ip pim interface` (`v2/S` = sparse) |
| Who are my PIM neighbors? | `show ip pim neighbor` |
| Which RP serves this group, learned how? | `show ip pim rp mapping`, `show ip pim rp-hash <group>` |
| Who is the BSR? | `show ip pim bsr-router` |
| Which interface does RPF use? | `show ip rpf <address>` |
| Is traffic forwarded? | `show ip mroute <group>` (incoming interface, OIL, flags) |
| MSDP peers and SAs | `show ip msdp summary`, `show ip msdp sa-cache` |
| Bidir DF per link | `show ip pim interface df` |
| End-to-end test | `ping <group> source Loopback1 repeat 5` from R1 |

| Symptom | Check first |
| --- | --- |
| R4/R5 have no RP mappings from BSR | RPF to the BSR address fails: `show ip rpf 10.255.0.2` on R4 |
| `(*,G)` on R4 has `Incoming interface: Null` | RPF to the RP points at a non-PIM interface |
| Anycast group fails, BSR groups work | MSDP peer down, or SA filtered as self-originated: check originator-id |
| BSR picked R3 | Priority set as the hash mask by mistake, or not set on R2. On every router, `show ip pim bsr-router` must show `BSR address: 10.255.0.2` with your priority on the `BSR Priority:` line (for example `BSR Priority: 200, Hash mask length: 0`). A priority of 0 there means R2 won on address, not priority |
| SSM join accepted but no `(S,G)` | IGMP still v2 on the receiver interface |
| `(S,G)` for a bidir group | The router lacks the `bidir` mapping (every router needs it) |
| `% Ambiguous command` on rp-address | ACL named `BIDIR` |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** IPv4 Multicast: PIM, RP Design, SSM, Bidir (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** sparse mode only, no PIM on R3–R4, no OSPF cost changes, one static mroute on R4 only

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: multicast RPF via R2 | `ip mroute 10.0.0.0 255.0.0.0 10.0.24.2` | R4 global | Fixes RPF for sources, RPs and BSR at once | OSPF cost change (forbidden) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: remove the mroute on R4 | R5 loses BSR mappings; every ASM group fails |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
