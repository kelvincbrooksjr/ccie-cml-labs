# Cisco IOS-XE VXLAN BGP EVPN (Cat8000v) Command Selection Guide

> **Study companion for "VXLAN BGP EVPN on Cat8000v (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested, with host traffic, on Cat8000v 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. On a router platform like Cat8000v, a layer-2 VXLAN segment is four pieces tied together by numbers: an **EVPN instance** (control plane), a **bridge domain** (the layer-2 switch inside the router), a **service instance** on the host port, and a **VNI on the NVE interface** (the VXLAN tunnel endpoint).

## 1. Where commands go

```ios
license boot level network-advantage addon dna-advantage   ! then write memory + reload
!
l2vpn evpn
 replication-type ingress                    ! BUM traffic by head-end replication
 router-id Loopback0
!
l2vpn evpn instance 30 vlan-based
 encapsulation vxlan
 rd 10.255.0.1:3000                          ! optional: manual RD/RT
 route-target export 65000:30
 route-target import 65000:30
!
interface GigabitEthernet4
 service instance 30 ethernet
  encapsulation untagged                     ! hosts send untagged frames
  exit                                       ! leave the service instance (see traps)
 exit
!
bridge-domain 30
 member evpn-instance 30 vni 10030
 member GigabitEthernet4 service-instance 30
!
interface nve1
 source-interface Loopback0
 host-reachability protocol bgp
 member vni 10030 ingress-replication
!
router bgp 65000
 no bgp default ipv4-unicast
 neighbor 10.255.0.2 remote-as 65000
 neighbor 10.255.0.2 update-source Loopback0
 address-family l2vpn evpn
  neighbor 10.255.0.2 activate
  neighbor 10.255.0.2 send-community both
```

| Global | `bridge-domain` | `interface nve1` | Host interface |
| --- | --- | --- | --- |
| `license boot level ...` | `member evpn-instance <evi> vni <vni>` | `source-interface Loopback0` | `service instance <n> ethernet` |
| `l2vpn evpn` → `replication-type`, `router-id` | `member <if> service-instance <n>` | `host-reachability protocol bgp` | `encapsulation untagged \| dot1q <v>` |
| `l2vpn evpn instance <evi> vlan-based` → `encapsulation vxlan`, `rd`, `route-target` | `member vni <vni>` (static VXLAN only) | `member vni <vni> ingress-replication [<peer>]` | |

### Placement traps

- **No license, no VXLAN.** Without `network-advantage`, `member vni` is rejected as invalid input. The license level only changes after `write memory` and a reload.
- **Static VXLAN and BGP EVPN can't share one NVE.** With a static VNI configured, `host-reachability protocol bgp` fails with `Can not configure bgp as L2DP VNI exists this NVE interface`.
- **With EVPN, the bridge domain uses `member evpn-instance <evi> vni <vni>`,** not `member vni <vni>` (that's the static form).
- **Static ingress replication lists peers in a sub-mode:** `member vni 10010` then `ingress-replication 10.255.0.2`. With BGP, `member vni <vni> ingress-replication` takes no peer address: EVPN route type 3 supplies it.
- **Leave the service instance before typing `bridge-domain <n>`.** Inside a service instance, `bridge-domain` is also a valid (old-model) command, so the global block lands in the wrong place and `member evpn-instance` fails. IOS-XE then answers `% New configuration model is being used`. Type `exit` twice, and attach ports with `member <if> service-instance <n>` under the global bridge domain.
- **The automatic RD is `<router-id>:<evi>`.** A manual RD is only visible as `(cfg)` in `show l2vpn evpn evi <n> detail`.
- **EVPN routes need extended communities** (the route targets), so `send-community both` (or `extended`) is required.
- **IOL-XE isn't an option for this.** It has `interface nve` but rejects `member vni`.

## 2. Command selection

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Unlock VXLAN | `license boot level network-advantage addon dna-advantage` | global | `write memory` + reload |
| EVPN-only BGP session | `no bgp default ipv4-unicast` + `address-family l2vpn evpn` | BGP | Loopback0 peering, `update-source` |
| Head-end replication | `replication-type ingress` | `l2vpn evpn` | No underlay multicast needed |
| A segment | `l2vpn evpn instance <evi> vlan-based` + `encapsulation vxlan` | global | One per layer-2 segment |
| Manual RD/RT | `rd <ip>:<n>`, `route-target export/import <asn>:<n>` | EVPN instance | Must match between leaves for the RT |
| Attach a host port | `service instance <n> ethernet` + `encapsulation untagged` | interface | Then add it to the bridge domain |
| Tie EVI and VNI | `member evpn-instance <evi> vni <vni>` | bridge-domain | |
| VTEP | `interface nve1` + `source-interface Loopback0` + `host-reachability protocol bgp` | interface | Source must be reachable in the underlay |
| Add a VNI to the VTEP | `member vni <vni> ingress-replication` | nve1 | |

## 3. Common designs

### What each EVPN route type does here

| Route type | Name | Carries | Seen as |
| --- | --- | --- | --- |
| 2 | MAC/IP advertisement | A host's MAC (and IP), and the VTEP behind it | `[2][<rd>][0][48][<mac>]...` |
| 3 | Inclusive multicast (IMET) | "I'm a VTEP for this VNI; send me BUM traffic" | `[3][<rd>][0][32][<vtep>]` |

Type 3 builds the ingress-replication flood list, so ARP between hosts works before any MAC is known. Type 2 then lets each leaf forward known unicast straight to the right VTEP, without flooding.

### Flood-and-learn vs EVPN

Static VXLAN (`member vni` with a peer list) learns remote MACs from data traffic, like a switch. EVPN learns them from BGP, so MAC tables are known before traffic flows. That's why EVPN scales to many VTEPs and supports features like ARP suppression and multi-homing.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| License level | `show version \| include License Level` |
| EVPN session | `show bgp l2vpn evpn summary` |
| EVPN routes | `show bgp l2vpn evpn` (route types 2 and 3, RDs) |
| VTEP peers per VNI | `show nve peers` (`L2CP` = control plane learned) |
| VNIs on the NVE | `show nve vni` |
| Bridge domain members and MACs | `show bridge-domain <n>` |
| MACs learned through EVPN | `show l2vpn evpn mac` |
| EVPN instance settings | `show l2vpn evpn evi <n> detail` |
| End-to-end | `ping -c 3 <host>` from a host |

| Symptom | Check first |
| --- | --- |
| `member vni` is invalid input | License level not network-advantage (write + reload) |
| `host-reachability protocol bgp` rejected | A static VNI is still on nve1 |
| EVPN session up but no routes | `send-community both` missing, or EVPN instance not tied to a bridge domain |
| No NVE peers | No type 3 routes: check the EVI/VNI mapping and RTs on both leaves |
| Hosts can't ping | Host port not in the bridge domain, or wrong `encapsulation` |
| Segment 30 routes not imported | RT mismatch between leaves |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** VXLAN BGP EVPN on Cat8000v (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** don't configure SPINE or hosts, Loopback0 VTEPs, ingress replication only, no routing between segments

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: BUM traffic without multicast | `replication-type ingress` + `member vni <vni> ingress-replication` | `l2vpn evpn`, nve1 | Underlay has no multicast | `member vni <vni> mcast-group` |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: change LEAF2's EVI 30 RT | Segment 30 breaks; segment 20 still works |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
