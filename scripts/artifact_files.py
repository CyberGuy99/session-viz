#!/usr/bin/env python3
"""List a built dist/ dir as publish_files batches for a private claude.ai artifact.

    artifact_files.py <dist-dir>  →  JSON on stdout:
      {"title": <index.html's <title>>, "total_bytes": N,
       "batches": [[{"as": "index.html", "path": "/abs/.../index.html"}, ...], ...]}

Claude passes each batch to the artifact server's publish_files tool: the first creates the
artifact (or republishes it, with slug + base_version), later ones republish in patch mode.
Batches respect publish_files' per-call limits; index.html is always in the first.

Refuses (exit 1) if index.html is missing, a file is over the per-file limit, or any HTML file
loads a script, stylesheet, image or frame from another host: the report must stay
self-contained (CLAUDE.md), and the artifact's CSP would block it silently anyway.
Read-only: writes nothing.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

MAX_FILES = 256
MAX_CALL_BYTES = 64 << 20
MAX_FILE_BYTES = 32 << 20
EXTERNAL = re.compile(r"""<(?:script|link|img|iframe|source|video|audio)\b[^>]*\b(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", re.I)
TITLE = re.compile(r"<title>(.*?)</title>", re.I | re.S)


def check(dist: Path) -> list[str]:
    errors = []
    if not (dist / "index.html").is_file():
        errors.append(f"{dist}/index.html not found; run build.py (or project.py) first")
    for f in sorted(dist.rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(dist).as_posix()
        if f.stat().st_size > MAX_FILE_BYTES:
            errors.append(f"{rel}: {f.stat().st_size} bytes is over the {MAX_FILE_BYTES >> 20} MiB per-file limit")
        if f.suffix.lower() in (".html", ".htm"):
            m = EXTERNAL.search(f.read_text(errors="replace"))
            if m:
                errors.append(f"{rel}: loads from another host ({m.group(0)[:80]}…); the report must be self-contained")
    return errors


def batches(dist: Path) -> list[list[dict]]:
    files = sorted((f for f in dist.rglob("*") if f.is_file()),
                   key=lambda f: (f.relative_to(dist).as_posix() != "index.html", f.relative_to(dist).as_posix()))
    out, cur, size = [], [], 0
    for f in files:
        n = f.stat().st_size
        if cur and (len(cur) == MAX_FILES or size + n > MAX_CALL_BYTES):
            out.append(cur)
            cur, size = [], 0
        cur.append({"as": f.relative_to(dist).as_posix(), "path": str(f.resolve())})
        size += n
    if cur:
        out.append(cur)
    return out


def title_of(dist: Path) -> str:
    m = TITLE.search((dist / "index.html").read_text(errors="replace")[:16384])
    return html.unescape(m.group(1)).strip() if m else ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dist", type=Path, help="directory holding index.html (and s/<sid>/index.html in project mode)")
    a = ap.parse_args(argv)
    errors = check(a.dist)
    if errors:
        for e in errors:
            print(f"artifact_files.py: {e}", file=sys.stderr)
        return 1
    b = batches(a.dist)
    total = sum(Path(f["path"]).stat().st_size for batch in b for f in batch)
    json.dump({"title": title_of(a.dist), "total_bytes": total, "batches": b}, sys.stdout, indent=1, sort_keys=True)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
