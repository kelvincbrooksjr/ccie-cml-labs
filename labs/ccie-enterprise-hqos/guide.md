# Cisco IOS-XE Hierarchical QoS Command Selection Guide

> **Study companion for "Hierarchical QoS (CCIE Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested, with traffic, on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. MQC is always the same three steps: **classify** (`class-map`), **act** (`policy-map`), **attach** (`service-policy` on an interface, in a direction).

## 1. Where commands go

```ios
ip access-list standard ACL-VOICE
 permit 10.10.10.0 0.0.0.255
class-map match-all SRC-VOICE              ! ingress: classify by source
 match access-group name ACL-VOICE
class-map match-all VOICE                  ! egress: classify by DSCP
 match dscp ef
!
policy-map MARK-IN
 class SRC-VOICE
  set dscp ef
 class class-default
  set dscp default                         ! untrusted: overwrite everything else
!
policy-map WAN-CHILD
 class VOICE
  priority percent 20                      ! LLQ with an implicit policer
 class VIDEO
  bandwidth remaining percent 40
 class class-default
  bandwidth remaining percent 55
  fair-queue
  random-detect dscp-based
!
policy-map WAN-PARENT
 class class-default
  shape average 10000000
  service-policy WAN-CHILD                 ! nesting = hierarchy
!
interface Ethernet0/1
 service-policy input MARK-IN
interface Ethernet0/0
 service-policy output WAN-PARENT
```

| `class-map` | `policy-map` → `class` | Interface |
| --- | --- | --- |
| `match access-group name <acl>` | `set dscp <value>` | `service-policy input <pm>` |
| `match dscp <value>` | `priority percent <n>` / `priority <kbps>` | `service-policy output <pm>` |
| `match-all` vs `match-any` | `bandwidth remaining percent <n>` | |
| | `shape average <bps>` + `service-policy <child>` | |
| | `police cir <bps> pir <bps>` + actions | |
| | `fair-queue`, `random-detect dscp-based` | |

### Placement traps

- **Queuing can't go directly on a subinterface.** IOL-XE rejects it with `CBWFQ : Not supported on subinterfaces`. Put a parent shaper on the subinterface and nest the queuing policy under it.
- **`priority percent` in a child is a percentage of the parent's shaped rate,** not the interface speed. 20% under a 10 Mb/s shaper is 2 Mb/s; `show policy-map interface` prints `Priority: 20% (2000 kbps)`.
- **A priority class is policed only when there's congestion,** unless you add an explicit `police`. Here the parent shaper creates that congestion, so LLQ's implicit policer limits voice.
- **You can't mix `bandwidth percent` and `bandwidth remaining percent` in the same policy.** Pick one model. With LLQ, `bandwidth remaining` shares out what the priority queue leaves.
- **Re-entering a `police` line in its multi-line form may not change the actions.** Remove it with `no police ...` and enter it again, or use the single-line form.

## 2. Command selection

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Hosts are untrusted | `set dscp` in every class, including `class-default` | ingress policy | Without the `class-default` rule, host markings leak through |
| Classify by subnet | `match access-group name <acl>` | class-map | |
| Strict priority, capped | `priority percent <n>` (or `priority <kbps>`) | child policy | Implicit policer at that rate |
| Share what's left | `bandwidth remaining percent <n>` | child policy | Percentages of the leftover, not the link |
| Fairness and early drop | `fair-queue` + `random-detect dscp-based` | class-default | `show policy-map` lists a `dscp` table for WRED |
| Sub-rate link (contract < port speed) | `shape average <bps>` in a parent + nested child | parent policy | Without the shaper, the child never sees congestion |
| Two-rate, three-color policer | `police cir <c> pir <p> conform-action ... exceed-action ... violate-action ...` | policy | `set-dscp-transmit cs1` re-marks and sends |
| Rate-limit a subinterface | `shape average <bps>` (class-default) | subinterface output | Policing works too, but drops instead of buffering |

## 3. Common designs

### Why hierarchical

A 100 Mb/s port with a 10 Mb/s contract never congests on its own, so a queuing policy on it does nothing. The provider then drops the excess at random. The parent shaper creates the congestion point on CE1 at 10 Mb/s, where the child policy decides what is sent first and what is dropped.

### Three-color policing

`cir` is the committed rate and `pir` the peak. Traffic under the CIR conforms, traffic between CIR and PIR exceeds, and traffic above the PIR violates. The provider in this lab keeps the conforming traffic, re-marks the exceeding traffic to CS1 so it's dropped first downstream, and drops the violating traffic.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Is the policy attached, and in which direction? | `show policy-map interface <if> [input \| output]` |
| Are packets being marked? | `Packets marked` lines under `QoS Set` |
| What rate does LLQ get? | `Priority: <n>% (<kbps> kbps)` in the output policy |
| Is the shaper there? | `shape (average) cir <bps>` and `Service-policy : <child>` |
| Policer counters | `conformed / exceeded / violated` lines |
| What the policy says (not what it does) | `show policy-map <name>`, `show class-map` |
| Generate test traffic | `ping <dst> source <loopback> tos <value> repeat <n>` (tos 184 = EF) |

| Symptom | Check first |
| --- | --- |
| Host-marked EF shows up in the voice queue | `class-default` in `MARK-IN` doesn't `set dscp default` |
| Queuing policy rejected on a subinterface | Needs a parent shaper |
| LLQ shows the wrong kbps | Percent is taken from the shaped rate, so check the parent |
| No counters at all | Policy on the wrong interface or direction |
| `bandwidth` rejected | Mixed `bandwidth percent` and `bandwidth remaining` |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Hierarchical QoS (CCIE Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** given policy names, MQC only, DSCP matching except in `MARK-IN`, don't configure SRC or DST

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: LLQ on the CORP subinterface | `shape average 20000000` + `service-policy CORP-CHILD` | CE2 parent policy | Queuing needs a parent on subinterfaces | Child directly on Et0/1.10 (rejected) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: ping from Lo1 with tos 184 | Counted in CE1 class-default, not VOICE |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
