# Project: session-viz

## Stack
- Python 3.10+ (stdlib; optional: jsonschema, tree-sitter, PyYAML), vanilla JS/HTML
- No package manager required; wrangler (npm) for the Cloudflare fallback only
- Deploy target: private claude.ai artifact via the artifact server's publish_files (owner-only until shared). Fallback for viewers outside the claude.ai org: Cloudflare Workers static assets behind Cloudflare Access

## Conventions
- scripts/ are CLIs with argparse; no side effects outside --out paths
- facts.json is deterministic: same input → byte-identical output (sort keys)
- Tests: pytest, fixtures under tests/fixtures/; every symbol-diff case gets a fixture
- Project files are edited with Write/Edit tools, not Bash heredocs, so this repo's own sessions replay cleanly

## Commands
- Test: `pytest -q`
- Extract: `python3 scripts/extract.py --session latest -o facts.json`
- Build: `python3 scripts/build.py facts.json narrative.json -o dist/index.html`
- Publish: `python3 scripts/artifact_files.py dist` → pass its batches to publish_files (SKILL.md §5); fallback `scripts/publish.sh dist <session-id>`
- Project site: `python3 scripts/project.py` (all sessions of this project → `~/.cache/session-viz/project-*/dist/`)
- Replay check (§7.1): `python3 scripts/extract.py --session latest --verify`

## Architecture notes
- extract.py owns transcript parsing + symbol diffs; build.py owns rendering; Claude owns narrative.json only
- project.py orchestrates extract/build over a project dir; it never calls Claude
- Edit replay must seed from git before falling back to transcript Reads — see decisions.md
- After /compact, early edits exist only in git; require --since
- See architecture.md, glossary.md, decisions.md

## Do NOT
- Deploy to GitHub Pages (public URL)
- Let build.py accept narrative.json that fails schema
- Fetch anything external from index.html
- Append decisions.md entries without a date
