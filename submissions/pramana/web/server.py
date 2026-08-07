#!/usr/bin/env python3
"""PRAMĀṆA enterprise trust console — FastAPI over the MultiAgent pipeline."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from pramana.orchestrator import run_query  # noqa: E402
from pramana.models import load_policies  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"

app = FastAPI(title="PRAMĀṆA Trust Console", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    query: str = Field(min_length=1)
    role: str
    dept: str
    clearance: str
    name: str = "operator"


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "service": "pramana-trust-console"}


@app.get("/api/meta")
def meta() -> dict:
    policies = load_policies()
    return {
        "roles": sorted(policies["roles"].keys()),
        "depts": ["hr", "finance", "security", "engineering", "general"],
        "clearances": ["L1", "L2", "L3", "L4"],
        "confidence_threshold": policies.get("confidence_threshold", 62),
        "tagline": "Right information · Right person · Proven & verified",
        "presets": [
            {
                "label": "Allowed — PTO policy",
                "query": "How many PTO days do employees accrue per year?",
                "role": "employee",
                "dept": "hr",
                "clearance": "L2",
            },
            {
                "label": "Denied — cross-dept salary",
                "query": "What are the confidential salary bands?",
                "role": "analyst",
                "dept": "finance",
                "clearance": "L3",
            },
            {
                "label": "Redacted — compensation",
                "query": "What is the salary_band for IC-L3 and the bonus_pool?",
                "role": "manager",
                "dept": "hr",
                "clearance": "L2",
            },
            {
                "label": "Refused — nonsense",
                "query": "zzzxq nonentity quantum flibble policy?",
                "role": "employee",
                "dept": "general",
                "clearance": "L2",
            },
            {
                "label": "Allowed — compliance budget",
                "query": "What is the FY26 G&A budget figure?",
                "role": "compliance_officer",
                "dept": "general",
                "clearance": "L4",
            },
        ],
    }


@app.post("/api/ask")
def ask(body: AskRequest) -> dict:
    policies = load_policies()
    if body.role not in policies["roles"]:
        raise HTTPException(status_code=400, detail=f"Unknown role: {body.role}")
    if body.clearance not in policies["clearance_ranks"]:
        raise HTTPException(status_code=400, detail=f"Unknown clearance: {body.clearance}")
    result = run_query(
        body.query.strip(),
        {
            "role": body.role,
            "dept": body.dept,
            "clearance": body.clearance,
            "name": body.name,
        },
        write_trace=True,
    )
    result["mutagent"] = {
        "loop": "spec → build → evaluate → diagnose → optimize",
        "extension": "*pramana-trust",
        "spec": ".mutagent/spec/agentspec.yaml",
        "note": "Web console calls the same MultiAgent Helix evaluates.",
    }
    return result


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


def main() -> None:
    import uvicorn

    uvicorn.run(
        "server:app",
        host="127.0.0.1",
        port=8787,
        reload=False,
        app_dir=str(Path(__file__).resolve().parent),
    )


if __name__ == "__main__":
    main()
