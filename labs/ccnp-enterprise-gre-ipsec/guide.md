# Cisco IOS/IOS-XE GRE over IPsec (IKEv2) Command Selection Guide

> **Study companion for "Site-to-Site GRE over IPsec (CCNP Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study.

Start with the requirement, pick the command, then place it in the correct object. Route-based IPsec is a chain of named objects; each one points at the next, and the chain ends on the tunnel interface.

## 1. Where commands go

Ask one question: **which object in the chain owns this setting?**

```text
proposal ──> policy                      (which algorithms IKEv2 may negotiate)
keyring ──> IKEv2 profile                (who the peer is, how we authenticate)
transform-set + IKEv2 profile ──> IPsec profile ──> interface Tunnel0
```

```ios
! 1. IKEv2: algorithms
crypto ikev2 proposal PROP
 encryption aes-cbc-256
 integrity sha512
 group 20
crypto ikev2 policy POL
 proposal PROP
!
! 2. IKEv2: peer identity and keys
crypto ikev2 keyring KR
 peer SITE
  address <peer-wan>
  pre-shared-key <key>
crypto ikev2 profile IKE
 match identity remote address <peer-wan> 255.255.255.255
 authentication remote pre-share
 authentication local pre-share
 keyring local KR
!
! 3. IPsec: ESP algorithms and mode, tied to the IKEv2 profile
crypto ipsec transform-set TS esp-aes 256 esp-sha512-hmac
 mode transport
crypto ipsec profile IPSEC
 set transform-set TS
 set ikev2-profile IKE
!
! 4. Tunnel: GRE, protected by the IPsec profile
interface Tunnel0
 tunnel mode gre ip
 tunnel protection ipsec profile IPSEC
```

| Object | Holds | Doesn't hold |
| --- | --- | --- |
| `crypto ikev2 proposal` | IKE encryption, integrity, PRF, DH group | Keys, peers |
| `crypto ikev2 policy` | Which proposals to offer | Anything peer-specific |
| `crypto ikev2 keyring` | Pre-shared keys per peer | Algorithms |
| `crypto ikev2 profile` | Peer identity match, auth method, keyring | ESP settings |
| `crypto ipsec transform-set` | ESP algorithms, tunnel vs transport mode | IKE settings |
| `crypto ipsec profile` | Transform set + IKEv2 profile | Peer addresses |
| `interface Tunnel0` | Tunnel source/destination/mode, protection, MTU/MSS, routing | Crypto algorithms |

### Placement traps

- **IKEv2 algorithms live in the proposal, not the profile.** The profile only says who the peer is and how to authenticate.
- **Transport mode is set on the transform set.** The default is tunnel mode, which adds a second IP header on top of GRE.
- **The IPsec profile must name the IKEv2 profile** (`set ikev2-profile`). Without it, the router tries IKEv1 or the default IKEv2 profile.
- **`tunnel protection` replaces crypto maps.** Don't add a crypto map to the WAN interface as well.
- **MTU and MSS go on the tunnel,** not on the physical WAN interface.

## 2. Command selection

### Security associations

| Situation | Command | Object | Watch for |
| --- | --- | --- | --- |
| IKE encryption AES-CBC-256 | `encryption aes-cbc-256` | proposal | `aes-gcm` needs `prf`, not `integrity` |
| IKE integrity SHA-512 | `integrity sha512` | proposal |  |
| DH group 20 | `group 20` | proposal | Must match both ends |
| PSK per peer | `peer <name>` / `address` / `pre-shared-key` | keyring | Address = peer's WAN, not its tunnel IP |
| Identify the peer | `match identity remote address <ip> <mask>` | IKEv2 profile | A profile with no match is never used |
| ESP AES-256 / SHA-512 | `esp-aes 256 esp-sha512-hmac` | transform set |  |
| No second IP header | `mode transport` | transform set | GRE already supplies the outer header |

### Tunnel

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Point-to-point GRE | `tunnel mode gre ip` | INT Tunnel0 | Default mode, but state it |
| Native IPsec VTI | `tunnel mode ipsec ipv4` | INT Tunnel0 | Broken for transit traffic on IOL-XE (see the platform note) |
| Source from the WAN | `tunnel source Ethernet0/1` | INT Tunnel0 | Must be the interface the peer targets |
| Protect the tunnel | `tunnel protection ipsec profile <name>` | INT Tunnel0 |  |
| Avoid fragmentation | `ip mtu 1400` | INT Tunnel0 | Leaves room for GRE + ESP |
| Fix TCP over the tunnel | `ip tcp adjust-mss 1360` | INT Tunnel0 | MTU minus 40 bytes |

### Routing over the tunnel

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| OSPF only on chosen interfaces | `ip ospf 10 area 0` | INT | Never on the WAN: that leaks the LANs to the ISP |
| No hellos on the LAN | `passive-interface Ethernet0/0` | OSPF |  |
| RID = tunnel address | `router-id 172.16.0.x` | OSPF | `clear ip ospf process` if it was already set |

### Recursive routing

If the tunnel's destination is learned **through the tunnel itself**, the tunnel flaps ("recursive routing"). Keep the WAN out of the IGP that runs over the tunnel, and reach the peer's WAN address with the underlay default route.

## 3. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Is IKEv2 up, and with which algorithms? | `show crypto ikev2 sa detailed` |
| Is ESP up, and in which mode? | `show crypto ipsec sa` (look for `Transport`) |
| Are packets being encrypted? | `show crypto ipsec sa \| include pkts` |
| Is the tunnel up and protected? | `show interfaces Tunnel0` |
| Is OSPF running only where it should? | `show ip ospf interface brief` |
| Does the provider see my LANs? | `show ip route` on the ISP routers |

| Symptom | Check first |
| --- | --- |
| No IKEv2 SA | Proposal mismatch, wrong peer address in the keyring, no `match identity` |
| IKEv2 up, no IPsec SA | Transform-set mismatch, or the IPsec profile doesn't name the IKEv2 profile |
| `encaps` counter stays at 0 | Traffic isn't routed into Tunnel0 |
| Tunnel flaps | Recursive routing |
| Small pings work, big transfers stall | MTU/MSS |
| Routers reach each other, hosts don't | Native VTI on IOL-XE: use GRE over IPsec |

## 4. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** Site-to-Site GRE over IPsec (CCNP Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** no crypto maps, no static routes, don't configure ISPA or ISPB

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: no second IP header | `mode transport` | transform set | GRE already adds one | Default tunnel mode; 20 bytes wasted per packet |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: change the PSK on BR1 | IKEv2 SA fails; tunnel protection drops traffic |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
