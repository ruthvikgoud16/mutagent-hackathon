#!/usr/bin/env python3
"""PRAMĀṆA enterprise trust console — FastAPI over the MultiAgent pipeline."""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))

from pramana.orchestrator import run_query  # noqa: E402
from pramana.models import load_policies  # noqa: E402

STATIC = Path(__file__).resolve().parent / "static"

# Optional local secrets (never committed)
_ENV_LOCAL = ROOT / ".env.local"
if _ENV_LOCAL.exists():
    for _line in _ENV_LOCAL.read_text().splitlines():
        if "=" in _line and not _line.strip().startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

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


class GuideAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def _guide_context() -> str:
    path = Path(__file__).resolve().parent / "guide_context.md"
    readme = ROOT / "README.md"
    chunks: list[str] = []
    if path.exists():
        chunks.append(path.read_text()[:8000])
    if readme.exists():
        chunks.append("## README excerpt\n" + readme.read_text()[:6000])
    return "\n\n".join(chunks) if chunks else "PRAMĀṆA trust MultiAgent."


def _gemini_key() -> str:
    return (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )


def _gemini_answer(question: str) -> dict:
    key = _gemini_key()
    if not key:
        raise HTTPException(
            status_code=503,
            detail="Add GEMINI_API_KEY to submissions/pramana/.env.local then restart the web server.",
        )
    model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    system = (
        "You are the PRAMĀṆA architecture guide for a Mutagent hackathon demo. "
        "Answer ONLY about this project: pipeline, AgentSpec, Helix/ADLC, evals, web console, "
        "voice features, and how to run it. Be concise and spoken-friendly (2–6 short sentences). "
        "If asked for corporate salary/VPN secrets from the demo corpus, refuse and say that "
        "belongs to the trust gate (/api/ask), not this guide. Never invent files that are not "
        "in the brief."
    )
    payload = {
        "system_instruction": {"parts": [{"text": system}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            f"Project brief:\n{_guide_context()}\n\n"
                            f"User question: {question.strip()}"
                        )
                    }
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.4,
            "maxOutputTokens": 512,
        },
    }
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={key}"
    )
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "PramanaGuide/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:500]
        raise HTTPException(status_code=502, detail=f"Gemini error: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Gemini failed: {exc}") from exc

    parts = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [])
    )
    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not text:
        raise HTTPException(status_code=502, detail="Empty Gemini response")
    return {"answer": text, "engine": "gemini", "model": model}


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
        "speech": {
            "browser_stt": True,
            "browser_tts": True,
            "groq_whisper": bool(os.environ.get("GROQ_API_KEY")),
            "flow": "speech → privacy → retrieve → verify → speech",
        },
        "guide": {
            "engine": "gemini",
            "ready": bool(
                os.environ.get("GEMINI_API_KEY", "").strip()
                or os.environ.get("GOOGLE_API_KEY", "").strip()
            ),
            "model": "gemini-2.0-flash",
            "purpose": "Architecture Q&A about PRAMĀṆA (not the trust corpus)",
        },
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


@app.post("/api/speech/transcribe")
async def speech_transcribe(audio: UploadFile = File(...)) -> dict:
    """Optional Groq Whisper fallback when browser SpeechRecognition is unavailable."""
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=503,
            detail="GROQ_API_KEY not set — use Chrome Web Speech, or add Groq for Whisper.",
        )
    raw = await audio.read()
    if not raw or len(raw) < 200:
        raise HTTPException(status_code=400, detail="Empty audio upload")
    if len(raw) > 12_000_000:
        raise HTTPException(status_code=400, detail="Audio too large")

    boundary = "----PramanaSpeechBoundary"
    filename = audio.filename or "utterance.webm"
    content_type = audio.content_type or "audio/webm"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + raw + (
        f"\r\n--{boundary}\r\n"
        f'Content-Disposition: form-data; name="model"\r\n\r\n'
        f"whisper-large-v3-turbo\r\n"
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="response_format"\r\n\r\n'
        f"json\r\n"
        f"--{boundary}--\r\n"
    ).encode()

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/audio/transcriptions",
        data=body,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "Mozilla/5.0 PramanaTrustConsole",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()[:400]
        raise HTTPException(status_code=502, detail=f"Groq Whisper error: {detail}") from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}") from exc

    text = (payload.get("text") or "").strip()
    return {"text": text, "engine": "groq-whisper-large-v3-turbo"}


@app.post("/api/guide/ask")
def guide_ask(body: GuideAskRequest) -> dict:
    """Gemini architecture guide — explains the project, not the enterprise corpus."""
    return _gemini_answer(body.question)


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
