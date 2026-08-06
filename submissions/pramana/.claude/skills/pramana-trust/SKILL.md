---
name: pramana-trust
description: >
  Invoke with *pramana-trust or "run the trust gate". Runs PRAMĀṆA
  privacy→retrieve→verify, writes Helix-readable traces, and surfaces a
  scorecard-ready decision. Use after *build or whenever evaluating
  evidence-gated enterprise answers.
argument-hint: "<query> --role <role> --dept <dept> --clearance L1|L2|L3|L4"
allowed-tools: Bash(python3 *)
---

# *pramana-trust

Helix extension skill for the PRAMĀṆA trust gate (hackathon extension track).

## When invoked

1. Parse query + actor (`role`, `dept`, `clearance`).
2. From `submissions/pramana` (or this skill's project root), run:

```bash
python3 agent/cli.py "<query>" --role <role> --dept <dept> --clearance <L1|L2|L3|L4>
```

3. Optionally refresh Helix JSONL traces + scorecard:

```bash
python3 scripts/export_helix_traces.py
python3 eval/run_eval.py
```

4. Return the JSON decision verbatim — never invent citations or bypass deny/refuse.

## Output contract

`status`, `answer`, `citations`, `confidence`, `explanation`, `privacy`, `evidence`, `audit`.

## ADLC handoff

- Traces for `*evaluate`: `traces/helix/pramana-runs.jsonl` (+ `manifest.json`)
- Binary suite: `eval/cases.json` → `eval/scorecard.json`
- On fails: `*diagnose` privacy vs retrieval vs confidence; `*optimize` only after approval

## Routing

See `helix/routing-extension.yaml` for the `*pramana-trust` utterance map to merge into Helix.
