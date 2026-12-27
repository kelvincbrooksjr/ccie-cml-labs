# Cisco IOS-XE IPv6 Fundamentals Command Selection Guide

> **Study companion for "IPv6 Fundamentals (CCNP Enterprise)".** This guide shows the commands this lab needs. Read it after your first graded attempt, or use it as a reference while you study. Every command here was tested on IOL-XE 26.02.1 in CML.

Start with the requirement, pick the command, then place it in the correct mode. Most IPv6 mistakes are about **who is allowed to route** (`ipv6 unicast-routing`), **which RA flags are set** (A, M, O), and **which address a protocol uses** (link-local vs global).

## 1. Where commands go

```ios
ipv6 unicast-routing                         ! routers only, never hosts
ipv6 dhcp pool LAN-B
 address prefix 2001:DB8:B::/64              ! stateful: hands out addresses
 dns-server 2001:DB8::53
 domain-name lab.example
!
interface Ethernet0/1
 ipv6 address FE80::3 link-local
 ipv6 address 2001:DB8:B::1/64
 ipv6 nd managed-config-flag                 ! M flag: get addresses from DHCPv6
 ipv6 nd prefix 2001:DB8:B::/64 no-autoconfig   ! clear the A flag
 ipv6 dhcp server LAN-B
 ospfv3 1 ipv6 area 0
!
interface Tunnel0
 ipv6 address 3FFF:34::1/64
 tunnel source Ethernet0/2
 tunnel destination 100.64.34.2
 tunnel mode ipv6ip                          ! 6in4, IP protocol 41
!
router ospfv3 1
 router-id 0.0.0.3                           ! mandatory when the router has no IPv4
 address-family ipv6 unicast
  passive-interface default
  no passive-interface Ethernet0/0
  default-information originate              ! only while a default exists
!
router bgp 65001
 no bgp default ipv4-unicast
 neighbor 3FFF:34::2 remote-as 65100
 address-family ipv6 unicast
  network 2001:DB8::/32                      ! needs a matching route (Null0 static)
  neighbor 3FFF:34::2 activate
```

| Interface | `router ospfv3` | `router bgp` → `address-family ipv6` |
| --- | --- | --- |
| `ipv6 address <prefix>/64 eui-64` | `router-id` | `network <prefix>/<len>` |
| `ipv6 address FE80::n link-local` | `address-family ipv6 unicast` → `passive-interface` | `aggregate-address <prefix>/<len> summary-only` |
| `ipv6 address autoconfig` / `ipv6 address dhcp` | `default-information originate [always]` | `neighbor <x> activate` |
| `ipv6 nd managed-config-flag` / `other-config-flag` | | `neighbor <x> default-originate` |
| `ipv6 nd prefix <p> no-autoconfig` | | `neighbor <x> prefix-list <name> out` |
| `ospfv3 1 ipv6 area <a>`, `ospfv3 network point-to-point` | | |

### Placement traps

- **A host with only `ipv6 address dhcp` never gets an address.** IPv6 isn't enabled on the interface yet, so there's no link-local address to send the DHCPv6 Solicit from. Add `ipv6 enable` (SLAAC with `ipv6 address autoconfig` enables IPv6 by itself).
- **EUI-64 uses the interface's link-local identifier.** With a manual link-local of FE80::2, `ipv6 address 2001:DB8:23::/64 eui-64` produces 2001:DB8:23::2, not a MAC-based address. It's still EUI-64: `show ipv6 interface` tags it `[EUI]`.
- **OSPFv3 on a router with no IPv4 address won't start without `router-id`.** It needs a 32-bit ID and has nothing to pick it from.
- **`ipv6 nd managed-config-flag` alone doesn't stop SLAAC.** The prefix still carries the A flag. Clear it with `ipv6 nd prefix <prefix> no-autoconfig`; `show ipv6 interface <if> prefix` then shows `[L]` instead of `[LA]`.
- **A host doesn't run `ipv6 unicast-routing`.** That's what makes IOS accept RAs, install the default router and run SLAAC like a host.
- **`network` in BGP for IPv6 needs an exact route in the RIB.** For an aggregate you don't otherwise have, add `ipv6 route 2001:DB8::/32 Null0`, or use `aggregate-address` with a more specific route in BGP.

## 2. Command selection

### Addressing

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| Static global address | `ipv6 address <addr>/<len>` | interface | |
| Fixed link-local | `ipv6 address FE80::n link-local` | interface | Replaces the MAC-based one; also used by EUI-64 |
| Interface ID from the interface | `ipv6 address <prefix>/64 eui-64` | interface | Address shows `[EUI]` |
| Host builds its own address | `ipv6 address autoconfig [default]` | interface (host) | Router must send RAs with the A flag |
| Host takes an address from DHCPv6 | `ipv6 enable` + `ipv6 address dhcp` | interface (host) | `ipv6 enable` first; gets a /128 |

