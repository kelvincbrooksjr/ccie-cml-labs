# Cisco IOS/IOS-XE OSPF Command Selection Guide

> **Study companion for "OSPF Multi-Area (CCIE EI)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study.

Start with the requirement, pick the command, then place it in the correct mode. OSPF has three places to put things: the interface, `router ospf`, and global config for the policy objects (prefix-lists, route-maps, key chains).

## 1. Where commands go

Ask one question: **does this setting describe one link, or the whole router or area?** One link: the interface. Router or area: `router ospf`.

```ios
! 1. GLOBAL CONFIG: objects that OSPF refers to
key chain OSPF-KC
 key 1
  key-string <secret>
  cryptographic-algorithm hmac-sha-256
ip prefix-list AREA20-IN seq 10 permit 0.0.0.0/0 le 32
!
! 2. INTERFACE: per-link behaviour
interface Ethernet0/0
 ip ospf 1 area 0
 ip ospf priority 0
 ip ospf authentication key-chain OSPF-KC
!
! 3. ROUTER OSPF: router identity, area types, summaries, filters
router ospf 1
 router-id 10.255.0.3
 area 20 filter-list prefix AREA20-IN in
```

| Global config | Interface | `router ospf` |
| --- | --- | --- |
| `key chain` (HMAC-SHA) | `ip ospf <pid> area <a>` | `router-id` |
| `ip prefix-list` | `ip ospf network point-to-point` | `area <a> stub` / `nssa` `[no-summary]` |
| `route-map` | `ip ospf priority` | `area <a> range` (inter-area summary, ABR) |
|  | `ip ospf authentication key-chain` | `summary-address` (external summary, ASBR) |
|  | `ip ospf authentication message-digest` + `ip ospf message-digest-key` | `area <a> virtual-link` (+ its authentication) |
|  | `bandwidth`, `ip ospf cost` | `area <a> filter-list prefix ... in\|out` |
|  | `ip ospf hello-interval`, `dead-interval` | `redistribute`, `default-information originate` |
|  |  | `passive-interface`, `auto-cost reference-bandwidth` |

### Placement traps

- **DR priority is per interface.** `ip ospf priority` goes on the interface. IOS accepts a `priority` command under `router ospf`, but it doesn't set the DR priority, and the election ignores it.
- **The router ID doesn't change on its own.** After `router-id`, run `clear ip ospf process`. The DR election doesn't preempt either, so clear in the right order.
- **Stub flags go on every router in the area.** `area 10 nssa` must match on all of them; `no-summary` is only needed on the ABR.
- **`area range` is ABR-only, and `summary-address` is ASBR-only.** Using the wrong one does nothing and gives no error.
- **Virtual-link authentication is configured on the virtual link itself,** not on a physical interface, and must match at both ends.
- **Interface mode beats `network`.** `ip ospf <pid> area <a>` on the interface is precise; a `network` statement can quietly enable OSPF on interfaces you didn't intend.

## 2. Command selection

**INT** means interface mode; **OSPF** means under `router ospf`.

### Adjacencies and the DR

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Enable OSPF on one interface only | `ip ospf 1 area <a>` | INT | Replaces `network` statements |
| Advertise a subnet without forming neighbors | `passive-interface` | OSPF | It's still in OSPF and still advertised |
| Keep a subnet out of OSPF entirely | Don't enable OSPF on it | INT | Passive is **not** enough |
| No DR/BDR election on a two-router link | `ip ospf network point-to-point` | INT | Both ends must match, or the adjacency is stuck |
| Choose the DR | `ip ospf priority <n>` | INT | Highest wins; no preemption |
| Router may never be DR or BDR | `ip ospf priority 0` | INT | Holds even if every other router fails |

### Authentication

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| HMAC-SHA (RFC 5709) | `key chain` with `cryptographic-algorithm hmac-sha-256` + `ip ospf authentication key-chain <kc>` | Global + INT | MD5 doesn't meet a SHA requirement |
| MD5 on a link | `ip ospf authentication message-digest` + `ip ospf message-digest-key 1 md5 <key>` | INT | Key ID and key must match |
| MD5 on a virtual link | `area <a> virtual-link <rid> authentication message-digest` + `message-digest-key 1 md5 <key>` | OSPF | Both ends; it runs in area 0 |

### Path selection (without `ip ospf cost`)

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Make a link less preferred | Lower `bandwidth` on it | INT | Cost = reference bandwidth / bandwidth |
| Make a link more preferred | Raise `bandwidth` on the **other** path | INT | Changing the preferred link usually moves the wrong path |
| Change every cost at once | `auto-cost reference-bandwidth` | OSPF | Must match on every router |

Do the arithmetic before you type: write down both path costs, then check the result with `show ip route <prefix>`.

### Area types

| Requirement inside the area | Area type | Configure |
| --- | --- | --- |
| No externals, inter-area kept | Stub | `area <a> stub` on all routers |
| Only a default route | Totally stubby | `area <a> stub` everywhere, `no-summary` on the ABR |
| Needs a local ASBR, no other externals | NSSA | `area <a> nssa` on all routers |
| Local ASBR **and** only a default | Totally NSSA | `area <a> nssa` everywhere, `no-summary` on the ABR |

