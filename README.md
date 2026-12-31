# CML Practice Labs

CCNP/CCIE-style practice labs for [Cisco Modeling Labs](https://www.cisco.com/go/cml). Each lab is a topology you import into CML, plus a task sheet, plus an automated grader.

## Labs

<!-- catalog:start -->
| Lab | Level | Track | Topics | Time | Points | Network nodes | Host nodes | Min. CML edition | RAM (alloc.) |
|---|---|---|---|---|---|---|---|---|---|
| [ccnp-enterprise-dmvpn-bgp](labs/ccnp-enterprise-dmvpn-bgp) ([tasks](labs/ccnp-enterprise-dmvpn-bgp/tasks.md)) | CCNP | Enterprise | iBGP over DMVPN, dynamic neighbors, route reflector, aggregate summary-only, Phase 3, BGP timers | 90m | 20 | 5 | 3 | Free (2.11+) | 5.4 GB |
| [ccnp-enterprise-dmvpn-eigrp](labs/ccnp-enterprise-dmvpn-eigrp) ([tasks](labs/ccnp-enterprise-dmvpn-eigrp/tasks.md)) | CCNP | Enterprise | DMVPN, NHRP, IPsec transport, EIGRP over DMVPN, EIGRP stub, hub summary, Phase 3 | 2h | 21 | 5 | 3 | Free (2.11+) | 5.4 GB |
| [ccnp-enterprise-gre-ipsec](labs/ccnp-enterprise-gre-ipsec) ([tasks](labs/ccnp-enterprise-gre-ipsec/tasks.md)) | CCNP | Enterprise | IKEv2, GRE over IPsec, IPsec profile, OSPF over GRE, MTU/MSS | 90m | 20 | 4 | 2 | Free (2.11+) | 4.2 GB |
| [ccnp-enterprise-ipv6-fundamentals](labs/ccnp-enterprise-ipv6-fundamentals) ([tasks](labs/ccnp-enterprise-ipv6-fundamentals/tasks.md)) | CCNP | Enterprise | IPv6 addressing, link-local, EUI-64, SLAAC, stateless DHCPv6, stateful DHCPv6, OSPFv3 address families, 6in4 tunnel, MP-BGP IPv6 | 2h | 20 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-advanced-bgp](labs/ccie-enterprise-advanced-bgp) ([tasks](labs/ccie-enterprise-advanced-bgp/tasks.md)) | CCIE | Enterprise | BGP confederation, route reflector cluster-id, best-external, add-paths, BGP PIC, ORF, dampening, BFD, local-as replace-as, maximum-prefix | 3h | 30 | 7 | 0 | Personal | 7.0 GB |
| [ccie-enterprise-bgp-policy](labs/ccie-enterprise-bgp-policy) ([tasks](labs/ccie-enterprise-bgp-policy/tasks.md)) | CCIE | Enterprise Infrastructure | RR + dynamic neighbors, next-hop-self, MD5, GTSM, allowas-in, local-pref, conditional default, aggregate + unsuppress-map, no-transit, provider communities, no-export, maximum-prefix | 3h | 36 | 9 | 0 | Personal | 9.0 GB |
| [ccie-enterprise-fabric-qos](labs/ccie-enterprise-fabric-qos) ([tasks](labs/ccie-enterprise-fabric-qos/tasks.md)) | CCIE | Enterprise | LISP fabric (SD-Access style), IS-IS underlay, VRF-lite handoff, fusion route leaking, MPLS L3VPN, hierarchical QoS, DSCP to EXP | 5h | 42 | 9 | 5 | Personal | 9.6 GB |
| [ccie-enterprise-hqos](labs/ccie-enterprise-hqos) ([tasks](labs/ccie-enterprise-hqos/tasks.md)) | CCIE | Enterprise | MQC, trust boundary, DSCP marking, LLQ, CBWFQ, bandwidth remaining, WRED, hierarchical shaping, two-rate three-color policer, subinterface QoS | 2h | 20 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-lisp](labs/ccie-enterprise-lisp) ([tasks](labs/ccie-enterprise-lisp/tasks.md)) | CCIE | Enterprise | LISP map-server, LISP map-resolver, LISP site registration, ITR/ETR, instance IDs, EID tables, RLOC priority and weight, proxy ITR/ETR, use-petr, route-export to BGP | 2h | 20 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-mpbgp-vrf-leaking](labs/ccie-enterprise-mpbgp-vrf-leaking) ([tasks](labs/ccie-enterprise-mpbgp-vrf-leaking/tasks.md)) | CCIE | Enterprise | MP-BGP VPNv4, route reflector, RD and RT design, extranet with export maps, import maps, hub-and-spoke VPN, VRF to global leaking | 2.5h | 25 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-mpls-l3vpn](labs/ccie-enterprise-mpls-l3vpn) ([tasks](labs/ccie-enterprise-mpls-l3vpn/tasks.md)) | CCIE | Enterprise | VPNv4 route reflector, route-target constraint, OSPF PE-CE, sham link, BGP PE-CE as-override, maximum-prefix, EIGRP PE-CE, redistribution filtering | 2h | 20 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-multicast](labs/ccie-enterprise-multicast) ([tasks](labs/ccie-enterprise-multicast/tasks.md)) | CCIE | Enterprise | PIM sparse mode, RPF and static mroutes, BSR, anycast RP, MSDP, SSM, IGMPv3, bidirectional PIM | 2.5h | 22 | 5 | 0 | Free | 5.0 GB |
| [ccie-enterprise-multicast-part2](labs/ccie-enterprise-multicast-part2) ([tasks](labs/ccie-enterprise-multicast-part2/tasks.md)) | CCIE | Enterprise | Auto-RP, rp-announce-filter, MBGP multicast RPF, interdomain MSDP, SA filtering, administrative scoping, PIM DR priority, IGMP filtering, static groups, SPT threshold, accept-register | 3.5h | 35 | 7 | 0 | Personal | 7.0 GB |
| [ccie-enterprise-multicast-part3](labs/ccie-enterprise-multicast-part3) ([tasks](labs/ccie-enterprise-multicast-part3/tasks.md)) | CCIE | Enterprise | BSR election, anycast RP, MSDP originator-id, SSM with IGMPv3, Auto-RP alongside BSR, rp-announce-filter, administrative scoping, PIM DR priority, IGMP filtering | 3h | 28 | 7 | 0 | Personal | 7.0 GB |
| [ccie-enterprise-ospf-multiarea](labs/ccie-enterprise-ospf-multiarea) ([tasks](labs/ccie-enterprise-ospf-multiarea/tasks.md)) | CCIE | Enterprise Infrastructure | DR control, HMAC-SHA auth, totally NSSA, totally stubby, virtual links, summarization, E1 redistribution, type-3 filtering | 3h | 30 | 8 | 0 | Personal | 8.0 GB |
| [ccie-enterprise-vxlan-evpn](labs/ccie-enterprise-vxlan-evpn) ([tasks](labs/ccie-enterprise-vxlan-evpn/tasks.md)) | CCIE | Enterprise | VXLAN, BGP EVPN, L2VNI, EVPN instance, bridge domain, NVE, ingress replication, route types 2 and 3, Cat8000v licensing | 2h | 18 | 3 | 4 | Free (2.11+) | 9.5 GB |
<!-- catalog:end -->

