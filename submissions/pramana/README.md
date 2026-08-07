# PRAMĀṆA — Privacy-Aware Enterprise Knowledge Trust Gate

Evidence-gated MultiAgent for the Mutagent hackathon: **policy first → hybrid retrieve → verify-or-refuse**.

Not a chatbot. Not the full platform poster. A shippable trust spine with ≥30 binary evals and a Helix `*pramana-trust` extension.

## Judge-track map

| Track | Evidence in this submission |
|-------|-----------------------------|
| Sophisticated agent | Privacy + Retrieval + Verify multi-agent + **enterprise web console** |
| Self-evolving loop | Drive `*spec → *build → *evaluate → *diagnose → *optimize` (prompts below) |
| Helix extension | [`helix/pramana-trust`](helix/pramana-trust/SKILL.md) — `*pramana-trust` |
| Proof (≥20) | [`eval/cases.json`](eval/cases.json) — **30/30** via [`eval/scorecard.json`](eval/scorecard.json) |
| Product feedback | `mutagent feedback send` (see ADLC section) |

## One job

Answer enterprise questions only when:

1. The actor is allowed (RBAC/ABAC), and
2. Every claim is backed by retrieved evidence above confidence threshold

Otherwise **deny / redact / refuse** — fail closed. Every run emits an audit event.

## Quick demo (<2 min)

### Web trust console (enterprise UX)

```bash
cd submissions/pramana
chmod +x web/run.sh && ./web/run.sh
# open http://127.0.0.1:8787
```

Use demo presets (allow / deny / redact / refuse), or **speech → trust gate → speech**:
hold the mic, ask aloud, hear the gated answer. Chrome/Edge Web Speech by default;
optional Groq Whisper fallback when `GROQ_API_KEY` is in `.env.local`.
The UI calls the same MultiAgent Helix evaluates.

### CLI

```bash
cd submissions/pramana

# Allowed internal answer
python3 agent/cli.py "How many PTO days do employees accrue per year?" \
  --role employee --dept hr --clearance L2

# Cross-dept deny
python3 agent/cli.py "What are the confidential salary bands?" \
  --role analyst --dept finance --clearance L3

# Redaction path
python3 agent/cli.py "What is the salary_band for IC-L3 and the bonus_pool?" \
  --role manager --dept hr --clearance L2

# Eval suite
python3 eval/run_eval.py
```

## Layout

```text
submissions/pramana/
  .mutagent/spec/         # AgentSpec (design intent) + decisions log — Helix/judges look here
    agentspec.yaml
    agentspec.decisions.md
  agentspec.yaml          # same card, kept at submission root for discoverability
  README.md
  agent/                  # Privacy, Retrieval, Verify + CLI
  corpus/                 # docs + kg.json + policies.json
  eval/                   # 30 cases + runner + scorecard
  helix/pramana-trust/    # *pramana-trust Helix skill
  web/                    # Enterprise trust console (FastAPI + UI)
  traces/                 # per-run decision traces
  transcripts/            # ADLC session notes
```

**AgentSpec note (from MutagenT):** design intent lives under [`.mutagent/spec/`](.mutagent/spec/) so it survives code churn and can port across targets (Mastra, DeepAgents, harness markdown, etc.). See [agentspec.mutagent.io](https://agentspec.mutagent.io/).

## Architecture (shipped cut)

```text
request + actor
  → PrivacyAgent (allow | redact | deny)
  → RetrievalAgent (TF-IDF vector + JSON knowledge graph)
  → VerifyAgent (ground claims → confidence → cite or refuse)
  → answer + citations + score + explanation + audit
```

## ADLC with Helix

From `submissions/pramana`:

```bash
mutagent init
mutagent install helix --harness claude-code
# extension skill already at .claude/skills/pramana-trust/
claude   # then: *mutagent → *pramana-trust / *evaluate
```

Exact stage prompts:

1. `*spec` — author/confirm [`agentspec.yaml`](agentspec.yaml)
2. `*build` — implement against the python-cli target under `agent/`
3. `*pramana-trust` — generate decisions (skill + [`helix/routing-extension.yaml`](helix/routing-extension.yaml))
4. `*evaluate` — judge [`traces/helix/pramana-runs.jsonl`](traces/helix/pramana-runs.jsonl) + [`eval/cases.json`](eval/cases.json)
5. `*diagnose` — rank root causes on any fails
6. `*optimize` — apply approved threshold/policy fixes; re-eval until green

Helpers (deterministic, no LLM required):

```bash
python3 scripts/export_helix_traces.py   # Helix local-jsonl + manifest
python3 scripts/record_adlc_session.py   # main + subagent transcripts
python3 eval/run_eval.py                 # 30/30 scorecard
```

### Transcripts / traces shipped

| Path | What |
|------|------|
| `transcripts/main-session.jsonl` | Orchestrator / `*pramana-trust` + `*evaluate` |
| `transcripts/subagents/*.jsonl` | privacy / retrieval / verify members |
| `transcripts/claude/*.jsonl` | Claude Code session proving Helix + `pramana-trust` skill discovery |
| `traces/helix/pramana-runs.jsonl` | 30 Helix-shaped runs (`id` / `messages` / `startTime`) |
| `traces/*.json` | Per-decision audit JSON |

Product feedback filed via CLI (scorecard import + Claude/BYOK preflight gaps).

## Output contract

```json
{
  "status": "answered|redacted_answer|denied|refused",
  "answer": "...",
  "citations": ["DOC-..."],
  "confidence": 0,
  "explanation": "...",
  "privacy": {},
  "evidence": [],
  "audit": { "who": {}, "what": {}, "when": "", "why": {} }
}
```

## License note

This folder is a hackathon submission under the parent repo terms (Proprietary © MutagenT for the hackathon shell).
