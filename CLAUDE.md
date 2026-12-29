# CML Practice Labs

CCNP/CCIE practice labs for Cisco Modeling Labs, with an automated grader. See README.md for the layout and commands.

## Tools
- CLI: `.venv/bin/python tools/cmlab.py <list|load|save|grade|check|delete|mcp>`. It reads CML credentials from env vars, `cmlab.local.yaml` or the macOS keychain. Never ask for the password or write it anywhere.
- The `cml` MCP server (`.mcp.json` → `cmlab.py mcp`) gives direct access to CML: device CLI, topology and lab state.
- `/grade-lab` grades a running attempt and writes a proctor-style critique.

## Rules
- **No spoilers.** While the user is working on a lab, don't read out `grading.yaml` or `solution/`, and don't configure their devices unless they ask. For hints, give the smallest one that unblocks them.
- **The grader's score is final.** Put disagreements under "Grader disputes" in the critique. Change `grading.yaml` only when asked.
- **Personal work stays local.** `labs/*/attempts/` (reports, configs, critiques) and `*progress*.yaml` are gitignored. Never force-add them, and never commit `cmlab.local.yaml` or `.claude/settings.local.json`.
- **Before committing a lab change:**
  - Run `cmlab check labs/*`.
  - For new or changed checks, verify the answer key: the solution lab must score 100% and the blank lab should score about 0% (see README, "Writing a lab").
  - Scan the diff for server IPs, hostnames, usernames and home paths.
- `lab.yaml` must stay importable with plain CML **Import Lab**: no extra top-level keys. Use `cmlab save` to export, because it strips volatile config.
- Name lab folders `<cert>-<track>-<topic>` (e.g. `ccnp-enterprise-dmvpn-eigrp`), and put the level and track in the lab title too.
- **Feature gate before designing a lab:** first boot a throwaway probe lab with the candidate images, then configure and *pass traffic through* every key feature. Parser acceptance isn't enough. Only design around what passed, and delete the probe. Known results on IOL-XE 26.02.1: LISP (MS/MR, xTR, PxTR, VRF/instance-ID), MPLS L3VPN, HQoS with per-class counters and EXP marking all work; VRF import/export maps, extranet RTs, `import ipv4 unicast map` and `route-replicate` work, but `export ipv4 unicast map` only exports once the VRF has a `route-target export`; OSPF sham link, domain-id, `as-override`, EIGRP PE-CE (internal routes kept) and route-target constraint work; multicast PIM-SM (static RP, BSR, Auto-RP), SSM with IGMPv3, anycast RP with MSDP, bidir PIM and RPF fixed by a static `ip mroute` all pass traffic (a PIM ACL can't be named `BIDIR`: it clashes with the `bidir` keyword); IPv6 SLAAC, stateful DHCPv6 with prefix delegation, OSPFv3, EIGRPv6, MP-BGP IPv6 and 6in4 tunnels work; an IOS host using `ipv6 address dhcp` also needs `ipv6 enable`, and EUI-64 with a manual link-local takes its interface ID from that link-local (FE80::2 gives prefix::2); IPv6 multicast is unverified (ping to an IPv6 group needs an interactive output-interface answer, and loopback MLD joins didn't register); BGP confederations, RR cluster-id, best-external, add-paths with PIC (`additional-paths install`), prefix-list ORF, dampening, BFD and `local-as no-prepend replace-as` work (`replace-as` is only accepted after `no-prepend`); queuing policies can't attach to a subinterface (`CBWFQ : Not supported on subinterfaces`), so nest them under a parent shaper; `address-family ipv4 vrf X` in BGP needs an RD on the VRF, otherwise it's rejected and the following neighbor lines land in the global AF; IOL-XE has `interface nve` but rejects `member vni` (no VXLAN), and VXLAN EVPN on the IOL L2 image is rejected; Cat8000v 26.02.1 does static VXLAN and BGP EVPN L2VNI (bridge-domain + `member evpn-instance`), but only after `license boot level network-advantage` + `write memory` + reload.
- On IOL-XE in CML, a native IPsec VTI (`tunnel mode ipsec ipv4`) silently drops transit traffic. Use GRE over IPsec, or Cat8000v, for routed IPsec tunnels.
- **IOS hides default values in the running config,** even when typed explicitly (`bgp dampening 10 750 2000 40` is saved as `bgp dampening 10`). Grading checks must verify parameter values with operational show commands, or only match non-default values in `show running-config`. Critiques must not claim a candidate relied on defaults based on the config alone.
- Lab titles must be 64 characters or fewer (CML import limit; `cmlab check` enforces it).
- Every lab needs a `guide.md`: a command selection guide in the style of `labs/ccie-enterprise-bgp-policy/guide.md` (where commands go, a situation → command → mode table, verification, and a per-lab companion to fill in). It reveals the approach, so it opens with a "read after your first graded attempt" note. `cmlab check` enforces it.
- Every lab has a `tasks.md`, generated from the Lab Notes by `cmlab catalog` so people can preview a lab without CML. Edit the notes in `lab.yaml`, never `tasks.md`; `cmlab check` fails if it's stale.
- New labs need `meta.yaml` (level, track, time, topics). Then run `cmlab catalog` so the README table (licensed nodes, minimum CML edition, RAM) stays current; CI enforces it.
- Node budget: a CML Personal license runs at most 20 nodes, and CML silently leaves extra nodes stopped. `load --start` checks capacity first. `cmlab status` shows usage; `cmlab stop --all` saves to `saves/` (gitignored) and stops.
