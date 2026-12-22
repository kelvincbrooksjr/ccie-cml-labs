# Cisco IOS/IOS-XE BGP Command Selection Guide

> **Study companion for "BGP Policy (CCIE EI)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study.

Start with the requirement, pick the command, then place it in the correct mode. Define policy objects globally, build the session under `router bgp`, and apply policy under the address family.

## 1. Where commands go

Ask one question: **could this setting differ between IPv4 and IPv6 on the same neighbor?** If no, it belongs under `router bgp`. If yes, it belongs under `address-family`.

```ios
! 1. GLOBAL CONFIG: objects that policy refers to
ip bgp-community new-format
ip prefix-list OUR-NETS seq 10 permit 10.100.0.0/22
route-map TO-ISP permit 10
 match ip address prefix-list OUR-NETS
!
router bgp 65001
 ! 2. ROUTER BGP: process and session
 bgp router-id 10.255.0.2
 no bgp default ipv4-unicast
 neighbor 100.64.25.5 remote-as 100
 neighbor 100.64.25.5 password <key>
 !
 address-family ipv4
  ! 3. ADDRESS FAMILY: routes and policy
  neighbor 100.64.25.5 activate
  neighbor 100.64.25.5 route-map TO-ISP out
 exit-address-family
```

| Global config | `router bgp` | `address-family` |
| --- | --- | --- |
| `ip prefix-list` | `bgp router-id`, `bgp cluster-id` | `network`, `aggregate-address`, `redistribute` |
| `ip as-path access-list` | `bgp listen range`, `bgp listen limit` | `neighbor activate` |
| `ip community-list` | `bgp default local-preference` | `route-map`, `prefix-list`, `filter-list` |
| `route-map` | `bgp always-compare-med`, `bgp bestpath` | `weight`, `send-community` |
| `ip bgp-community new-format` | `remote-as`, `local-as`, `peer-group` | `next-hop-self`, `route-reflector-client` |
|  | `update-source`, `password`, `timers` | `default-originate`, `unsuppress-map`, `advertise-map` |
|  | `ebgp-multihop`, `ttl-security`, `disable-connected-check` | `allowas-in`, `as-override`, `remove-private-as` |
|  | `fall-over bfd`, `shutdown`, `description` | `maximum-prefix`, `soft-reconfiguration inbound` |
|  |  | `maximum-paths`, `distance bgp`, `bgp dampening` |

### Placement traps

- **`route-reflector-client` is AF; `bgp cluster-id` is not.** Client status can vary by family; the cluster ID identifies the router.
- **`maximum-prefix` is AF.** It can tear down the session, but it counts routes per family.
- **`maximum-paths` is AF; `bgp bestpath as-path multipath-relax` is under `router bgp`.** Load sharing across different neighbor ASes needs both.
- **`remote-as` does not activate a neighbor when `no bgp default ipv4-unicast` is set.** Add `activate` under the address family.
- **BFD spans two places.** `fall-over bfd` goes under `router bgp`; `bfd interval` goes on the interface.
- **VRFs change the rule.** Under `address-family ipv4 vrf <name>`, session commands such as `remote-as` and `password` also go in the address family.
- **IOS accepts many IPv4 unicast policy commands directly under `router bgp`.** Use the address family anyway; the shortcut covers IPv4 unicast only.

Unsure during a lab? Enter `neighbor <ip> ?` in both modes; the help output shows which one accepts the command.

## 2. Command selection

Find the situation, then read across. **BGP** means under `router bgp`; **AF** means under `address-family ipv4`; **RM** means a `set` inside a route-map, which is then applied to a neighbor in AF.

### Sessions

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| iBGP must survive a link failure | `update-source Loopback0` | BGP | Both loopbacks must be in the IGP |
| eBGP between loopbacks, directly connected | `disable-connected-check` + `update-source` | BGP | Each side needs a route to the other loopback |
| eBGP peer is multiple hops away | `ebgp-multihop <n>` | BGP | Cannot combine with `ttl-security` |
| Block remote spoofed eBGP packets | `ttl-security hops <n>` | BGP | Configure both sides; eBGP only |
| Many iBGP peers share one policy | `peer-group` + `bgp listen range` | BGP | The listening side never initiates |
| Avoid an iBGP full mesh | `route-reflector-client` | AF | Configure on the RR only |
| Detect failure faster than the hold timer | `fall-over bfd` | BGP | Interface also needs `bfd interval` |
| Limit damage from a route leak | `maximum-prefix <n>` | AF | Exceeding the limit drops the session |

