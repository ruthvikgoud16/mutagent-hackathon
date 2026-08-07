# PRAMĀṆA — AgentSpec decision log

Design intent captured during Spec (interview / ADLC), kept durable as code evolves.
See [agentspec.mutagent.io](https://agentspec.mutagent.io/).

## D-01 · kind = MultiAgent (not single Agent)

Privacy, retrieval, and verification are separate duties. One chat agent would mix
access control with generation and blur blame in Diagnose. Members:
`privacy-agent` → `retrieval-agent` → `verify-agent`, orchestrated by `trust-orchestrator`.

## D-02 · Privacy deny short-circuits retrieval

Unauthorized actors must never trigger hybrid retrieve. Deny is a terminal workflow
node, not a soft filter after RAG.

## D-03 · Evaluate / verify is fail-closed

Answered responses require citations and confidence ≥ threshold. Missing evidence or
weak grounding → `refused`, not a helpful guess. Matches MutagenT “judge ≠ fix”
spirit at the agent boundary.

## D-04 · Redaction is a first-class privacy effect

Under-cleared actors may retrieve authorized docs but sensitive fields
(`salary_band`, secrets, etc.) are masked — `redacted_answer` vs full `answered`.

## D-05 · Target = python-cli (portable later)

Hackathon target is a deterministic Python CLI for brutal binary evals. AgentSpec
`targets[]` keeps the door open to port to Mastra / LangGraph / harness markdown
without recovering intent from code.

## D-06 · Helix extension `*pramana-trust`

Trust gate is exposed as a Helix companion skill/command so Evaluate can consume
traces, without making Evaluate itself apply fixes.

## D-07 · Non-goals kept explicit

No SSO, live SharePoint/email connectors, or regulatory certification claims in v1 —
scope is the trust spine + ≥20 eval proof.