Lab folders are named `<cert>-<track>-<topic>` (for example `ccnp-enterprise-dmvpn-eigrp`), and the table is sorted CCNA → CCNP → CCIE. Pick by level and by the **Min. CML edition** you have. The table is generated by `cmlab catalog` from each lab's `lab.yaml`, `grading.yaml` and `meta.yaml`, and CI fails if it's out of date.

### Which labs can I run?

CML licenses limit how many nodes can be **running at once**. Routers, switches, servers and hosts each count as one. Since CML 2.11, Free counts network devices (routers, switches, firewalls, APs) and hosts (Linux servers and desktops) separately, which is why the table lists them separately. Unmanaged switches and external connectors are free. The **Min. CML edition** column is the smallest edition whose limit fits the lab:

| CML edition | Running-node limit | Labs it can run |
|---|---|---|
| Free (CML 2.11+) | 5 network devices **+** 5 hosts | Labs marked **Free** or **Free (2.11+)** |
| Free (before 2.11) | 5 in total | Labs marked **Free** |
| Personal | 20 | Labs marked **Free** or **Personal** |
| Personal Plus | 40 | Everything up to 40 licensed nodes |
| Enterprise / Higher-Ed | per license | Everything |

These are the limits at the time of writing; check Cisco's current CML editions. **RAM (alloc.)** is the memory the node types reserve by default. IOL routers normally use much less, so it's a ceiling. The real constraint on a small host is heavy images such as Cat8000v, NX-OS or ISE.

The limit is per server, not per lab. Other running labs use up the same budget:

```bash
cmlab status                                  # license usage, host RAM/CPU, what's running
cmlab stop --all                              # save (pull configs + export to saves/) and stop every running lab
cmlab load labs/ccie-enterprise-bgp-policy --start --make-room   # import; if nodes won't fit, save+stop other labs first
```

`cmlab load --start` checks capacity before it imports. If the lab won't fit, it lists what's running instead of letting CML quietly leave nodes stopped. Exports go to `saves/`, which is gitignored.

## Lab layout

```
labs/<name>/
  lab.yaml        # the shareable lab: CML topology, initial configs, diagram annotations, task sheet (in Lab Notes)
  tasks.md        # the task sheet as a readable file: scenario, rules, addressing and every task (generated from lab.yaml)
  meta.yaml       # catalog info: level (CCNA/CCNP/CCIE), track, time, topics
  grading.yaml    # answer key: checks per task (show commands and expected output)
  solution/*.cfg  # reference configs per router, merged on top of the initial configs
  guide.md        # command selection guide: which command, in which mode, for each requirement
```

