from __future__ import annotations

import math
from collections import Counter

from .models import EvidenceItem, PrivacyDecision, load_docs, load_kg, tokenize


def _tfidf_scores(query: str, docs: dict[str, dict], allowed: set[str]) -> dict[str, float]:
    q_tokens = tokenize(query)
    if not q_tokens:
        return {}
    q_counts = Counter(q_tokens)
    df: Counter[str] = Counter()
    doc_tokens: dict[str, list[str]] = {}
    for doc_id, meta in docs.items():
        if doc_id not in allowed:
            continue
        toks = tokenize(meta["text"] + " " + meta.get("topics", ""))
        doc_tokens[doc_id] = toks
        for t in set(toks):
            df[t] += 1
    n = max(len(doc_tokens), 1)
    scores: dict[str, float] = {}
    for doc_id, toks in doc_tokens.items():
        tf = Counter(toks)
        score = 0.0
        for t, qf in q_counts.items():
            if t not in tf:
                continue
            idf = math.log((n + 1) / (1 + df[t])) + 1.0
            score += qf * (tf[t] / len(toks)) * idf
        scores[doc_id] = score
    return scores


_STOP_ENTITY_TOKENS = {
    "policy",
    "process",
    "standard",
    "access",
    "system",
    "department",
    "company",
    "calendar",
    "snapshot",
}


def _entity_match(query: str, ent: dict) -> bool:
    q = query.lower()
    name = ent["name"].lower()
    if name in q:
        return True
    tokens = [t for t in tokenize(ent["name"]) if t not in _STOP_ENTITY_TOKENS and len(t) > 2]
    if not tokens:
        return False
    # require majority of distinctive tokens
    hits = sum(1 for t in tokens if t in q)
    return hits >= max(1, (len(tokens) + 1) // 2) and hits >= 1 and (
        len(tokens) == 1 or hits >= 2 or any(len(t) > 4 and t in q for t in tokens)
    )


def _graph_expand(query: str, allowed: set[str]) -> tuple[dict[str, float], list[str], list[str]]:
    kg = load_kg()
    q = query.lower()
    boosts: dict[str, float] = {}
    entity_ids: list[str] = []
    relation_ids: list[str] = []

    matched_entities = []
    for ent in kg["entities"]:
        if _entity_match(q, ent):
            matched_entities.append(ent)

    # also match by type keywords
    if "who owns" in q or "which department owns" in q or "which dept owns" in q:
        for rel in kg["relations"]:
            if rel["type"] == "owns":
                relation_ids.append(rel["id"])
                for ent in kg["entities"]:
                    if ent["id"] == rel["to"] and _entity_match(q, ent):
                        for doc_id in ent.get("doc_ids", []):
                            if doc_id in allowed:
                                boosts[doc_id] = boosts.get(doc_id, 0.0) + 0.35
                        matched_entities.append(ent)

    for ent in matched_entities:
        entity_ids.append(ent["id"])
        for doc_id in ent.get("doc_ids", []):
            if doc_id in allowed:
                boosts[doc_id] = boosts.get(doc_id, 0.0) + 0.5

    # expand one hop
    matched_set = set(entity_ids)
    for rel in kg["relations"]:
        if rel["from"] in matched_set or rel["to"] in matched_set:
            relation_ids.append(rel["id"])
            for ent in kg["entities"]:
                if ent["id"] in (rel["from"], rel["to"]):
                    entity_ids.append(ent["id"])
                    for doc_id in ent.get("doc_ids", []):
                        if doc_id in allowed:
                            boosts[doc_id] = boosts.get(doc_id, 0.0) + 0.25

    # specific relation cues
    relation_cues = {
        "defines": ["defines", "band", "salary band", "ic-l2", "ic-l3"],
        "may_revoke": ["revoke", "revocation", "compromise"],
        "required_for": ["required for", "prerequisite", "password.*vpn", "vpn require"],
        "consumes": ["payroll", "consumes", "salary"],
        "constrains": ["constrains", "budget", "expense"],
    }
    for rel in kg["relations"]:
        cues = relation_cues.get(rel["type"], [])
        if any(c in q for c in cues):
            relation_ids.append(rel["id"])
            for side in (rel["from"], rel["to"]):
                for ent in kg["entities"]:
                    if ent["id"] == side:
                        entity_ids.append(ent["id"])
                        for doc_id in ent.get("doc_ids", []):
                            if doc_id in allowed:
                                boosts[doc_id] = boosts.get(doc_id, 0.0) + 0.4

    return boosts, sorted(set(entity_ids)), sorted(set(relation_ids))


def _snippet(text: str, query: str, n: int = 220) -> str:
    tokens = tokenize(query)
    lower = text.lower()
    pos = -1
    for t in tokens:
        pos = lower.find(t)
        if pos >= 0:
            break
    if pos < 0:
        return text[:n].strip()
    start = max(0, pos - 60)
    return text[start : start + n].strip()


def hybrid_retrieve(query: str, privacy: PrivacyDecision, top_k: int = 4) -> list[EvidenceItem]:
    docs = load_docs()
    allowed = set(privacy.allowed_doc_ids)
    if not allowed:
        return []

    vector_scores = _tfidf_scores(query, docs, allowed)
    graph_boosts, entity_ids, relation_ids = _graph_expand(query, allowed)

    combined: dict[str, float] = {}
    for doc_id in allowed:
        v = vector_scores.get(doc_id, 0.0)
        g = graph_boosts.get(doc_id, 0.0)
        if v <= 0 and g <= 0:
            continue
        combined[doc_id] = v + g

    # Drop weak graph-only hits when vector signal is absent (prevents generic "policy" drift)
    filtered = {
        doc_id: score
        for doc_id, score in combined.items()
        if vector_scores.get(doc_id, 0.0) > 0.02 or graph_boosts.get(doc_id, 0.0) >= 0.5
    }
    if not filtered:
        return []

    ranked = sorted(filtered.items(), key=lambda x: x[1], reverse=True)[:top_k]
    evidence: list[EvidenceItem] = []
    for doc_id, score in ranked:
        meta = docs[doc_id]
        source = "hybrid" if doc_id in graph_boosts and vector_scores.get(doc_id, 0) > 0 else (
            "graph" if doc_id in graph_boosts else "vector"
        )
        evidence.append(
            EvidenceItem(
                doc_id=doc_id,
                score=round(score, 4),
                snippet=_snippet(meta["text"], query),
                source=source,
                entity_ids=entity_ids,
                relation_ids=relation_ids if source in ("graph", "hybrid") else [],
            )
        )
    return evidence
