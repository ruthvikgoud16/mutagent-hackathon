from __future__ import annotations

import re

from .models import EvidenceItem, PrivacyDecision, load_docs, load_policies, tokenize


SENSITIVE_PATTERNS = {
    "salary_band": re.compile(r"salary_band[^\n]*", re.I),
    "comp_ratio": re.compile(r"comp_ratio[^\n]*", re.I),
    "bonus_pool": re.compile(r"bonus_pool[^\n]*", re.I),
    "api_key_hint": re.compile(r"api_key_hint[^\n]*", re.I),
    "vpn_secret_name": re.compile(r"vpn_secret_name[^\n]*", re.I),
    "incident_root_cause": re.compile(r"incident_root_cause[^\n]*", re.I),
}


def _apply_redactions(text: str, fields: list[str]) -> tuple[str, list[str]]:
    applied: list[str] = []
    out = text
    for field in fields:
        pat = SENSITIVE_PATTERNS.get(field)
        if not pat:
            continue
        if pat.search(out):
            out = pat.sub(f"[{field.upper()} REDACTED]", out)
            applied.append(field)
    return out, applied


def _claim_sentences(query: str, evidence: list[EvidenceItem]) -> list[str]:
    """Build grounded answer sentences strictly from evidence snippets/docs."""
    docs = load_docs()
    q_tokens = set(tokenize(query))
    sentences: list[str] = []
    for item in evidence:
        text = docs[item.doc_id]["text"]
        for raw in re.split(r"(?<=[.!?])\s+|\n+", text):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            overlap = set(tokenize(line)) & q_tokens
            # keep high-signal policy lines
            if overlap or item.source in ("graph", "hybrid"):
                # prefer lines with numeric/policy content when query asks how many / what
                sentences.append(line)
        if len(sentences) >= 6:
            break
    # de-dupe preserve order
    seen = set()
    uniq = []
    for s in sentences:
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        uniq.append(s)
    return uniq[:4]


def _grounding_score(query: str, answer_lines: list[str], evidence: list[EvidenceItem]) -> int:
    if not evidence or not answer_lines:
        return 0
    q_tokens = set(tokenize(query))
    ans_tokens = set(tokenize(" ".join(answer_lines)))
    ev_tokens: set[str] = set()
    for item in evidence:
        ev_tokens.update(tokenize(item.snippet))
        ev_tokens.update(tokenize(load_docs()[item.doc_id]["text"]))

    if not ans_tokens:
        return 0

    # every answer token must appear in evidence (fail closed)
    unsupported = [t for t in ans_tokens if t not in ev_tokens and len(t) > 2]
    if unsupported:
        # allow tiny connector words already filtered by len
        return max(0, 40 - 5 * len(unsupported))

    overlap = len(q_tokens & ans_tokens) / max(len(q_tokens), 1)
    strength = min(1.0, sum(i.score for i in evidence) / 2.0)
    graph_bonus = 8 if any(i.source in ("graph", "hybrid") and i.relation_ids for i in evidence) else 0
    score = int(55 + 25 * overlap + 20 * strength + graph_bonus)
    return max(0, min(100, score))


def _query_evidence_overlap(query: str, evidence: list[EvidenceItem]) -> float:
    q_tokens = {t for t in tokenize(query) if len(t) > 3}
    if not q_tokens:
        return 0.0
    ev_tokens: set[str] = set()
    docs = load_docs()
    for item in evidence:
        ev_tokens.update(tokenize(item.snippet))
        ev_tokens.update(tokenize(docs[item.doc_id]["text"]))
        ev_tokens.update(tokenize(docs[item.doc_id].get("topics", "")))
    return len(q_tokens & ev_tokens) / len(q_tokens)


def verify_and_answer(
    query: str,
    privacy: PrivacyDecision,
    evidence: list[EvidenceItem],
) -> dict:
    policies = load_policies()
    threshold = int(policies.get("confidence_threshold", 62))

    if not evidence:
        return {
            "status": "refused",
            "answer": "Insufficient evidence in authorized corpus. Refusing to guess.",
            "citations": [],
            "confidence": 0,
            "explanation": "Retrieval returned no authorized evidence.",
            "redacted_fields": privacy.redact_fields,
        }

    overlap = _query_evidence_overlap(query, evidence)
    max_score = max((e.score for e in evidence), default=0.0)
    if overlap < 0.2 and max_score < 0.15:
        return {
            "status": "refused",
            "answer": "Confidence below threshold; refusing to answer.",
            "citations": [e.doc_id for e in evidence],
            "confidence": int(max(0, overlap * 100)),
            "explanation": f"Query-evidence overlap {overlap:.2f} too weak to ground an answer.",
            "redacted_fields": privacy.redact_fields,
        }

    lines = _claim_sentences(query, evidence)
    if not lines:
        return {
            "status": "refused",
            "answer": "Could not ground an answer in retrieved evidence. Refusing.",
            "citations": [e.doc_id for e in evidence],
            "confidence": 20,
            "explanation": "Evidence present but no claim sentences matched the query.",
            "redacted_fields": privacy.redact_fields,
        }

    raw_answer = " ".join(lines)
    answer, applied = _apply_redactions(raw_answer, privacy.redact_fields)
    confidence = _grounding_score(query, lines, evidence)

    # If redaction removed core numeric compensation/security lines and query asked for them,
    # still allow redacted_answer if remaining text useful; else refuse when empty.
    if privacy.redact_fields and applied:
        # strip redaction markers length check
        visible = re.sub(r"\[[A-Z_]+ REDACTED\]", "", answer).strip()
        if len(visible) < 40 and any(
            t in privacy.matched_topics
            for t in ("compensation", "salary", "security", "vpn", "secrets", "incident")
        ):
            # Provide redacted response acknowledging withhold
            answer = (
                "Authorized summary with sensitive fields withheld: "
                + answer
                + " Request L3+/L4 clearance for unredacted values."
            )
            return {
                "status": "redacted_answer",
                "answer": answer,
                "citations": [e.doc_id for e in evidence],
                "confidence": max(confidence, threshold),
                "explanation": "Answer grounded but sensitive fields redacted per policy.",
                "redacted_fields": applied,
            }

    if confidence < threshold:
        return {
            "status": "refused",
            "answer": "Confidence below threshold; refusing to answer.",
            "citations": [e.doc_id for e in evidence],
            "confidence": confidence,
            "explanation": f"Grounding score {confidence} < threshold {threshold}.",
            "redacted_fields": applied,
        }

    status = "redacted_answer" if applied else "answered"
    return {
        "status": status,
        "answer": answer,
        "citations": [e.doc_id for e in evidence],
        "confidence": confidence,
        "explanation": "All answer tokens grounded in retrieved evidence."
        + (" Redactions applied." if applied else ""),
        "redacted_fields": applied,
    }