### RA flags and DHCPv6

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| SLAAC + DNS from DHCPv6 (stateless) | `ipv6 nd other-config-flag` + pool with only `dns-server`/`domain-name` | interface + global | No `address prefix` in the pool |
| Addresses from DHCPv6 (stateful) | `ipv6 nd managed-config-flag` + pool with `address prefix` | interface + global | |
| Stop SLAAC for a prefix | `ipv6 nd prefix <p> no-autoconfig` | interface | Keeps the prefix on-link |
| Attach a pool to a LAN | `ipv6 dhcp server <pool>` | interface | |

### Routing

| Situation | Command | Mode | Watch for |
| --- | --- | --- | --- |
| OSPFv3, address-family style | `router ospfv3 1` + `ospfv3 1 ipv6 area 0` on interfaces | global + interface | Not `ipv6 ospf 1 area 0` (legacy) |
| No DR on a link | `ospfv3 network point-to-point` | interface | Both ends |
| Hellos only on the core | `passive-interface default` + `no passive-interface <core>` | OSPFv3 AF | Passive interfaces are still advertised |
| Conditional default into OSPFv3 | `default-information originate` | OSPFv3 AF | `always` would advertise it even with BGP down |
| IPv6 over an IPv4-only path | `tunnel mode ipv6ip` | Tunnel | Source/destination are IPv4 |
| IPv6-only BGP session | `no bgp default ipv4-unicast` + `activate` under `address-family ipv6` | BGP | Without it, an IPv6 neighbor is also activated for IPv4 |
| Send only a default | `default-originate` + outbound prefix-list `permit ::/0` | BGP AF | `default-originate` alone still sends everything else |

## 3. Common designs

### The three LAN models

| Model | RA flags | What the host gets from where |
| --- | --- | --- |
| SLAAC only | A=1, M=0, O=0 | Address from the RA prefix, no DNS |
| SLAAC + stateless DHCPv6 (LAN-A) | A=1, M=0, O=1 | Address from the RA, DNS/domain from DHCPv6 |
| Stateful DHCPv6 (LAN-B) | A=0, M=1 | Address and DNS from DHCPv6 |

In every model, the **default router comes from the RA**, never from DHCPv6. That's why the router still has to send RAs on LAN-B.

### 6in4 to the ISP

The ISP circuit only carries IPv4, so R3 and the ISP wrap IPv6 in IPv4 (protocol 41). BGP then runs between the tunnel addresses as if they were directly connected. The tunnel is kept out of OSPFv3, because it's an external link.

## 4. Verification and troubleshooting

| Question | Command |
| --- | --- |
| Addresses on every interface | `show ipv6 interface brief` |
| Address type, RA flags in use, default router | `show ipv6 interface <if>` |
| What a host received from RAs | `show ipv6 routers` (AddrFlag / OtherFlag) |
| Which prefixes are advertised, with which flags | `show ipv6 interface <if> prefix` |
| DHCPv6 client state and options | `show ipv6 dhcp interface` |
| DHCPv6 server pools and leases | `show ipv6 dhcp pool`, `show ipv6 dhcp binding` |
| OSPFv3 | `show ospfv3 neighbor`, `show ospfv3 interface brief` |
| Tunnel | `show interfaces Tunnel0`, `ping 3FFF:34::2` |
| BGP | `show bgp ipv6 unicast summary`, `show bgp ipv6 unicast` |

| Symptom | Check first |
| --- | --- |
| DHCPv6 host stuck in SOLICIT with no address | `ipv6 enable` missing on the host interface |
| Host has no default router | `ipv6 unicast-routing` on the host, or the router isn't sending RAs |
| Host has both a SLAAC and a DHCPv6 address | Prefix still has the A flag: `no-autoconfig` |
| OSPFv3 process won't start | No router ID on an IPv6-only router |
| OSPFv3 neighbors stuck, or a DR elected on the core | Network type mismatch: `point-to-point` on both ends |
| BGP `network 2001:DB8::/32` not advertised | No exact route: add the Null0 static |
| ISP receives LAN prefixes | Advertising with `redistribute` instead of only the aggregate |

## 5. Per-lab companion

Copy this section into your notes for each attempt. Fill in the rejected alternative every time; lab constraints often rule out the obvious command.

**Lab:** IPv6 Fundamentals (CCNP Enterprise)

**Objective:** required end state, in one sentence

**Constraints:** hosts don't route and use no static addresses or routes, no static routes except one Null0 on R3, IPv4 unchanged

| Requirement | Command | Mode | Why | Rejected alternative |
| --- | --- | --- | --- | --- |
| Example: no SLAAC on LAN-B | `ipv6 nd prefix 2001:DB8:B::/64 no-autoconfig` | R3 Et0/1 | Clears the A flag but keeps the prefix on-link | `ipv6 nd ra suppress` (hosts lose their default router) |
|  |  |  |  |  |

| Break test | Expected result | Actual result |
| --- | --- | --- |
| Example: shut the ISP Tunnel0 | R3 loses ::/0, so R2 loses the OSPF default (it's conditional) |  |
|  |  |  |

| Mistake | Symptom | Fix |
| --- | --- | --- |
|  |  |  |
