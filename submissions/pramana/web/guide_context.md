# PRAMĀṆA — architecture brief (for the Gemini guide)

PRAMĀṆA is a Mutagent hackathon MultiAgent: **privacy → hybrid retrieve → verify-or-refuse**.

## One job
Answer enterprise questions only when (1) the actor is allowed (RBAC/ABAC) and (2) every claim is grounded in retrieved evidence above confidence threshold. Otherwise deny / redact / refuse (fail closed). Every run emits an audit event.

## Pipeline
1. **PrivacyAgent** — role/dept/clearance vs `corpus/policies.json`; allow | redact | deny
2. **RetrievalAgent** — TF-IDF vector + JSON knowledge graph (`corpus/kg.json` + docs)
3. **VerifyAgent** — bind claims to evidence; confidence score; cite or refuse
4. Output — status, answer, citations, confidence, explanation, privacy, audit

## Layout
- `.mutagent/spec/agentspec.yaml` — durable design intent
- `agent/pramana/` — privacy, retrieval, verify, orchestrator
- `eval/cases.json` — 30 binary cases; `eval/run_eval.py` → scorecard (30/30 SHIP)
- `helix/pramana-trust` — Helix `*pramana-trust` extension
- `web/` — FastAPI trust console + voice orb (trust gate) + this architecture guide
- `traces/` + `transcripts/` — Helix/eval evidence

## Helix / ADLC
Stages: spec → build → evaluate → diagnose → optimize.  
Config: `.mutagent/config.yaml` (local-jsonl sources, user-framework judge, BYOK credential refs).  
BYOK via Pi/Helix `/login` (OpenRouter / Anthropic / Groq) — not Mutagent cloud LLM.

## Web surfaces (do not confuse)
- **Trust gate** (`/api/ask`) — identity-gated enterprise Q&A over the corpus
- **Architecture guide** (`/api/guide/ask`) — Gemini explains the *project* (how it works), not corporate secrets

## Demo facts
- Proof bar: ≥20 evals — we ship 30/30
- PR: mutagent-io/mutagent-hackathon #7 under `submissions/pramana/`
- Voice trust orb uses browser STT/TTS into `/api/ask`
- Guide voice uses browser STT/TTS into `/api/guide/ask` (Gemini)