To preview a lab before you import it, open its `tasks.md` (also linked from the table above). It's the same task sheet that appears in CML's **Notes** tab.

`lab.yaml` is a standard CML topology file. You can import it with **Import Lab** in the CML web UI, no tooling needed. The tasks appear in the lab's **Notes** tab. The diagram annotations show areas and addressing.

`grading.yaml` and `solution/` contain the answers. Don't open them until you've graded your attempt. `guide.md` doesn't give the exact answers, but it does show the approach: read it after your first graded attempt, then use it to study and to fill in its per-lab companion tables.

## Tooling

Requires Python 3.10+ and a CML 2.7+ server (the grader uses CML's built-in MCP endpoint to run show commands, so you don't need pyATS).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp cmlab.local.yaml.example cmlab.local.yaml   # set your CML host/user
export CML_PASS=...                             # or, on macOS, store it in the keychain:
                                                # security add-generic-password -s cml -a admin -w
alias cmlab='.venv/bin/python tools/cmlab.py'
```

### Claude Code

The repo includes Claude Code project files:
- `CLAUDE.md` holds the repo rules: no spoilers, the grader's score is final, and personal work stays local.
- `.claude/skills/grade-lab` adds the `/grade-lab` command.
- `.mcp.json` adds a `cml` MCP server that gives Claude direct access to your CML devices.

The MCP server runs `cmlab mcp`, so it uses the same credentials as the CLI. It needs Node.js 18+ (for `npx mcp-remote`) and the `.venv` from the step above. Approve the `cml` server when Claude Code asks, then check it with `/mcp`.

| Command | What it does |
|---|---|
| `cmlab list` | List labs on the server |
| `cmlab status` | License node usage, host capacity, running labs |
| `cmlab stop <lab> \| --all` | Save (extract configs + export to `saves/`) and stop |
| `cmlab load labs/ccie-enterprise-ospf-multiarea --start` | Import the lab and boot it |
| `cmlab save "OSPF Multi-Area (CCIE EI)" --extract --out ospf-progress.yaml` | Save your progress: pull running configs and write an importable YAML (`*progress*.yaml` is gitignored) |
| `cmlab grade labs/ccie-enterprise-ospf-multiarea --lab "OSPF Multi-Area (CCIE EI)"` | Grade the running lab. Writes `attempts/<timestamp>/report.md`, `results.json` and `configs/` |
| `cmlab grade ... --task 2.3` | Re-grade a single task |
| `cmlab check labs/*` | Validate lab folders offline (good for CI) |
| `cmlab catalog` | Regenerate the lab table in this README |

### Grading and critique

`cmlab grade` gives a deterministic score. Each task is all-or-nothing, as in the real CCIE lab. For a proctor-style critique (design choices, best practices, side effects the checks don't catch), open this repo in [Claude Code](https://claude.com/claude-code) and run `/grade-lab`. Claude runs the grader, reads your configs and writes `critique.md` next to the report.

## Writing a lab

1. Build the topology in CML. Add annotations (areas, subnets) and write the task sheet in **Lab Notes** (Markdown).
2. `cmlab save "<lab title>" --out labs/<name>/lab.yaml`. This strips volatile config noise (timestamps, self-signed PKI blobs) so diffs stay clean.
3. Write `grading.yaml`: one entry per task, with checks of the form `device` + `command` + `expect` (`contains`, `not_contains`, `regex`, `not_regex`, `count`). Add an optional `traffic:` list (`device` + `command`) to generate test traffic before the checks run, for example DSCP-marked pings for QoS counters.
   - Check parameter values with operational show commands, not `show running-config`. IOS leaves any value that equals its default out of the running config, even when it was typed, so a config regex for a default value fails correct answers. Use `show running-config` only for values that are never the default, or for rules like "no static routes".
4. Put the reference solution in `solution/<node-label>.cfg`, and write `guide.md` (see an existing lab's guide for the format).
5. Verify the answer key. Both scores matter:
   ```bash
   cmlab load labs/<name> --with-solution --start --wait --title "<name> [solution]"
   cmlab grade labs/<name> --lab "<name> [solution]"     # must be 100%
   cmlab load labs/<name> --start --wait --title "<name> [blank]"
   cmlab grade labs/<name> --lab "<name> [blank]"        # should be ~0%
   ```
6. Add `meta.yaml` (level, time, topics) and run `cmlab catalog`. It also writes the lab's `tasks.md` from the Lab Notes; never edit `tasks.md` by hand. Keep labs within 20 licensed nodes (Personal) where the topic allows; if a lab needs more, the catalog marks the edition automatically.
7. Wait for the control plane to converge before grading (BGP labs: about 3 minutes after boot), or checks fail on timing.
8. `cmlab check labs/<name>` before you commit. CI runs the same check, and fails if anything under `attempts/` or a progress file is committed.
