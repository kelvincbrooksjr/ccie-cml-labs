# Cisco IOS-XE LISP Fabric, MPLS L3VPN and QoS Command Selection Guide

> **Study companion for "Campus Fabric, MPLS WAN and QoS (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. This lab crosses four configuration worlds: IS-IS, LISP, BGP/MPLS and MQC. Each has its own placement rules.

## 1. Where commands go

### LISP

Ask one question: **is this about the router's LISP role, or about one virtual network?** Router role: `service ipv4` at the top of `router lisp`. One VN: `instance-id <iid>` → `service ipv4`.

```ios
router lisp
 locator-set RLOC                          ! which RLOC this router uses
  IPv4-interface Loopback0 priority 1 weight 100
 locator-table default                     ! underlay VRF for RLOCs
 service ipv4                              ! ROLE: shared by every instance
  itr map-resolver 10.0.0.1
  etr map-server 10.0.0.1 key <key>
  itr
  etr
  use-petr 10.0.0.2
 instance-id 4097                          ! ONE VN
  service ipv4
   eid-table vrf CORP
   database-mapping 10.10.10.0/24 locator-set RLOC
```

| `router lisp` | `service ipv4` (role) | `instance-id` → `service ipv4` (per VN) |
| --- | --- | --- |
| `locator-set` | `map-server`, `map-resolver` (CP) | `eid-table vrf <name>` |
| `locator-table default` | `itr`, `etr` (edges) | `database-mapping <eid> locator-set <ls>` (edges) |
| `site <name>` (CP) → `authentication-key`, `eid-record` | `itr map-resolver`, `etr map-server ... key` | `map-cache <eid-space> map-request` (border) |
|  | `use-petr <border-rloc>` (edges) | `route-export destinations-summary` (border) |
|  | `proxy-etr`, `proxy-itr <rloc>` (border) |  |

### BGP with VRFs, MPLS and QoS

| Global config | `router bgp` | `address-family` |
| --- | --- | --- |
| `vrf definition` → `rd`, `route-target` | `bgp router-id`, `no bgp default ipv4-unicast` | `address-family vpnv4`: `activate`, `send-community extended` |
| `class-map`, `policy-map` | `neighbor <pe> remote-as`, `update-source` | `address-family ipv4 vrf <v>`: `neighbor remote-as`, `activate`, `redistribute lisp`, `network` |
| `key chain` (IS-IS) |  |  |

Interface: `ip router isis`, `isis network point-to-point`, `isis authentication`, `mpls ip`, `service-policy input|output`.

### Placement traps

- **Per-VRF BGP needs an RD on that VRF,** even for VRF-lite with no MPLS. Without it, `address-family ipv4 vrf` is rejected and the neighbor lands in the global table.
- **VRF sessions are configured inside the VRF address family,** including `remote-as`.
- **The edge's PETR is a role command** (`use-petr` under the top `service ipv4`), not per instance.
- **The CP needs no VRFs.** Its `site` matches EIDs by instance ID.
- **IS-IS passive loopbacks:** `passive-interface Loopback0` under `router isis` both advertises the loopback and stops hellos. Adding `ip router isis` on the loopback as well can remove the passive setting.

## 2. Command selection

### Underlay (IS-IS)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Area 49.0001, system ID from the loopback | `net 49.0001.<sysid>.00` | ISIS | 10.0.0.11 → 0100.0000.0011 |
| Level 2 only | `is-type level-2-only` | ISIS | Interfaces still show `level-1-2` circuit type; that's fine |
| Wide metrics | `metric-style wide` | ISIS |  |
| No DIS election | `isis network point-to-point` | INT | Both ends |
| Advertise a loopback without hellos | `passive-interface Loopback0` | ISIS |  |
| HMAC-MD5 on hellos | `isis authentication mode md5` + `isis authentication key-chain <kc>` | INT | Key chain defined globally |

### Fabric (LISP)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Map-server and map-resolver | `map-server`, `map-resolver` | role (CP) |  |
| Accept any subnet of a VN's EID space | `eid-record instance-id <iid> <prefix> accept-more-specifics` | site (CP) | One record per VN |
| Site key | `authentication-key <key>` | site (CP) | Must match the edges' `etr map-server ... key` |
| Edge registers its subnets | `etr`, `etr map-server <cp> key <k>`, `database-mapping` | role + instance | RLOC from the locator set |
| Edge resolves destinations | `itr`, `itr map-resolver <cp>` | role |  |
| Non-fabric destinations go to the border | `use-petr <border-rloc>` | role (edge) |  |
| Border decapsulates traffic leaving the fabric | `proxy-etr` | role (border) |  |
| Border encapsulates traffic entering the fabric | `proxy-itr <rloc>` + `map-cache <eid-space> map-request` | role + instance | The map-cache tells the PITR which destinations are EIDs |
| EID summary in the border's RIB | `route-export destinations-summary` | instance (border) | Without it, the summary is only in CEF |

