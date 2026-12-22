# Cisco IOS/IOS-XE DMVPN with BGP Command Selection Guide

> **Study companion for "DMVPN Phase 3 with BGP (CCNP Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. For BGP command placement in general, see the BGP guide in `labs/ccie-enterprise-bgp-policy/guide.md`.

Start with the requirement, pick the command, then place it in the correct mode. In this lab the overlay already exists: the work is iBGP over the tunnel, with the hub as a route reflector, plus the NHRP commands for Phase 3.

## 1. Where commands go

Ask one question: **is this about the overlay link, or about BGP?** Overlay link: `interface Tunnel0`. BGP sessions: `router bgp`. Routes and policy: the address family.

```ios
! 1. TUNNEL INTERFACE: Phase 3
interface Tunnel0
 ip nhrp redirect            ! hub
!ip nhrp shortcut            ! spokes
!
! 2. ROUTER BGP: sessions
router bgp 65001
 bgp router-id 172.16.0.1
 bgp listen range 172.16.0.0/24 peer-group SPOKES
 neighbor SPOKES peer-group
 neighbor SPOKES remote-as 65001
 neighbor SPOKES timers 10 30
 !
 ! 3. ADDRESS FAMILY: routes and RR role
 address-family ipv4
  neighbor SPOKES route-reflector-client
  network 192.168.1.0
  aggregate-address 192.168.0.0 255.255.0.0 summary-only
```

| `interface Tunnel0` | `router bgp` | `address-family ipv4` |
| --- | --- | --- |
| `ip nhrp redirect` (hub) | `bgp router-id` | `network` |
| `ip nhrp shortcut` (spokes) | `bgp listen range ... peer-group` | `aggregate-address ... summary-only` |
|  | `neighbor <pg> peer-group`, `remote-as` | `neighbor ... activate` |
|  | `neighbor ... timers <keepalive> <hold>` | `neighbor ... route-reflector-client` |
|  | `neighbor ... update-source` |  |

### Placement traps

- **`bgp listen range` needs a peer group,** and the peer group needs `remote-as`. The hub only listens; spokes must initiate.
- **The listen range must cover the spokes' source address,** which is their Tunnel0 IP here.
- **`route-reflector-client` belongs in the address family.** IOS accepts it under `router bgp` for IPv4 unicast, but the address family is where it lives.
- **Timers can be set per neighbor or peer group.** Setting them on the hub's peer group is enough: BGP uses the lower hold time of the two peers.
- **Phase 3 is an NHRP feature.** Nothing about it goes under `router bgp`.

## 2. Command selection

### Sessions

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Spokes peer without hub changes | `bgp listen range <net> peer-group <pg>` | BGP (hub) | Range covers the spokes' source IP |
| Hub reflects between spokes | `neighbor <pg> route-reflector-client` | AF (hub) | No spoke-to-spoke sessions needed |
| Spoke peers with the hub | `neighbor 172.16.0.1 remote-as 65001` | BGP (spoke) |  |
| Detect dead peer within 30 s | `neighbor <pg> timers 10 30` | BGP (hub) | Negotiated: the lower hold time wins |
| Router ID = Tunnel0 | `bgp router-id <ip>` | BGP |  |

### Routes

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Spoke advertises its LAN | `network 192.168.x.0` | AF | Needs an exact RIB match (/24 here) |
| Hub advertises only a summary | `aggregate-address 192.168.0.0 255.255.0.0 summary-only` | AF (hub) | Needs a component in the BGP table |
| Hub keeps the spokes' /24s | Nothing extra | | `summary-only` suppresses advertisement, not installation |
| Hub's own LAN must not go out as a /24 | Same `summary-only` | AF (hub) | Covers locally originated components too |

### Phase 3

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Hub tells spokes a better path exists | `ip nhrp redirect` | INT (hub) |  |
| Spoke installs the shortcut | `ip nhrp shortcut` | INT (spokes) | The shortcut route shows as `H` or `%` next-hop override |

### Next hop on the overlay

Reflected iBGP routes keep their original next hop. On DMVPN, the spoke's next hop is its Tunnel0 address, which the other spoke resolves over NHRP. With a summary-only design, spokes only see the hub's aggregate (next hop: the hub), and Phase 3 builds the direct path.

## 3. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Which spokes have dynamic sessions? | `show ip bgp summary` (hub, `*` marks dynamic neighbors) |
| What does a spoke learn? | `show ip bgp` on BR1 |
| Is the aggregate suppressing components? | `show ip bgp` on HQ (`s` = suppressed) |
| Which timers were negotiated? | `show ip bgp neighbors <ip> \| include hold` |
| Did Phase 3 build a shortcut? | `show ip route nhrp`, `show dmvpn` |

| Symptom | Check first |
| --- | --- |
| No dynamic sessions on the hub | Listen range, `remote-as` on the peer group, spokes pointing at 172.16.0.1 |
| Spoke still gets other spokes' /24s | `summary-only` missing |
| Aggregate missing | No component route in the hub's BGP table |
| All traffic stays through the hub | `redirect` or `shortcut` missing |
| Hold time shows 180 | Timers not applied; reset the session |

## 4. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** DMVPN Phase 3 with BGP (CCNP Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no redistribution into BGP, no static routes, timers on HQ only, Phase 3 changes on Tunnel0 only

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: future spokes need no hub change | `bgp listen range` | BGP | Dynamic neighbors | One `neighbor` statement per spoke |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut BR2's Tunnel0 | HQ drops the session within 30 s |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
