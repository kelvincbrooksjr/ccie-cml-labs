# Cisco IOS-XE LISP Command Selection Guide

> **Study companion for "LISP Sites, VNs and PxTR (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested, with traffic, on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. LISP separates **who you are** (the EID, your LAN prefix) from **where you are** (the RLOC, a loopback in the underlay). The map-server stores EID-to-RLOC registrations, and ITRs ask the map-resolver for them.

## 1. Where commands go

```ios
router lisp
 locator-set RLOCS                          ! xTR: which RLOCs, with priority/weight
  IPv4-interface Loopback0 priority 1 weight 100
  IPv4-interface Loopback1 priority 2 weight 100
 locator-table default                      ! RLOCs live in the global table
 service ipv4                               ! roles, shared by every instance
  itr map-resolver 10.255.0.100
  etr map-server 10.255.0.100 key SITE1-KEY
  itr
  etr
 instance-id 101                            ! one per virtual network
  service ipv4
   eid-table vrf CORP
   database-mapping 172.16.1.0/24 locator-set RLOCS
   use-petr 10.255.0.3                      ! per instance: only CORP goes to the internet
!
router lisp                                 ! map-server / map-resolver
 service ipv4
  map-server
  map-resolver
 site SITE1
  authentication-key SITE1-KEY
  eid-record instance-id 101 172.16.1.0/24
!
router lisp                                 ! proxy xTR
 service ipv4
  itr map-resolver 10.255.0.100
  proxy-etr
  proxy-itr 10.255.0.3
 instance-id 101
  service ipv4
   eid-table vrf CORP
   map-cache 172.16.0.0/16 map-request
   route-export destinations-summary        ! puts 172.16.0.0/16 in the RIB as a LISP route
```

| `router lisp` | `service ipv4` | `instance-id` → `service ipv4` | `site` |
| --- | --- | --- | --- |
| `locator-set <name>` | `itr`, `etr` | `eid-table vrf <v>` | `authentication-key` |
| `locator-table default` | `itr map-resolver <ip>` | `database-mapping <eid> locator-set <ls>` | `eid-record instance-id <iid> <prefix> [accept-more-specifics]` |
| | `etr map-server <ip> key <k>` | `use-petr <ip>` | |
| | `map-server`, `map-resolver` | `map-cache <prefix> map-request` | |
| | `proxy-etr`, `proxy-itr <rloc>` | `route-export destinations-summary` | |

### Placement traps

- **BGP in a VRF needs an RD on the VRF, even without MPLS.** Without one, `address-family ipv4 vrf CORP` is rejected, and the `neighbor` lines you type next land in the *global* address family. Check `show running-config | section router bgp` after you configure it.
- **`use-petr` under `service ipv4` at the top applies to every instance.** Put it under the instance's own `service ipv4` to keep GUEST off the internet.
- **An `eid-record` without `accept-more-specifics` only accepts that exact prefix.** That's what the task asks for: a site can't register something more specific or different.
- **The key must match on both sides, per site.** A wrong key is silent on the xTR; `show lisp site` on the map-server just shows the prefix as not registered.
- **EIDs never go into the IGP.** The underlay only carries RLOCs. If an EID shows up in OSPF, the LISP path is bypassed.

## 2. Command selection

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Be the mapping database | `map-server` + `map-resolver` | MS/MR `service ipv4` | Both, on one box here |
| Allow a site's prefixes | `site <n>` → `authentication-key`, `eid-record instance-id <iid> <prefix>` | MS/MR | One record per instance and prefix |
| Encapsulate and decapsulate | `itr` + `etr` | xTR `service ipv4` | |
| Register | `etr map-server <ms> key <k>` | xTR `service ipv4` | Key matches the site |
| Resolve | `itr map-resolver <mr>` | xTR, PxTR `service ipv4` | |
| One VN per VRF | `instance-id <iid>` → `eid-table vrf <v>` | `router lisp` | Same IID on every xTR in the VN |
| Primary/backup RLOC | different `priority` (lower wins) | `locator-set` | Weight only matters between equal priorities |
| Load-share RLOCs | same `priority`, split `weight` | `locator-set` | 50/50 here |
| Non-LISP destinations | `use-petr <pxtr-rloc>` | xTR instance `service ipv4` | Per instance, so you can leave one VN out |
| Attract non-LISP traffic | `proxy-itr <rloc>` + `map-cache <eid-summary> map-request` | PxTR | |
| Receive LISP for non-LISP | `proxy-etr` | PxTR | |
| Advertise the EID summary | `route-export destinations-summary` + `redistribute lisp` in BGP | PxTR | Only the summary is exported |

## 3. Common designs

### How a packet finds its way

XTR1 receives a packet for 172.16.2.1 in VRF CORP. It has no map-cache entry, so it sends a map-request to the map-resolver, which forwards it to the ETR that registered 172.16.2.0/24 (XTR2). XTR2 replies with its RLOCs and their priorities and weights. XTR1 caches that and encapsulates to the best RLOC. For 198.51.100.1, the map-server has no registration, so XTR1 gets a negative reply and, because of `use-petr`, encapsulates to the PxTR instead.

### Priority vs weight

The ITR uses the lowest priority among the RLOCs that are up. Weight splits traffic between RLOCs that share that lowest priority. XTR1's 1/100 and 2/100 make Lo1 a pure backup. XTR2's 1/50 and 1/50 share the load equally.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Who registered what? | `show lisp site` (deprecated but works), `show lisp instance-id <iid> ipv4 server` |
| What does an ITR know? | `show lisp instance-id <iid> ipv4 map-cache [<prefix>]` (locators, priority/weight) |
| What does an ETR register? | `show lisp instance-id <iid> ipv4 database` |
| Is the map-server reachable? | `show lisp instance-id <iid> ipv4 map-server`, ping the RLOC |
| Force a new lookup | `clear lisp instance-id <iid> map-cache` |
| PxTR route export | `show ip route vrf CORP lisp` on the PxTR (172.16.0.0/16 via LISP0.101) |
| End-to-end | `ping vrf CORP <eid> source Loopback10` |

| Symptom | Check first |
| --- | --- |
| Prefix not registered | Key mismatch, wrong instance ID, or `eid-record` doesn't match exactly |
| Map-cache entry is negative for a remote site | The remote ETR didn't register (see above) |
| First pings fail, then work | Normal: the first packets trigger the map-request |
| GUEST reaches the internet | `use-petr` configured globally instead of per instance |
| NL has no route to the EIDs | `route-export` missing, or BGP isn't in the VRF (no RD) |
| NL learns /24s instead of the /16 | Redistributing the map-cache entries instead of exporting only the summary |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** LISP Sites, VNs and PxTR (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no EIDs in OSPF or the global table, no static routes, no tunnels, NL configuration final

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: GUEST has no internet | `use-petr 10.255.0.3` under instance 101 only | xTR instance `service ipv4` | Scopes the PETR to CORP | `use-petr` under the global `service ipv4` |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut XTR1 Lo0 | XTR2 switches to XTR1's Lo1 (priority 2) after the RLOC goes down |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
