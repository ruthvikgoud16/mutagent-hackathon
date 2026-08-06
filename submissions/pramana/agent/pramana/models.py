from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "corpus"
DOCS = CORPUS / "docs"


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_policies() -> dict:
    return load_json(CORPUS / "policies.json")


def load_kg() -> dict:
    return load_json(CORPUS / "kg.json")


def load_docs() -> dict[str, dict]:
    docs: dict[str, dict] = {}
    for path in sorted(DOCS.glob("DOC-*.md")):
        text = path.read_text(encoding="utf-8")
        meta: dict[str, str] = {"id": path.stem, "path": str(path)}
        body_lines: list[str] = []
        for line in text.splitlines():
            if ":" in line and line.split(":", 1)[0].strip() in {
                "sensitivity",
                "dept",
                "topics",
            }:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()
            else:
                body_lines.append(line)
        meta["text"] = "\n".join(body_lines).strip()
        meta["topics_list"] = [t.strip() for t in meta.get("topics", "").split(",") if t.strip()]
        docs[path.stem] = meta
    return docs


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


@dataclass
class Actor:
    role: str
    dept: str
    clearance: str
    name: str = "actor"

    @classmethod
    def from_dict(cls, data: dict) -> "Actor":
        return cls(
            role=data["role"],
            dept=data["dept"],
            clearance=data["clearance"],
            name=data.get("name", "actor"),
        )


@dataclass
class PrivacyDecision:
    action: str  # allow | redact | deny
    reasons: list[str] = field(default_factory=list)
    redact_fields: list[str] = field(default_factory=list)
    allowed_doc_ids: list[str] = field(default_factory=list)
    blocked_doc_ids: list[str] = field(default_factory=list)
    matched_topics: list[str] = field(default_factory=list)


@dataclass
class EvidenceItem:
    doc_id: str
    score: float
    snippet: str
    source: str  # vector | graph | hybrid
    entity_ids: list[str] = field(default_factory=list)
    relation_ids: list[str] = field(default_factory=list)


@dataclass
class TrustResponse:
    status: str  # answered | denied | refused | redacted_answer
    answer: str
    citations: list[str]
    confidence: int
    explanation: str
    privacy: dict
    evidence: list[dict]
    audit: dict
    redacted_fields: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "answer": self.answer,
            "citations": self.citations,
            "confidence": self.confidence,
            "explanation": self.explanation,
            "privacy": self.privacy,
            "evidence": self.evidence,
            "audit": self.audit,
            "redacted_fields": self.redacted_fields,
        }
