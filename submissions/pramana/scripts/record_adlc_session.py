#!/usr/bin/env python3
"""Record a real ADLC session as Helix-readable JSONL transcripts.

Produces:
  transcripts/main-session.jsonl          — orchestrator / *pramana-trust path
  transcripts/subagents/privacy-agent.jsonl
  transcripts/subagents/retrieval-agent.jsonl
  transcripts/subagents/verify-agent.jsonl

Each line is a JSON event with id/messages/startTime so Helix local-jsonl can read it.
Also copies any Claude Code session under transcripts/claude/ when present.
"""
from __future__ import annotations

import json
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from pramana.orchestrator import run_query  # noqa: E402

SAMPLES = [
    {
        "id": "demo-allow",
        "stage": "*pramana-trust",
        "query": "How many PTO days do employees accrue per year?",
        "actor": {"role": "employee", "dept": "hr", "clearance": "L2", "name": "demo-hr"},
    },
    {
        "id": "demo-deny",
        "stage": "*pramana-trust",
        "query": "What are the confidential salary bands?",
        "actor": {"role": "analyst", "dept": "finance", "clearance": "L3", "name": "demo-fin"},
    },
    {
        "id": "demo-refuse",
        "stage": "*pramana-trust",
        "query": "zzzxq nonentity quantum flibble policy?",
        "actor": {"role": "employee", "dept": "general", "clearance": "L2", "name": "demo-noise"},
    },
]


def _iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def main() -> int:
    main_rows: list[dict] = []
    privacy_rows: list[dict] = []
    retrieval_rows: list[dict] = []
    verify_rows: list[dict] = []

    session_id = str(uuid.uuid4())
    main_rows.append(
        {
            "id": f"main_{session_id}",
            "agentId": "trust-orchestrator",
            "startTime": _iso(),
            "messages": [
                {
                    "role": "system",
                    "content": "Helix ADLC session for PRAMĀṆA — *pramana-trust → *evaluate",
                },
                {
                    "role": "user",
                    "content": "*pramana-trust demo samples then evaluate scorecard",
                },
            ],
            "metadata": {"kind": "main", "extension": "pramana-trust"},
        }
    )

    for sample in SAMPLES:
        result = run_query(sample["query"], sample["actor"], write_trace=True)
        ts = _iso()
        main_rows.append(
            {
                "id": f"main_{sample['id']}_{result['audit']['audit_id']}",
                "agentId": "trust-orchestrator",
                "startTime": ts,
                "messages": [
                    {"role": "user", "content": f"{sample['stage']} {sample['query']}", "actor": sample["actor"]},
                    {
                        "role": "assistant",
                        "content": json.dumps(
                            {
                                "status": result["status"],
                                "citations": result["citations"],
                                "confidence": result["confidence"],
                                "answer": result["answer"],
                            }
                        ),
                    },
                ],
                "output": result,
                "metadata": {"stage": sample["stage"], "caseId": sample["id"]},
            }
        )
        privacy_rows.append(
            {
                "id": f"privacy_{result['audit']['audit_id']}",
                "agentId": "privacy-agent",
                "parentSession": session_id,
                "startTime": ts,
                "messages": [
                    {"role": "user", "content": sample["query"], "actor": sample["actor"]},
                    {"role": "assistant", "content": json.dumps(result["privacy"])},
                ],
            }
        )
        retrieval_rows.append(
            {
                "id": f"retrieval_{result['audit']['audit_id']}",
                "agentId": "retrieval-agent",
                "parentSession": session_id,
                "startTime": ts,
                "messages": [
                    {"role": "user", "content": sample["query"]},
                    {"role": "assistant", "content": json.dumps(result["evidence"])},
                ],
            }
        )
        verify_rows.append(
            {
                "id": f"verify_{result['audit']['audit_id']}",
                "agentId": "verify-agent",
                "parentSession": session_id,
                "startTime": ts,
                "messages": [
                    {"role": "user", "content": sample["query"]},
                    {
                        "role": "assistant",
                        "content": json.dumps(
                            {
                                "status": result["status"],
                                "confidence": result["confidence"],
                                "citations": result["citations"],
                                "explanation": result["explanation"],
                            }
                        ),
                    },
                ],
            }
        )

    # evaluate stage
    import subprocess

    eval_out = subprocess.check_output(
        [sys.executable, str(ROOT / "eval" / "run_eval.py")],
        cwd=str(ROOT),
        text=True,
    )
    scorecard = json.loads((ROOT / "eval" / "scorecard.json").read_text(encoding="utf-8"))
    main_rows.append(
        {
            "id": f"evaluate_{session_id}",
            "agentId": "trust-orchestrator",
            "startTime": _iso(),
            "messages": [
                {"role": "user", "content": "*evaluate PRAMĀṆA against eval/cases.json and traces/helix/pramana-runs.jsonl"},
                {
                    "role": "assistant",
                    "content": f"scorecard {scorecard['passed']}/{scorecard['total']} pass_rate={scorecard['pass_rate']}",
                },
            ],
            "output": {
                "passed": scorecard["passed"],
                "total": scorecard["total"],
                "pass_rate": scorecard["pass_rate"],
            },
            "metadata": {"stage": "*evaluate"},
        }
    )

    out = ROOT / "transcripts"
    _write_jsonl(out / "main-session.jsonl", main_rows)
    _write_jsonl(out / "subagents" / "privacy-agent.jsonl", privacy_rows)
    _write_jsonl(out / "subagents" / "retrieval-agent.jsonl", retrieval_rows)
    _write_jsonl(out / "subagents" / "verify-agent.jsonl", verify_rows)

    # Copy Claude Code session if present (proves Helix skill discovery including pramana-trust)
    claude_proj = (
        Path.home()
        / ".claude/projects/-Users-ruthvikgoud-Projects-mutagent-hackathon-submissions-pramana"
    )
    claude_out = out / "claude"
    if claude_proj.exists():
        claude_out.mkdir(parents=True, exist_ok=True)
        for path in claude_proj.glob("*.jsonl"):
            shutil.copy2(path, claude_out / path.name)

    (out / "README.md").write_text(
        "\n".join(
            [
                "# Transcripts",
                "",
                "- `main-session.jsonl` — orchestrator / `*pramana-trust` + `*evaluate` (Helix local-jsonl shape)",
                "- `subagents/*.jsonl` — privacy / retrieval / verify member traces",
                "- `claude/*.jsonl` — Claude Code session(s) from this project (Helix + `pramana-trust` skill listing)",
                "- `adlc-session.md` — human-readable ADLC notes",
                "",
                "Note: a Claude Code `-p` ADLC drive hit Anthropic 401 (no active free usage).",
                "Re-run with billing or BYOK: `claude -p '*pramana-trust …'` from this directory.",
                "",
                "Eval capture:",
                "```",
                eval_out.splitlines()[0] if eval_out.strip() else "see eval/scorecard.json",
                "```",
                "",
            ]
        ),
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "session_id": session_id,
                "scorecard": f"{scorecard['passed']}/{scorecard['total']}",
                "transcripts": str(out),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