### Outbound traffic: which exit do we use?

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| One router prefers an exit | `weight` | AF or RM | Local to that router |
| The whole AS prefers an exit | `set local-preference` | RM, in | Higher wins; carried across iBGP |
| Load-share across equal paths | `maximum-paths [ibgp] <n>` | AF | Different neighbor ASes also need `multipath-relax` |
| Prefer the IGP path over the same eBGP route | `network <prefix> mask <mask> backdoor` | AF | Raises that route’s AD to 200 locally |

### Inbound traffic: how do others reach us?

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Force a prefix through one ISP | Advertise a more specific route there | AF | Longest match wins; strongest option |
| Ask an ISP to change its preference | `set community <isp-value>` | RM, out | ISP must support it; needs `send-community` |
| Make a path less attractive | `set as-path prepend` | RM, out | Remote local preference overrides it |
| Two links to the same neighbor AS | `set metric` (MED) | RM, out | Not compared across different ASes by default |

### Advertisement control

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Permit or deny by prefix | `prefix-list` | AF | Implicit deny at the end |
| Permit or deny by AS path | `filter-list` | AF | `^$` outbound prevents transit |
| Match several criteria or set attributes | `route-map` | AF | Implicit deny at the end |
| Advertise only a summary | `aggregate-address ... summary-only` | AF | Needs a component route in the BGP table |
| Leak one component to one neighbor | `unsuppress-map` | AF | Outbound filters must also permit it |
| Advertise only if another prefix is present or missing | `advertise-map` + `exist-map` or `non-exist-map` | AF | Tracks the BGP table |
| Send a default to one neighbor | `default-originate` | AF | Does not require a local default |
| Send a default only while a prefix exists | `default-originate route-map` | AF | Matches the prefix, not who sent it |
| Advertise an existing default to all peers | `network 0.0.0.0` | AF | Requires 0.0.0.0/0 in the RIB |
| Keep a route inside the receiving AS | `set community no-export` | RM | Needs `send-community` |
| Stop the receiver advertising it to anyone | `set community no-advertise` | RM | Needs `send-community` |
| Hide private ASNs | `remove-private-as` | AF | Apply toward eBGP peers |

### AS path and next hop

| Situation | Command | Mode | Configure on |
| --- | --- | --- | --- |
| Same AS at two sites; you control the customer | `allowas-in` | AF | Customer edge at both sites |
| Same AS at two sites; you control the provider | `as-override` | AF | Provider edge |
| Migrate ASNs without changing the peer | `local-as` | BGP | Migrating router |
| iBGP peer cannot resolve an eBGP next hop | `next-hop-self` | AF | ASBR |
| RR must change the next hop on reflected routes | `next-hop-self all` | AF | RR; this puts it in the data path |

### Commonly confused pairs

- **`weight` vs. local preference:** one router vs. the whole AS.
- **Local preference vs. MED:** where we exit vs. a hint about where they enter.
- **`unsuppress-map` vs. `advertise-map`:** leak a suppressed component vs. advertise on a condition.
- **`allowas-in` vs. `as-override`:** relax the receiver’s loop check vs. rewrite the path before sending.
- **`routes` vs. `received-routes`:** after inbound policy vs. before it.

## 3. Session templates

The examples use one reference topology.

| Device | Role | Example values |
| --- | --- | --- |
| R1 | Route reflector, AS 65001 | Loopback0 10.255.0.1 |
| R2 | ASBR to ISP A | Loopback0 10.255.0.2; ISP A is 100.64.25.5, AS 100 |
| R3 | ASBR to ISP B | ISP B is AS 200 |
| R4 | Originating spoke | /24s within 10.100.0.0/22 |
| R8, R9 | Customer sites sharing an AS | AS 65100 |

### Route reflector with dynamic neighbors

```ios
router bgp 65001
 bgp router-id 10.255.0.1
 bgp log-neighbor-changes
 no bgp default ipv4-unicast
 bgp listen range 10.255.0.0/24 peer-group SPOKES
 bgp listen limit 20
 neighbor SPOKES peer-group
 neighbor SPOKES remote-as 65001
 neighbor SPOKES update-source Loopback0
 neighbor SPOKES password <key>
 !
 address-family ipv4
  neighbor SPOKES activate
  neighbor SPOKES route-reflector-client
  neighbor SPOKES send-community
 exit-address-family
```

- The listen range must cover the clients’ `update-source` addresses.
- Clients must use the same password and must initiate the session.
- Plain `next-hop-self` on the RR does not change reflected iBGP routes.

### Route reflector client or ASBR