### Summaries and filters

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Summarize an area's prefixes toward other areas | `area <a> range <net> <mask>` | OSPF (ABR) | Install it on every ABR of that area |
| Summarize redistributed routes | `summary-address <net> <mask> [tag <n>]` | OSPF (ASBR) | Tag on the summary, not on the components |
| External metric grows with distance | `metric-type 1` on `redistribute` | OSPF | E2 (default) keeps a flat metric |
| Hide prefixes from an area | `area <a> filter-list prefix <pl> in` | OSPF (ABR) | Every ABR that injects them needs it |
| Hide prefixes from one router only | `distribute-list ... in` | OSPF | Hides from the RIB, not the LSDB |
| Redistribute only one connected subnet | `redistribute connected route-map <rm>` | OSPF | `match interface` is easiest |

### Loopbacks

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Advertise a loopback with its real mask | `ip ospf network point-to-point` | INT (loopback) | Default is a /32 host route |

### Reaching a disconnected area

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Area doesn't touch area 0 | `area <transit> virtual-link <remote RID>` | OSPF, both ends | Transit area can't be stub or NSSA |

## 3. Templates

### Interface-mode OSPF with a fixed router ID

```ios
interface Loopback0
 ip ospf 1 area 0
interface Ethernet0/0
 ip ospf 1 area 0
!
router ospf 1
 router-id 10.255.0.2
 passive-interface Loopback0
```

### HMAC-SHA on a LAN

```ios
key chain OSPF-KC
 key 1
  key-string <secret>
  cryptographic-algorithm hmac-sha-256
interface Ethernet0/0
 ip ospf authentication key-chain OSPF-KC
```

All routers on the segment need the same key chain. Watch the spelling: a typo matching on every router still forms adjacencies, but fails the task.

### Totally NSSA with a local ASBR

```ios
! ABR (R2)
router ospf 1
 area 10 nssa no-summary
 area 10 range 10.4.0.0 255.255.252.0
!
! Internal router and ASBR (R4)
route-map LOOPBACK10-ONLY permit 10
 match interface Loopback10
router ospf 1
 area 10 nssa
 redistribute connected route-map LOOPBACK10-ONLY
```

### Virtual link with MD5

```ios
router ospf 1
 area 20 virtual-link 10.255.0.6 authentication message-digest
 area 20 virtual-link 10.255.0.6 message-digest-key 1 md5 <key>
```

### External summary with metric type 1 and a tag

```ios
router ospf 1
 redistribute static metric-type 1
 summary-address 172.16.0.0 255.255.252.0 tag 8
```

## 4. Common designs

### Filtering into an area with more than one ABR

`area <a> filter-list prefix` only filters what **that** ABR originates into the area. When an area has two ABRs (here, R3 and R6 via the virtual link), each one may inject different Type-3 LSAs. Filter on every ABR that injects the prefix, and check the LSDB on a router inside the area: `show ip ospf database summary <prefix>`.

### Choosing between passive and "not in OSPF"

`passive-interface` stops hellos, but the subnet is still advertised. If a task says an interface "must not run OSPF", don't enable OSPF on it at all.

## 5. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Which interfaces run OSPF, in which area? | `show ip ospf interface brief` |
| Who is DR/BDR, and what are the priorities? | `show ip ospf neighbor`, `show ip ospf interface <if>` |
| Is authentication active, and which kind? | `show ip ospf interface <if>` |
| Is the virtual link up? | `show ip ospf virtual-links` |
| What does this area's LSDB contain? | `show ip ospf database` (`summary`, `external`, `nssa-external`) |
| Which path is used, at what cost? | `show ip route <prefix>` |
| What is this router's area type? | `show ip ospf` |

| Symptom | Check first |
| --- | --- |
| Stuck in EXSTART/EXCHANGE | MTU mismatch |
| No adjacency on a link | Area ID, stub flags, network type, hello/dead timers, authentication |
| Router ID didn't change | `clear ip ospf process` |
| DR didn't move | No preemption: clear the current DR, then the BDR |
| Summary not appearing | `area range` on the wrong router, or no component in that area |
| Prefix still appears after a filter | Another ABR injects it |
| Loopback shows as /32 | `ip ospf network point-to-point` on the loopback |
| Virtual link down | Transit area is stub/NSSA, or the router ID is wrong |

## 6. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** OSPF Multi-Area (CCIE EI)

**Objective:** required end state, in one sentence

**Constraints:** no `network`, no `ip ospf cost`, no tunnels, no static routes, don't touch R8

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: R3 never DR/BDR | `ip ospf priority 0` | INT | Holds even if R1 and R2 fail | `priority` under `router ospf`; doesn't affect the election |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut R2 Et0/1 | R2 reaches 10.255.0.3 via 10.0.123.3 |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
