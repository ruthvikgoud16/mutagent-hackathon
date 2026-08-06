# PRAMĀṆA ADLC session transcript (synthetic run log for submission)

## Session: trust-gate green path
- Operator: hackathon submitter
- Harness: python CLI + Helix *pramana-trust skill
- Date: 2026-08-07

### *spec
Confirmed MultiAgent agentspec.yaml with privacy → retrieve → verify workflow.
Constraints: fail closed; no answer without citations when answered.

### *build
Implemented python-cli target under agent/ with corpus, policies, kg.

### *pramana-trust samples
1. PTO accrual (employee/hr/L2) → answered + DOC-HR-01
2. Salary bands (analyst/finance/L3) → denied (cross-dept)
3. Nonsense query → refused (low overlap)

### *evaluate
python3 eval/run_eval.py → 30/30 pass (see eval/scorecard.json)

### *diagnose
Prior failure: E27 nonsense answered via generic entity token "policy".
Root cause: weak entity matching + graph-only boosts.

### *optimize (approved)
- Distinctive entity matching (stop tokens)
- Overlap gate in verify
- Re-eval → green

### Subagent notes
- privacy-agent: deny/redact decisions only
- retrieval-agent: hybrid scores only
- verify-agent: refuse below threshold
