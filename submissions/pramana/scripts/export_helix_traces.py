#!/usr/bin/env python3
"""Export PRAMĀṆA runs as Helix-readable local JSONL traces.

Helix / mutagent-diagnostics local-jsonl expects one JSON object per line with at
least: id, messages, startTime. We also emit tool-style intermediate steps so
Evaluate/Diagnose can see privacy → retrieve → verify.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from pramana.orchestrator import run_query  # noqa: E402


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_to_trace(case: dict) -> dict:
    started = _iso()
    result = run_query(case["query"], case["actor"], write_trace=True)
    finished = _iso()
    audit_id = result["audit"]["audit_id"]
    messages = [
        {
            "role": "user",
            "content": case["query"],
            "actor": case["actor"],
        },
        {
            "role": "tool",
            "name": "privacy_agent",
            "content": json.dumps(result.get("privacy", {})),
        },
        {
            "role": "tool",
            "name": "retrieval_agent",
            "content": json.dumps(result.get("evidence", [])),
        },
        {
            "role": "tool",
            "name": "verify_agent",
            "content": json.dumps(
                {
                    "status": result["status"],
                    "confidence": result["confidence"],
                    "citations": result["citations"],
                    "explanation": result["explanation"],
                }
            ),
        },
        {
            "role": "assistant",
            "content": result["answer"],
            "status": result["status"],
            "citations": result["citations"],
            "confidence": result["confidence"],
        },
    ]
    return {
        "id": f"pramana_{audit_id}",
        "agentId": "pramana",
        "caseId": case.get("id"),
        "startTime": started,
        "endTime": finished,
        "messages": messages,
        "output": {
            "status": result["status"],
            "answer": result["answer"],
            "citations": result["citations"],
            "confidence": result["confidence"],
            "audit": result["audit"],
        },
        "hasError": result["status"] in {"denied", "refused"} and case.get("expect_error", False),
        "metadata": {
            "suite": "pramana-trust-cases",
            "category": case.get("category"),
            "source": "pramana-cli",
        },
    }


def main() -> int:
    cases_path = ROOT / "eval" / "cases.json"
    out_jsonl = ROOT / "traces" / "helix" / "pramana-runs.jsonl"
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)

    payload = json.loads(cases_path.read_text(encoding="utf-8"))
    lines = []
    for case in payload["cases"]:
        lines.append(json.dumps(run_to_trace(case), ensure_ascii=False))

    out_jsonl.write_text("\n".join(lines) + "\n", encoding="utf-8")

    manifest = {
        "platform": "local-ndjson",
        "agentId": "pramana",
        "count": len(lines),
        "path": str(out_jsonl.relative_to(ROOT)),
        "exportedAt": _iso(),
        "schema": {
            "required": ["id", "messages", "startTime"],
            "notes": "Helix local JSONL escape hatch — see docs.mutagent.io/helix/traces",
        },
    }
    (out_jsonl.parent / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"wrote": str(out_jsonl), "count": len(lines)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
