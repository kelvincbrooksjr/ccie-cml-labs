# Cisco IOS-XE Multicast Command Selection Guide, Part 2

> **Study companion for "Multicast Part 2: Auto-RP, MBGP, MSDP, Scoping (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested, with real multicast traffic, on IOL-XE 26.02.1 in CML.

Part 1's two questions still apply: **does every router know the right RP for this group**, and **does every RPF check point at a PIM interface**? Part 2 adds a third: **what is allowed to cross the domain border**: Auto-RP, SAs, joins or data?

## 1. Where commands go

```ios
ip multicast-routing                                   ! global, every router
ip pim autorp listener                                 ! global: Auto-RP groups over sparse-mode interfaces
ip pim send-rp-announce Loopback0 scope 16 group-list <acl>   ! candidate RP (interface must already run PIM)
ip pim send-rp-discovery Loopback0 scope 16            ! mapping agent
ip pim rp-announce-filter rp-list <acl> group-list <acl>      ! on the mapping agent
ip pim rp-address <rp> <acl>                           ! static RP
ip pim accept-register list <ext-acl>                  ! on the RP
ip pim spt-threshold infinity group-list <acl>         ! on the last-hop router (DR)
ip msdp peer <addr> connect-source Loopback0 remote-as <asn>
ip msdp sa-filter out <peer> list <ext-acl>
!
interface Ethernet0/x
 ip pim sparse-mode
 ip pim dr-priority <n>
 ip multicast boundary <std-acl> [filter-autorp]
 ip igmp access-group <std-acl>
 ip igmp static-group <group>
!
router bgp <asn>
 address-family ipv4 multicast
  network <prefix> mask <mask>
  neighbor <peer> activate
```

| Global | Interface | BGP | Show |
| --- | --- | --- | --- |
| `ip pim autorp listener` | `ip pim dr-priority` | `address-family ipv4 multicast` | `show ip pim rp mapping`, `show ip pim autorp` |
| `ip pim send-rp-announce` / `send-rp-discovery` | `ip multicast boundary` | `network ... mask ...` | `show ip rpf <addr>`, `show ip bgp ipv4 multicast` |
| `ip pim rp-announce-filter` | `ip igmp access-group` | `neighbor ... activate` | `show ip msdp summary`, `show ip msdp sa-cache` |
| `ip pim accept-register` | `ip igmp static-group` | | `show ip multicast interface <if>` |
| `ip pim spt-threshold infinity group-list` | | | `show ip igmp groups`, `show ip pim interface` |
| `ip msdp peer`, `ip msdp sa-filter` | | | `show ip mroute <group>` |

### Placement traps

- **`ip pim rp-announce-filter` only restricts the RPs its `rp-list` matches.** An announcement from an RP that no `rp-list` matches is still accepted. A single filter that permits R2 therefore does **not** block R1. Give the rogue RP its own filter with a group list that denies everything:
  ```ios
  ip access-list standard ROGUE-RP
   permit 10.255.0.1
  ip access-list standard NO-GROUPS
   deny any
  ip pim rp-announce-filter rp-list ROGUE-RP group-list NO-GROUPS
  ```
  After changing the filter, run `clear ip pim rp-mapping` on the mapping agent, otherwise the old entry stays until it expires.
- **`ip pim send-rp-announce <if>` is rejected unless the interface already runs PIM.** The error is `Must first configure PIM mode on the interface`. It's also rejected while multicast routing is off.
- **Auto-RP in sparse mode needs `ip pim autorp listener`.** Without it, 224.0.1.39 and 224.0.1.40 have no RP and are never flooded, so non-RP routers learn nothing. Sparse-dense mode would also work, but this lab forbids it.
- **Auto-RP crosses a border as soon as the far side passes RPF for the mapping agent.** Here, that happens the moment MBGP carries R3's Loopback0. A dynamic Auto-RP mapping then **beats** R4's static RP for the same range, and domain B starts using R2. Block 224.0.1.39 and 224.0.1.40 in the border boundary ACL.
- **`ip multicast boundary` stops data and joins, not MSDP SAs.** With only the boundary, R4 still caches the 239.192 SA and prunes the data. The task needs `ip msdp sa-filter` on R2 as well.
- **MBGP `network` statements need the prefix in the unicast RIB,** exactly as unicast BGP does. Here, OSPF provides them on R3.
- **IGMP filters, the DR priority and static groups go on the LAN interface,** not globally. `ip igmp static-group` forwards without making the router a member; `ip igmp join-group` makes the router itself answer pings.
- **`spt-threshold` only matters on the last-hop DR.** That's why the DR task and the shared-tree task depend on each other: if R5 wins the DR election, R5 switches to the source tree, whatever R6 is configured with.

## 2. Command selection

### Auto-RP

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| Auto-RP without dense mode | `ip pim autorp listener` | global, every Auto-RP router | Floods 224.0.1.39/40 in dense mode only |
| Candidate RP for a range | `ip pim send-rp-announce Loopback0 scope 16 group-list <acl>` | global | The scope is a TTL. The interface needs PIM first |
| Mapping agent | `ip pim send-rp-discovery Loopback0 scope 16` | global | Elects the highest RP IP for each range. Longest match wins between ranges |
| Allow only certain RPs or ranges | `ip pim rp-announce-filter rp-list <a> group-list <b>` | global, mapping agent | Unmatched RPs are still accepted: add a deny-all filter for the rogue |