### Handoff and leaking

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Advertise the EID summary to the fusion | `redistribute lisp` | AF ipv4 vrf (border) | Needs the route-export above; static routes are banned |
| Originate the shared-services subnet into BGP | `network 10.99.99.0 mask 255.255.255.0` | AF ipv4 vrf SHARED (fusion) | `redistribute connected` also works and is allowed (it isn't redistribution *between* VRFs), but it leaks any interface added to SHARED later |
| Shared services visible in both VNs | `route-target import <shared-rt>` in each VN | vrf definition (fusion) | Local import works with no VPNv4 neighbors |
| Shared services reach both VNs | `route-target import <corp-rt>` and `<guest-rt>` in SHARED | vrf definition (fusion) |  |
| VNs stay isolated | Never import one VN's RT into the other | | Imported routes keep their original RTs, so they aren't re-exported |

### MPLS L3VPN

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| VPNv4 between PE loopbacks | `neighbor <pe> remote-as`, `update-source Loopback0`, `activate` in `address-family vpnv4` | BGP | `send-community extended` carries RTs |
| No IPv4 unicast between the PEs | `no bgp default ipv4-unicast` | BGP | Otherwise the session is also activated for IPv4 |
| VRF RD and RT | `rd 100:1`, `route-target export/import 100:1` | vrf definition | RT, not RD, decides import |
| PE–CE eBGP | `neighbor <ce> remote-as <as>` + `activate` | AF ipv4 vrf | |

### QoS

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Re-mark everything a port receives | `class class-default` → `set dscp cs1` | policy-map, `service-policy input` | Mark at the first device: the edge's access port |
| Shape, then queue inside it | Parent `shape average <bps>` + `service-policy <child>` | policy-map | Queuing only works under a shaper on sub-rate links |
| Strict priority with a cap | `priority <kbps>` | child class | Policed at congestion |
| Share of the **remaining** bandwidth | `bandwidth remaining percent <n>` | child class | `bandwidth percent` is a share of the total |
| Flow-based fairness for the rest | `fair-queue` | class-default |  |
| Set EXP on label imposition | `set mpls experimental imposition <n>` | policy-map, PE ingress (`input`) | Default copies IP precedence: CS7 → EXP 7 |
| All other traffic → EXP 0 | `class class-default` → `set mpls experimental imposition 0` | policy-map |  |

## 3. Common designs

### How traffic leaves and enters the fabric

1. An edge looks up the destination with the map-resolver.
2. A non-EID destination gets a negative reply, and the edge encapsulates to its PETR (the border).
3. The border decapsulates and routes in the VRF matching the instance ID.
4. Return traffic hits the border's EID summary (`map-cache ... map-request`), so the border, acting as PITR, asks the map-resolver which edge owns the host and encapsulates to it.

The first packets to a new destination are lost while LISP resolves it. That's normal.

### Why the border needs route-export

`map-cache 10.10.0.0/16 map-request` installs the summary in CEF so the PITR works, but not in the routing table. BGP can only advertise what's in the routing table. `route-export destinations-summary` adds a `l` (LISP) route for the summary, and `redistribute lisp` sends it to the fusion router.

### DSCP across the domains

LISP copies the inner DSCP to the outer header, so the fusion router's classes see the edge's markings. On PE1, the input policy maps DSCP to EXP as the label is imposed. The P router sees only labels, so it classifies on `mpls experimental topmost`.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| IS-IS adjacencies and level | `show isis neighbors` |
| IS-IS authentication and network type | `show running-config interface <if>`, `show clns interface <if>` |
| What has registered with the CP? | `show lisp instance-id <iid> ipv4 server` |
| What does an edge register? | `show lisp instance-id <iid> ipv4 database` |
| Edge or border role, MR/MS, PETR | `show lisp instance-id <iid> ipv4` |
| What has an ITR resolved? | `show lisp instance-id <iid> ipv4 map-cache` |
| Is the EID summary in the border's RIB? | `show ip route vrf <v> <prefix>` (look for `lisp`) |
| What does the fusion learn and leak? | `show ip route vrf <v> bgp` |
| VPNv4 sessions and prefixes | `show bgp vpnv4 unicast all summary` |
| QoS counters per class | `show policy-map interface <if> input\|output` |
| EXP as seen by the provider | `show policy-map interface Ethernet0/0 input` on P |

| Symptom | Check first |
| --- | --- |
| Edge subnet not registered | `etr`, map-server key, `database-mapping` in the right instance |
| Fabric hosts can't reach SRV or the branch | `use-petr` on the edge, `proxy-etr` on the border |
| Outside can't reach fabric hosts | `proxy-itr` and the `map-cache ... map-request` on the border |
| Fusion has no EID summary | `route-export destinations-summary`, `redistribute lisp`, VRF RD |
| EID summary gone after a reload | IOL quirk: `clear ip route vrf <v> *` |
| GUEST sees CORP prefixes | An RT imported into the wrong VRF |
| PEs also have an IPv4 session | `no bgp default ipv4-unicast` missing |
| CS7 arrives at P as EXP 7 | No `class-default` imposition 0 on PE1 |
| Priority class counter stays at 0 | Traffic isn't marked EF, or the policy is on the wrong interface or direction |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Campus Fabric, MPLS WAN and QoS (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no static routes, IS-IS only in the underlay, don't configure P or the hosts, route targets only for leaking

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: border advertises the EID summary | `route-export destinations-summary` + `redistribute lisp` | LISP instance + BGP AF | The prefix must come from LISP | Static Null0 + `network`; banned, and drops traffic |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut BN's Et0/3 | Fabric hosts lose SRV and the branch; CORP↔CORP inside the fabric still works |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
