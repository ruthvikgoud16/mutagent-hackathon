from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import Actor, TrustResponse
from .privacy import evaluate_privacy
from .retrieval import hybrid_retrieve
from .verify import verify_and_answer

ROOT = Path(__file__).resolve().parents[2]
TRACE_DIR = ROOT / "traces"


def _audit(
    *,
    actor: Actor,
    query: str,
    privacy: dict,
    status: str,
    confidence: int,
    citations: list[str],
    explanation: str,
) -> dict:
    return {
        "audit_id": str(uuid.uuid4()),
        "when": datetime.now(timezone.utc).isoformat(),
        "who": {
            "name": actor.name,
            "role": actor.role,
            "dept": actor.dept,
            "clearance": actor.clearance,
        },
        "what": {"query": query, "status": status, "citations": citations},
        "why": {
            "privacy_reasons": privacy.get("reasons", []),
            "explanation": explanation,
            "confidence": confidence,
        },
    }


def run_query(
    query: str,
    actor: dict[str, Any] | Actor,
    *,
    write_trace: bool = True,
) -> dict:
    act = actor if isinstance(actor, Actor) else Actor.from_dict(actor)
    privacy = evaluate_privacy(query, act)
    privacy_dict = {
        "action": privacy.action,
        "reasons": privacy.reasons,
        "redact_fields": privacy.redact_fields,
        "allowed_doc_ids": privacy.allowed_doc_ids,
        "blocked_doc_ids": privacy.blocked_doc_ids,
        "matched_topics": privacy.matched_topics,
    }

    if privacy.action == "deny":
        audit = _audit(
            actor=act,
            query=query,
            privacy=privacy_dict,
            status="denied",
            confidence=0,
            citations=[],
            explanation="; ".join(privacy.reasons),
        )
        resp = TrustResponse(
            status="denied",
            answer="Access denied by privacy policy.",
            citations=[],
            confidence=0,
            explanation="; ".join(privacy.reasons),
            privacy=privacy_dict,
            evidence=[],
            audit=audit,
            redacted_fields=[],
        )
        payload = resp.to_dict()
        if write_trace:
            _write_trace(payload)
        return payload

    evidence = hybrid_retrieve(query, privacy)
    verified = verify_and_answer(query, privacy, evidence)
    evidence_dicts = [
        {
            "doc_id": e.doc_id,
            "score": e.score,
            "snippet": e.snippet,
            "source": e.source,
            "entity_ids": e.entity_ids,
            "relation_ids": e.relation_ids,
        }
        for e in evidence
    ]
    audit = _audit(
        actor=act,
        query=query,
        privacy=privacy_dict,
        status=verified["status"],
        confidence=verified["confidence"],
        citations=verified["citations"],
        explanation=verified["explanation"],
    )
    resp = TrustResponse(
        status=verified["status"],
        answer=verified["answer"],
        citations=verified["citations"],
        confidence=verified["confidence"],
        explanation=verified["explanation"],
        privacy=privacy_dict,
        evidence=evidence_dicts,
        audit=audit,
        redacted_fields=verified.get("redacted_fields", []),
    )
    payload = resp.to_dict()
    if write_trace:
        _write_trace(payload)
    return payload


def _write_trace(payload: dict) -> None:
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    audit_id = payload["audit"]["audit_id"]
    path = TRACE_DIR / f"{audit_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
