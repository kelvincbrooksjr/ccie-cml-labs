---
name: grade-lab
description: Grade a running CML practice lab with cmlab, then write a CCIE-proctor-style critique of the candidate's configuration. Use when the user asks to grade, score, check or critique their lab attempt.
---

# Grade and critique a lab attempt

## 1. Identify the lab
- Lab folder: `labs/<name>/`. If it's ambiguous, list `labs/` and ask.
- CML lab: run `.venv/bin/python tools/cmlab.py list` and pick the running lab whose title matches `lab.yaml`'s `lab.title`. If several labs match, ask which one.

## 2. Run the deterministic grader
```bash
.venv/bin/python tools/cmlab.py grade labs/<name> --lab "<cml lab id or title>"
```
The output lands in `labs/<name>/attempts/<timestamp>/`: `report.md`, `results.json` (every command output) and `configs/<device>.cfg` (running configs).

**Never change the score.** The grader's score is the score. If you believe a check is wrong (for example, a valid alternative solution failed because of a regex), say so in the critique under "Grader disputes". Don't edit `grading.yaml` unless the user asks you to.

## 3. Write the critique
Read, in this order: the task sheet (`lab.notes` in `lab.yaml`), `report.md`, the configs, then `results.json` outputs for failed checks. Compare against `solution/*.cfg`, but credit valid alternative solutions.

**IOS hides default values in the running config.** A parameter typed explicitly but equal to its default doesn't appear in `show running-config` (for example, `bgp dampening 10 750 2000 40` is saved as `bgp dampening 10`). Never criticise a candidate for "relying on defaults" based on the config alone. Judge parameter values from operational output (`show ip bgp dampening parameters`, `show ip bgp neighbors`, `show ip ospf interface`, and so on), and only flag a value when the live state differs from what the task asked for.

Write `labs/<name>/attempts/<timestamp>/critique.md`:

```markdown
# Critique: <lab title> (<score>/<max>, <pct>%, PASS|FAIL)

## Summary
2-3 sentences: overall readiness, strongest area, biggest gap.

## Task by task
### Task X.Y: <title> (<earned>/<points>)
- What was configured (quote the relevant lines)
- Why it passed or failed (root cause, not the symptom)
- Proctor notes: rule violations, fragile or non-scalable choices, side effects on other tasks, cleaner alternatives

## Hidden problems the checks didn't catch
Things that work now but are wrong: suboptimal routing, blackholes, ECMP where none was intended, leftover config, rules broken on devices the grader didn't inspect.

## Study plan
3-5 concrete items, each with the exact show/debug command to practise.
```

Be direct, like a CCIE proctor. Credit good work briefly. Spend the words on what will cost points on exam day.

## 4. Report back
Give the user: the score and PASS/FAIL, a short list of failed tasks with one-line root causes, and the path to `critique.md`. Don't paste the whole critique into chat.

## Spoilers
If the user is still working on the lab and asks for a hint, give the smallest hint that unblocks them. Don't quote the solution or the grading checks unless asked.
