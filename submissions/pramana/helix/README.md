# Helix extension: `*pramana-trust`

Installable skill/command that runs the PRAMĀṆA trust pipeline and emits evaluate-ready traces.

## Install (Claude Code / Helix)

```bash
cd submissions/pramana
mutagent install helix --harness claude-code
cp -R helix/pramana-trust .claude/skills/pramana-trust   # already present in submission
# optional: merge helix/routing-extension.yaml utterances into Helix routing overlay
```

After install, Claude Code skill listing includes `pramana-trust` alongside `mutagent-helix`.
## Invoke

```text
*pramana-trust How many PTO days do employees accrue? --role employee --dept hr --clearance L2
```

## What it proves for the hackathon

- **Greatest Helix extension** track: new trust-gate companion command
- Emits local traces Helix `*evaluate` can judge
- Keeps Evaluate read-only; Diagnose/Optimize remain approval-gated
