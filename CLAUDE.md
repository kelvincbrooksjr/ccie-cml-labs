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
- On IOL-XE in CML, a native IPsec VTI (`tunnel mode ipsec ipv4`) silently drops transit traffic. Use GRE over IPsec, or Cat8000v, for routed IPsec tunnels.
- New labs need `meta.yaml` (level, track, time, topics). Then run `cmlab catalog` so the README table (licensed nodes, minimum CML edition, RAM) stays current; CI enforces it.
- Node budget: a CML Personal license runs at most 20 nodes, and CML silently leaves extra nodes stopped. `load --start` checks capacity first. `cmlab status` shows usage; `cmlab stop --all` saves to `saves/` (gitignored) and stops.