```ios
router bgp 65001
 bgp router-id interface Loopback0
 bgp log-neighbor-changes
 no bgp default ipv4-unicast
 neighbor 10.255.0.1 remote-as 65001
 neighbor 10.255.0.1 update-source Loopback0
 neighbor 10.255.0.1 password <key>
 !
 address-family ipv4
  neighbor 10.255.0.1 activate
  neighbor 10.255.0.1 next-hop-self
  neighbor 10.255.0.1 send-community
 exit-address-family
```

- `next-hop-self` is the usual fix for an unreachable eBGP next hop. Advertising the ISP link into the IGP as passive also works.
- `send-community` sends standard communities; use `both` to include extended communities.

### eBGP hardening

```ios
router bgp 65001
 neighbor 100.64.25.5 remote-as 100
 neighbor 100.64.25.5 password <key>
 neighbor 100.64.25.5 ttl-security hops 1
 !
 address-family ipv4
  neighbor 100.64.25.5 activate
  neighbor 100.64.25.5 maximum-prefix 20 80 restart 5
 exit-address-family
```

- **`password`:** enables TCP MD5. A mismatch prevents the session from establishing.
- **`ttl-security hops 1`:** sends TTL 255 and accepts 254 or higher. [Both routers need it](https://www.cisco.com/c/en/us/td/docs/ios/12_2sx/feature/guide/fsxebtsh.html); a directly connected peer without it sends TTL 1.
- **`maximum-prefix 20 80 restart 5`:** warns at 80%, drops the session above 20 prefixes, and retries after 5 minutes. An unresolved leak causes repeated flaps; `warning-only` logs without dropping.

### Same AS at two sites

Choose one side.

```ios
! Customer edge, both sites, under address-family ipv4
neighbor <provider-ip> allowas-in 1
!
! Provider edge, under the customer's address family
neighbor <customer-ip> as-override
```

Omitting the `allowas-in` number defaults to 3. `as-override` works in VRF address families; [global table support arrived in newer IOS releases](https://community.cisco.com/t5/networking-documents/understanding-bgp-as-override-feature/m-p/3780038), so test it on the lab image.

## 4. Policy building blocks

These objects are created in global config and do nothing until a neighbor references them.

### Prefix-lists

```ios
! Exactly this prefix
ip prefix-list ONLY-AGG seq 10 permit 10.100.0.0/22
!
! The /22 and anything inside it, down to /24
ip prefix-list UP-TO-24 seq 10 permit 10.100.0.0/22 le 24
!
! Only the /24s inside the /22
ip prefix-list ONLY-24S seq 10 permit 10.100.0.0/22 ge 24 le 24
!
! Default route only
ip prefix-list DEFAULT-ONLY seq 10 permit 0.0.0.0/0
!
! Any prefix
ip prefix-list ANY seq 10 permit 0.0.0.0/0 le 32
```

### AS path regex

| Regex | Matches |
| --- | --- |
| `^$` | Routes originated in the local AS |
| `^200_` | Routes learned directly from AS 200 |
| `_200$` | Routes originated by AS 200 |
| `_200_` | AS 200 anywhere in the path |
| `^200$` | Routes learned from AS 200 with no other AS in the path |
| `.*` | Everything |

```ios
ip as-path access-list 20 permit _200$
```

### Route-maps

- Different `match` types in one sequence are ANDed; multiple values on one `match` line are ORed.
- A sequence with no `match` matches everything.
- Unmatched routes are denied. Add an empty final `permit` to pass them unchanged.
- `set community` replaces existing communities; add `additive` to keep them.

```ios
! Inbound: prefer ISP B for routes AS 200 originates
route-map FROM-ISPB-IN permit 10
 match as-path 20
 set local-preference 300
route-map FROM-ISPB-IN permit 20
!
! Outbound: send only the aggregate, tagged for ISP B
route-map TO-ISPB-OUT permit 10
 match ip address prefix-list ONLY-AGG
 set community 200:80
!
! Tag a route to stay inside the receiving AS
route-map SET-NO-EXPORT permit 10
 set community no-export
!
router bgp 65001
 address-family ipv4
  neighbor <ispb-ip> route-map FROM-ISPB-IN in
  neighbor <ispb-ip> route-map TO-ISPB-OUT out
  neighbor <ispb-ip> send-community
 exit-address-family
```

## 5. Common designs

### Conditional default route

R2 sends R1 a default only while the tracked prefix exists.

```ios
ip prefix-list TRACK-ISPA seq 10 permit 172.16.100.0/24
route-map COND-DEFAULT permit 10
 match ip address prefix-list TRACK-ISPA
!
router bgp 65001
 address-family ipv4
  neighbor 10.255.0.1 default-originate route-map COND-DEFAULT
 exit-address-family
```

- Track a prefix only ISP A can supply. If ISP B also provides it, the default can stay up after ISP A fails.
- R2 can advertise a default without having one. Confirm R2 can forward unknown destinations; otherwise traffic drops or loops.

### Aggregate with one leaked /24

ISP A receives the /22 plus 10.100.3.0/24, so inbound traffic for that /24 prefers ISP A.

```ios
ip prefix-list LEAK-3 seq 10 permit 10.100.3.0/24
route-map UNSUPPRESS-ISPA permit 10
 match ip address prefix-list LEAK-3
!
ip prefix-list TO-ISPA seq 10 permit 10.100.0.0/22
ip prefix-list TO-ISPA seq 20 permit 10.100.3.0/24
!
router bgp 65001
 address-family ipv4
  aggregate-address 10.100.0.0 255.255.252.0 summary-only
  neighbor 100.64.25.5 unsuppress-map UNSUPPRESS-ISPA
  neighbor 100.64.25.5 prefix-list TO-ISPA out
 exit-address-family
```

- Aggregate on the ASBRs, not the originating spoke, so internal routers keep the individual /24s.
- The /22 withdraws when every component disappears.
- The ASBR installs a Null0 route for the /22, so traffic to a missing /24 is dropped there.

### No transit

Apply an outbound filter on **every** eBGP edge. One unfiltered edge can make the AS a transit path.

| Method | Stops transit | Stops internal prefix leaks |
| --- | --- | --- |
| `filter-list` with `^$` | Yes | No |
| `prefix-list` with your own block | Yes, for all other prefixes | Yes |
| `route-map` matching both | Yes | Yes |

## 6. Best-path order

A path needs a reachable next hop before it is compared. The first difference decides.

1. Highest weight
2. Highest local preference
3. Locally originated
4. Shortest AS path
5. Lowest origin: IGP, then EGP, then incomplete
6. Lowest MED, compared within the same neighbor AS by default
7. eBGP over iBGP
8. Lowest IGP metric to the next hop
9. Oldest path, when both are eBGP
10. Lowest router ID, or originator ID for reflected routes
11. Shortest cluster list
12. Lowest neighbor address

Multipath eligibility is evaluated after step 8.

## 7. Verification and troubleshooting

### What to run

| Question | Command |
| --- | --- |
| Is the session up? | `show ip bgp summary` |
| Which paths exist, and which is best? | `show ip bgp` |
| Why did this path win? | `show ip bgp <prefix>` |
| Why is the best path not in the RIB? | `show ip bgp rib-failure` |
| Which prefixes am I sending? | `show ip bgp neighbors <ip> advertised-routes` |
| What did I accept? | `show ip bgp neighbors <ip> routes` |
| What arrived before my inbound policy? | `show ip bgp neighbors <ip> received-routes` |
| Who belongs to this peer group? | `show ip bgp peer-group <name>` |
| Are TTL and prefix limits active? | `show ip bgp neighbors <ip>` |

- `received-routes` requires `soft-reconfiguration inbound`, which stores a second copy of routes in memory.
- `advertised-routes` [may not show attribute changes made by outbound policy](https://community.cisco.com/t5/routing/how-to-see-that-as-prepends-are-going-out-to-an-external/td-p/945384). Check prepends, MED, communities, and next hop on the receiver.
- A conditional default appears as `Originating default network 0.0.0.0` above the `advertised-routes` table, not as a row.

### Apply policy without dropping the session

```ios
clear ip bgp <ip> soft in
clear ip bgp <ip> soft out
```

### Symptom to cause

| Symptom | Check first |
| --- | --- |
| Session stuck in Idle or Active | Reachability, `remote-as`, `update-source`, password, TTL, listen range |
| Session never starts | `activate` missing with `no bgp default ipv4-unicast` |
| Session shows `Idle (PfxCt)` | `maximum-prefix` exceeded |
| Route in BGP, not in the RIB | Next hop reachable; path is best; lower-AD route present |
| Community missing on a neighbor | `send-community` on every router along the path |
| Route missing after applying policy | Implicit deny in the prefix-list or route-map |
| Policy change has no effect | Soft clear not run, or wrong direction |
| Route rejected with own AS in the path | `allowas-in` or `as-override` |
| Aggregate missing | No component route in the BGP table |

## 8. Per-lab companion

Copy this section into each lab. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** number and title

**Objective:** required end state, in one sentence

**Constraints:** what is prohibited

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: whole AS exits via ISP A | `set local-preference 200` | RM, in | Carried across iBGP | `weight`; local to one router |
|  |  |  |  |  |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut the ISP A session | R2 withdraws the default from R1 |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
