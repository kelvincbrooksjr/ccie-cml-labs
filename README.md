# CML Practice Labs

CCNP/CCIE-style practice labs for [Cisco Modeling Labs](https://www.cisco.com/go/cml). Each lab is a topology you import into CML, plus a task sheet, plus an automated grader.

| Lab | Level | Topics | Time | Points |
|---|---|---|---|---|
| [ospf-multiarea](labs/ospf-multiarea) | CCIE EI | DR control, HMAC-SHA auth, totally NSSA, totally stubby, virtual links, summarization, E1 redistribution, type-3 filtering | 3h | 30 |

## Lab layout

```
labs/<name>/
  lab.yaml        # the shareable lab: CML topology, initial configs, diagram annotations, task sheet (in Lab Notes)
  grading.yaml    # answer key: checks per task (show commands and expected output)
  solution/*.cfg  # reference configs per router, merged on top of the initial configs
```

`lab.yaml` is a standard CML topology file. You can import it with **Import Lab** in the CML web UI, no tooling needed. The tasks appear in the lab's **Notes** tab. The diagram annotations show areas and addressing.

`grading.yaml` and `solution/` contain the answers. Don't open them until you've graded your attempt.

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
| `cmlab load labs/ospf-multiarea --start` | Import the lab and boot it |
| `cmlab save "OSPF Multi-Area (CCIE EI)" --extract --out ospf-progress.yaml` | Save your progress: pull running configs and write an importable YAML (`*progress*.yaml` is gitignored) |
| `cmlab grade labs/ospf-multiarea --lab "OSPF Multi-Area (CCIE EI)"` | Grade the running lab. Writes `attempts/<timestamp>/report.md`, `results.json` and `configs/` |
| `cmlab grade ... --task 2.3` | Re-grade a single task |
| `cmlab check labs/*` | Validate lab folders offline (good for CI) |

### Grading and critique

`cmlab grade` gives a deterministic score. Each task is all-or-nothing, as in the real CCIE lab. For a proctor-style critique (design choices, best practices, side effects the checks don't catch), open this repo in [Claude Code](https://claude.com/claude-code) and run `/grade-lab`. Claude runs the grader, reads your configs and writes `critique.md` next to the report.

## Writing a lab

1. Build the topology in CML. Add annotations (areas, subnets) and write the task sheet in **Lab Notes** (Markdown).
2. `cmlab save "<lab title>" --out labs/<name>/lab.yaml`. This strips volatile config noise (timestamps, self-signed PKI blobs) so diffs stay clean.
3. Write `grading.yaml`: one entry per task, with checks of the form `device` + `command` + `expect` (`contains`, `not_contains`, `regex`, `not_regex`, `count`).
4. Put the reference solution in `solution/<node-label>.cfg`.
5. Verify the answer key. Both scores matter:
   ```bash
   cmlab load labs/<name> --with-solution --start --wait --title "<name> [solution]"
   cmlab grade labs/<name> --lab "<name> [solution]"     # must be 100%
   cmlab load labs/<name> --start --wait --title "<name> [blank]"
   cmlab grade labs/<name> --lab "<name> [blank]"        # should be ~0%
   ```
6. `cmlab check labs/<name>` before you commit. CI runs the same check, and fails if anything under `attempts/` or a progress file is committed.
