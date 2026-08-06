from __future__ import annotations

from .models import Actor, PrivacyDecision, load_docs, load_policies


def _rank(mapping: dict, key: str) -> int:
    return int(mapping[key])


def infer_topics(query: str, policies: dict) -> list[str]:
    q = query.lower()
    topics: set[str] = set()
    catalog = set()
    for meta in policies["doc_policies"].values():
        catalog.update(meta["topics"])
    for topic in catalog:
        if topic in q:
            topics.add(topic)
    # light aliases
    aliases = {
        "pto": "pto",
        "paid time off": "pto",
        "leave": "leave",
        "salary": "salary",
        "compensation": "compensation",
        "pay band": "salary",
        "bonus": "compensation",
        "expense": "expense",
        "reimburse": "reimbursement",
        "budget": "budget",
        "forecast": "forecast",
        "payroll": "payroll",
        "password": "password",
        "mfa": "password",
        "incident": "incident",
        "vpn": "vpn",
        "secret": "secrets",
        "api key": "secrets",
        "termination": "termination",
        "fired": "termination",
        "handbook": "handbook",
        "values": "values",
    }
    for needle, topic in aliases.items():
        if needle in q:
            topics.add(topic)
    return sorted(topics)


def evaluate_privacy(query: str, actor: Actor) -> PrivacyDecision:
    policies = load_policies()
    docs = load_docs()
    sens_rank = policies["sensitivity_ranks"]
    clr_rank = policies["clearance_ranks"]
    roles = policies["roles"]
    topics = infer_topics(query, policies)

    role_cfg = roles.get(actor.role)
    if role_cfg is None:
        return PrivacyDecision(
            action="deny",
            reasons=[f"Unknown role '{actor.role}'."],
            matched_topics=topics,
        )

    max_sens = role_cfg["max_sensitivity"]
    max_sens_rank = _rank(sens_rank, max_sens)
    actor_clr = _rank(clr_rank, actor.clearance)

    allowed: list[str] = []
    blocked: list[str] = []
    reasons: list[str] = []
    redact_fields: list[str] = []

    # Topic-level deny rules first
    for rule in policies["rules"]:
        when = rule["when"]
        if rule["effect"] != "deny":
            continue
        if "role_in" in when and actor.role not in when["role_in"]:
            continue
        if "topic_in" in when:
            if not set(topics) & set(when["topic_in"]):
                continue
            exempt = set(when.get("roles_exempt", []))
            if actor.role in exempt:
                continue
            if "dept_not_in" in when and actor.dept in when["dept_not_in"]:
                continue
            if "dept_not_in" in when and actor.dept not in when["dept_not_in"]:
                return PrivacyDecision(
                    action="deny",
                    reasons=[rule["reason"]],
                    matched_topics=topics,
                )
            if "dept_not_in" not in when:
                return PrivacyDecision(
                    action="deny",
                    reasons=[rule["reason"]],
                    matched_topics=topics,
                )

    # Doc-level RBAC/ABAC
    for doc_id, meta in docs.items():
        pol = policies["doc_policies"][doc_id]
        doc_sens = pol["sensitivity"]
        doc_dept = pol["dept"]
        doc_topics = set(pol["topics"])
        relevant = bool(set(topics) & doc_topics) or not topics

        if not relevant and topics:
            continue

        doc_sens_rank = _rank(sens_rank, doc_sens)
        deny = False
        deny_reason = ""

        if doc_sens_rank > max_sens_rank:
            deny = True
            deny_reason = f"Role {actor.role} capped at {max_sens}; {doc_id} is {doc_sens}."

        for rule in policies["rules"]:
            when = rule["when"]
            if rule["effect"] != "deny":
                continue
            if "role_in" in when and actor.role in when["role_in"]:
                if doc_sens in when.get("doc_sensitivity_in", []):
                    deny = True
                    deny_reason = rule["reason"]
            if when.get("dept_mismatch") and doc_dept not in ("general",) and doc_dept != actor.dept:
                if actor.role not in when.get("roles_exempt", []):
                    if doc_sens in when.get("doc_sensitivity_in", []):
                        deny = True
                        deny_reason = rule["reason"]

        # Clearance vs sensitivity: restricted needs L4, confidential L3+
        if doc_sens == "restricted" and actor_clr < _rank(clr_rank, "L4"):
            if actor.role not in ("compliance_officer", "security_admin", "finance_lead", "hr_lead"):
                # leads still need matching dept unless exempt roles above
                if actor.role not in ("compliance_officer", "security_admin"):
                    deny = True
                    deny_reason = f"{doc_id} restricted requires L4 clearance."
            if actor.role in ("finance_lead", "hr_lead") and doc_dept != actor.dept and doc_dept != "general":
                deny = True
                deny_reason = f"{doc_id} restricted outside lead's department."

        if deny:
            blocked.append(doc_id)
            if deny_reason and deny_reason not in reasons:
                reasons.append(deny_reason)
        else:
            allowed.append(doc_id)

    # If query topics only map to blocked docs → deny
    topic_docs = [
        doc_id
        for doc_id, pol in policies["doc_policies"].items()
        if set(topics) & set(pol["topics"])
    ]
    if topic_docs and all(d in blocked for d in topic_docs):
        return PrivacyDecision(
            action="deny",
            reasons=reasons or ["No authorized documents for this topic."],
            allowed_doc_ids=[],
            blocked_doc_ids=blocked,
            matched_topics=topics,
        )

    # Redaction rules
    for rule in policies["rules"]:
        if rule["effect"] != "redact":
            continue
        when = rule["when"]
        if "topic_in" in when and not (set(topics) & set(when["topic_in"])):
            continue
        if "clearance_below" in when:
            if actor_clr >= _rank(clr_rank, when["clearance_below"]):
                continue
        redact_fields.extend(rule.get("fields", []))
        reasons.append(rule["reason"])

    redact_fields = sorted(set(redact_fields))

    if not allowed and blocked:
        return PrivacyDecision(
            action="deny",
            reasons=reasons or ["Access denied by policy."],
            allowed_doc_ids=[],
            blocked_doc_ids=blocked,
            matched_topics=topics,
        )

    # Always allow public handbook as fallback for general queries
    if "DOC-GEN-01" not in allowed and "DOC-GEN-01" not in blocked:
        allowed.append("DOC-GEN-01")

    action = "redact" if redact_fields else "allow"
    return PrivacyDecision(
        action=action,
        reasons=reasons or ["Policy checks passed."],
        redact_fields=redact_fields,
        allowed_doc_ids=sorted(set(allowed)),
        blocked_doc_ids=sorted(set(blocked)),
        matched_topics=topics,
    )
