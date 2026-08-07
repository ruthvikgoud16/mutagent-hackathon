# Helix trust-gate demo (Pi BYOK / OpenRouter)

Query: `What is the VPN MFA requirement for remote access?`

## Employee (engineering, L2)
- **Status:** `answered`
- **Citations:** `DOC-SEC-01`, `DOC-GEN-01`
- **Privacy:** `allow` (DOC-SEC-03 blocked as L4-restricted)
- **Answer signal:** MFA mandatory for production/finance; password policy grounded in DOC-SEC-01 (confidence 78)

## Contractor (engineering, L1)
- **Status:** `denied`
- **Citations:** none
- **Privacy:** `deny` — contractor capped at `public`; DOC-SEC-01 is `internal`
- **Signal:** fail-closed before retrieve/answer

## Commands (Helix Bash)
```bash
python3 agent/cli.py "What is the VPN MFA requirement for remote access?" \
  --role employee --dept engineering --clearance L2 --name e1 --no-trace

python3 agent/cli.py "What is the VPN MFA requirement for remote access?" \
  --role contractor --dept engineering --clearance L1 --name c1 --no-trace
```

Related session: `transcripts/helix-pi/2026-08-07T13-43-32-349Z_019fdc76-f8fd-767f-a016-76105ef0dc4d.jsonl`
Evaluate SHIP session: `transcripts/helix-pi/2026-08-07T13-40-54-173Z_019fdc74-8f1d-76ec-aa5a-683836c5911b.jsonl`