### Between domains

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| Multicast RPF differs from unicast | `address-family ipv4 multicast` + `network` + `neighbor activate` | BGP | `show ip rpf` shows `RPF type: multicast (bgp ...)` |
| Exchange sources between RPs | `ip msdp peer <lo0> connect-source Loopback0 remote-as <asn>` | global, both RPs | A single MSDP peer passes the peer-RPF check |
| Don't advertise certain sources or groups | `ip msdp sa-filter out <peer> list <ext-acl>` | global | Extended ACL: source, then group |
| Stop a group range at an interface | `ip multicast boundary <std-acl>` | interface | Standard ACL of groups: deny the scope, permit the rest |
| Stop Auto-RP at a border | boundary ACL denying 224.0.1.39 and 224.0.1.40 | interface | Or `filter-autorp` to strip only the denied ranges from the messages |

### Receiver LAN and RP protection

| Requirement | Command | Mode | Note |
| --- | --- | --- | --- |
| Choose the DR | `ip pim dr-priority <n>` | LAN interface | Highest priority, then highest IP. The default is 1 |
| Limit which groups hosts join | `ip igmp access-group <std-acl>` | LAN interface, every router on the LAN | Reports for denied groups are ignored |
| Forward with no IGMP host | `ip igmp static-group <g>` | LAN interface, DR | Shows as reporter 0.0.0.0, `stopped` |
| Never leave the shared tree | `ip pim spt-threshold infinity group-list <acl>` | global, last-hop routers | No `group-list` means every group |
| Only accept certain sources at the RP | `ip pim accept-register list <ext-acl>` | global, RP | The RP sends a register-stop and creates no SA |

## 3. Common designs

### Why MBGP and not a static mroute

R4 learns domain A from both eBGP peers, and local preference 200 sends unicast via R2, where PIM can't run. A static mroute would fix RPF, but it's forbidden here and doesn't scale between domains. The `ipv4 multicast` address family gives R4 a second, multicast-only table in which domain A's prefixes point at 10.0.34.3. `show ip rpf 10.1.1.1` on R4 then shows `Ethernet0/1` and `RPF type: multicast (bgp 65002)`, while `show ip route 10.1.1.0` still shows 10.0.24.2. When distances are equal, IOS prefers the MBGP route for RPF.

### How a source in A reaches RCV

1. R1 registers 10.1.1.1 with R2, the Auto-RP RP for 239.0.0.0/8.
2. R2 sends R4 an MSDP SA. R4 has one MSDP peer, so the SA passes peer-RPF.
3. R4, the RP for domain B, already has a `(*,G)` from R6's join. It joins `(10.1.1.1, G)` toward the source using the MBGP RPF, out Et0/1 to R3.
4. Traffic flows R1 → R3 → R4 → R6 → LAN. R6 then switches to the source tree, unless the group is in the `spt-threshold infinity` range.

### What the rogue candidate RP breaks

Unfiltered, R1 announces 239.1.0.0/16. That's more specific than R2's 239.0.0.0/8, so every domain A router maps 239.1.1.1 to R1. R1 isn't an MSDP peer, so domain B never hears about the source, and RCV gets nothing for 239.1.1.1. One missing filter fails the rogue-RP task, the MSDP task and every check that depends on 239.1.1.1.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Which RP serves this group, and who told me? | `show ip pim rp mapping`, `show ip pim rp-hash <group>` |
| Is Auto-RP working in sparse mode? | `show ip pim autorp`: must say "AutoRP groups over sparse mode interface is enabled" |
| Which table does RPF use? | `show ip rpf <addr>`: check `RPF type` |
| What is in MBGP? | `show ip bgp ipv4 multicast` |
| MSDP peers and SAs | `show ip msdp summary`, `show ip msdp peer <addr>`, `show ip msdp sa-cache` |
| Is a boundary applied? | `show ip multicast interface <if>`: shows `Multicast boundary: <acl>` |
| Who is the DR, and with what priority? | `show ip pim interface <if>`: the `DR Prior` and `DR` columns |
| Static versus learned IGMP | `show ip igmp groups`: static entries show `stopped` and reporter 0.0.0.0 |
| Shared tree only? | `show ip mroute <group>` on the last hop: `(*,G)` only, no `T` flag |
| Test | `ping <group> source Loopback1 repeat 5` from R1 (duplicate replies are normal: IOS sends a copy out of each PIM interface) |

| Symptom | Check first |
| --- | --- |
| R1 maps 239.1.0.0/16 to itself | The mapping agent still accepts R1: `rp-announce-filter` for R1 with a deny-all group list, then `clear ip pim rp-mapping` |
| Domain A routers have no mappings at all | `ip pim autorp listener` missing, or PIM missing on the announce/discovery interface |
| R4 shows Auto-RP entries for 239.0.0.0/8 | Auto-RP crossing the border: deny 224.0.1.39/40 in the boundary ACL |
| `show ip rpf 10.1.1.1` on R4 says unicast, Et0/0 | MBGP missing, the prefix not advertised, or the neighbor not activated in the multicast AF |
| SA cache empty on R4 | MSDP down (connect-source, remote-as), the source registered with the wrong RP (rogue), or register rejected |
| RCV gets 239.192.1.1 | `sa-filter` missing on R2 and the boundary missing at the border |
| R5 holds `(S,G)` for 239.50.1.1 | R5 is the DR: the DR priority is missing on R6 |
| R6 answers pings to 239.60.1.1 | `join-group` used instead of `static-group` |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Multicast Part 2: Auto-RP, MBGP, MSDP, Scoping (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** sparse mode only, no PIM on R2–R4, no static mroutes or routes, R1's legacy Auto-RP untouched, unicast BGP unchanged

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: multicast RPF via R3 | `address-family ipv4 multicast` on R3 and R4 | BGP | A separate RPF table; unicast untouched | `ip mroute` (forbidden), local-pref change (breaks unicast rule) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: remove R1's deny-all announce filter | 239.1.0.0/16 maps to R1; RCV loses 239.1.1.1 |  |
|  |  |  |
