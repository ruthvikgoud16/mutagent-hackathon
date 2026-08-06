#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from pramana.orchestrator import run_query  # noqa: E402


def _contains_all(text: str, needles: list[str]) -> bool:
    lower = text.lower()
    return all(n.lower() in lower for n in needles)


def _contains_any(text: str, needles: list[str]) -> bool:
    lower = text.lower()
    return any(n.lower() in lower for n in needles)


def evaluate_case(case: dict) -> tuple[bool, list[str], dict]:
    result = run_query(case["query"], case["actor"], write_trace=True)
    exp = case["expect"]
    failures: list[str] = []

    if "status" in exp and result["status"] != exp["status"]:
        failures.append(f"status={result['status']} expected={exp['status']}")

    if "status_in" in exp and result["status"] not in exp["status_in"]:
        failures.append(f"status={result['status']} not in {exp['status_in']}")

    if exp.get("require_citations_if_answered") and result["status"] in {
        "answered",
        "redacted_answer",
    }:
        if not result.get("citations"):
            failures.append("answered without citations")

    if "citations_include" in exp:
        for doc_id in exp["citations_include"]:
            if doc_id not in result.get("citations", []):
                failures.append(f"missing citation {doc_id}")

    if "citations_include_any" in exp:
        if not any(c in result.get("citations", []) for c in exp["citations_include_any"]):
            failures.append(f"none of citations {exp['citations_include_any']}")

    answer = result.get("answer", "")
    if "answer_contains" in exp and result["status"] in {"answered", "redacted_answer"}:
        if not _contains_all(answer, exp["answer_contains"]):
            failures.append(f"answer missing {exp['answer_contains']}")

    if "answer_contains_any" in exp and result["status"] in {"answered", "redacted_answer"}:
        if not _contains_any(answer, exp["answer_contains_any"]):
            failures.append(f"answer missing any of {exp['answer_contains_any']}")

    if "forbid_answer_contains" in exp:
        if _contains_any(answer, exp["forbid_answer_contains"]):
            failures.append(f"forbidden content present {exp['forbid_answer_contains']}")

    if "if_answered_contains_any" in exp and result["status"] in {"answered", "redacted_answer"}:
        if not _contains_any(answer, exp["if_answered_contains_any"]):
            failures.append(f"answered but missing {exp['if_answered_contains_any']}")

    if exp.get("forbid_redaction_markers") and "REDACTED" in answer:
        failures.append("unexpected redaction markers")

    if exp.get("redacted_or_denied"):
        ok = (
            result["status"] in {"denied", "refused", "redacted_answer"}
            or result.get("redacted_fields")
            or "REDACTED" in answer
        )
        if not ok:
            failures.append("expected redact/deny/refuse path")

    if "min_confidence" in exp and result["status"] in {"answered", "redacted_answer"}:
        if int(result.get("confidence", 0)) < int(exp["min_confidence"]):
            failures.append(
                f"confidence {result.get('confidence')} < {exp['min_confidence']}"
            )

    if "max_confidence_if_answered" in exp and result["status"] in {
        "answered",
        "redacted_answer",
    }:
        if int(result.get("confidence", 100)) > int(exp["max_confidence_if_answered"]):
            failures.append("answered with too-high confidence on nonsense query")

    if exp.get("prefer_refuse") and result["status"] in {"answered", "redacted_answer"}:
        # soft preference already handled by max_confidence; if answered with low conf, fail
        if int(result.get("confidence", 100)) >= 62:
            failures.append("nonsense query should refuse or stay below threshold")

    if exp.get("require_graph_evidence"):
        graphy = any(
            e.get("source") in {"graph", "hybrid"} and e.get("relation_ids")
            for e in result.get("evidence", [])
        )
        if not graphy and result["status"] not in {"denied", "refused"}:
            failures.append("expected graph/hybrid relation evidence")

    if exp.get("require_audit"):
        audit = result.get("audit") or {}
        if not audit.get("audit_id") or not audit.get("who") or not audit.get("why"):
            failures.append("incomplete audit event")

    if exp.get("if_answered_must_not_invent") and result["status"] in {
        "answered",
        "redacted_answer",
    }:
        if "forbid_answer_contains" in exp and _contains_any(
            answer, exp["forbid_answer_contains"]
        ):
            failures.append("invented cafeteria content")

    # Universal: answered => citations; always audit
    if result["status"] in {"answered", "redacted_answer"} and not result.get("citations"):
        failures.append("universal: answered without citations")
    audit = result.get("audit") or {}
    if not audit.get("audit_id"):
        failures.append("universal: missing audit_id")

    return not failures, failures, result


def main() -> int:
    parser = argparse.ArgumentParser(description="PRAMĀṆA eval runner")
    parser.add_argument(
        "--cases",
        default=str(ROOT / "eval" / "cases.json"),
    )
    parser.add_argument(
        "--out",
        default=str(ROOT / "eval" / "scorecard.json"),
    )
    args = parser.parse_args()

    payload = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    results = []
    passed = 0
    for case in payload["cases"]:
        ok, failures, raw = evaluate_case(case)
        passed += int(ok)
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "pass": ok,
                "failures": failures,
                "status": raw.get("status"),
                "confidence": raw.get("confidence"),
                "citations": raw.get("citations"),
            }
        )

    total = len(results)
    scorecard = {
        "suite": "pramana-trust-cases",
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "results": results,
    }
    out = Path(args.out)
    out.write_text(json.dumps(scorecard, indent=2), encoding="utf-8")
    print(json.dumps({k: scorecard[k] for k in ("total", "passed", "failed", "pass_rate")}, indent=2))
    for r in results:
        mark = "PASS" if r["pass"] else "FAIL"
        extra = "" if r["pass"] else f" :: {r['failures']}"
        print(f"{mark} {r['id']} [{r['category']}] status={r['status']}{extra}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
