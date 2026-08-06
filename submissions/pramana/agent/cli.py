#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pramana.orchestrator import run_query  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="PRAMĀṆA trust-gated enterprise Q&A")
    parser.add_argument("query", help="Natural language question")
    parser.add_argument("--role", required=True)
    parser.add_argument("--dept", required=True)
    parser.add_argument("--clearance", required=True, choices=["L1", "L2", "L3", "L4"])
    parser.add_argument("--name", default="actor")
    parser.add_argument("--no-trace", action="store_true")
    args = parser.parse_args()

    result = run_query(
        args.query,
        {
            "role": args.role,
            "dept": args.dept,
            "clearance": args.clearance,
            "name": args.name,
        },
        write_trace=not args.no_trace,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["status"] in {"answered", "redacted_answer", "denied", "refused"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
