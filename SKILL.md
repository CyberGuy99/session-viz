---
name: session-viz
description: Turn a Claude Code session transcript into a single-file HTML report of what changed, why, and what was learned — per-symbol was/now/example, timeline with lessons, progress toward the goal — and optionally publish it as a private claude.ai artifact. Use when the user says "visualize session", "session report", "what did we do this session", "/session-viz", or asks for a shareable write-up of a coding session's changes.
---

# session-viz

Pipeline: `extract.py` (deterministic facts) → **you** write a narrative patch (judgment only; a delta when one exists) → `build.py` (merges, validates, renders) → optional private artifact (§5).

`SV=~/.claude/skills/session-viz` below (a symlink to the source repo). Run everything from the repo the session worked in.

## 1. Resolve the session and output dir

Arguments the user may give: project mode with an optional `--requests <file.md>` (see Project mode), `--session <path|latest>` (default `latest` = newest transcript for this cwd), `--since <sha>`, `--until <sha|worktree>` (end state; default is the last commit before the session ended when later commits exist, else the working tree).

```bash
SID=$(basename "$(python3 $SV/scripts/extract.py --session latest --print-path)" .jsonl)   # or the given path
OUT=${SESSION_VIZ_OUT:-$HOME/.cache/session-viz}/$SID
```

If the transcript was `/compact`-ed (facts will contain a `compacted_without_since` discrepancy), ask the user for the commit the session started from and re-run with `--since <sha>`.

## 2. Extract

```bash
python3 $SV/scripts/extract.py --session <path|latest> [--since <sha>] -o $OUT/facts.json
```

Read `$OUT/facts.json`. Key parts: `session` (goal_candidate, user_messages), `files[path].symbols[]` (SymbolChange: qualname, status, aspects, before_src/after_src), `files[path].data_changes|csv|sections` for non-code, `events[]` (uuid, ts, kind, summary, exit_code, output_tail), `tasks[]`, `discrepancies[]`.

Test runs: `exit_code` is often 0 even for failures because of `| tail` pipes — use `tests_failed` and `output_tail`. Files excluded from analysis (gitignored, outside the repo) are listed in `session.ignored_files` / `session.outside_repo_files`; don't describe them.

facts.json can be hundreds of KB; read it in slices, not whole (`jq` may not be installed):

```bash
python3 -c "import json;f=json.load(open('$OUT/facts.json'));print(json.dumps({p:{'status':v.get('status'),'changed':[s['qualname']+':'+s['status'] for s in v.get('symbols',[]) if s['status']!='unchanged']} for p,v in f['files'].items()},indent=1))"
python3 -c "import json;f=json.load(open('$OUT/facts.json'));[print(e['uuid'],e['kind'],e.get('tests_failed',''),e['summary']) for e in f['events']]"
```
Then pull individual symbols' `before_src`/`after_src` only for those you describe.

**If `$OUT/narrative.json` already exists, don't re-read facts or rewrite the narrative.** Ask for the delta instead:

```bash
python3 $SV/scripts/build.py $OUT/facts.json $OUT/narrative.json --delta > $OUT/delta.json
```

If `up_to_date` is true, skip to §4's build. Otherwise read only delta.json. It lists `new_events` since the narrative was accepted, plus `stale` entries (that code changed since it was described). It also has `unreviewed` changes (new or re-changed symbols and files with no entry, which you may skip if minor), `invalid` validation errors, the current `progress`, and `files`, holding just the facts for those entries. Write a **patch** with only what changes (§3), and apply it as in §4.

## 3. Write `$OUT/narrative.patch.json`

A first narrative is the whole document, written as a patch onto nothing. An update is a JSON merge patch onto the existing narrative: objects merge, `null` deletes a key, and arrays replace. The exceptions are `"lessons": {"append": [...], "remove": ["<event_ref>", ...]}` and a file's `"data_changes": {"append": [...], "remove": ["<what>", ...]}`, so existing items needn't be resent. Example update:

```jsonc
{"progress": {"percent": 100, "remaining": [], "done": ["…all items, old and new…"]},
 "files": {"a.py": {"symbols": {"parse": {"now": "…", "example": {…}, "why": "… (ev:…)"}, "old_helper": null}},
           "README.md": {"data_changes": {"append": [{"what": "…", "why": "… (ev:…)", "category": "refactoring"}]}}},
 "lessons": {"append": [{"ts": "…", "event_ref": "…", "learned": "…"}]}}
```

Schema of the merged result: `$SV/schema/narrative.schema.json`. Shape:

```jsonc
{
  "goal": {"statement": "...", "completion_indicator": "what observable thing means done", "source": "user_msg#<uuid>"},
  "progress": {"percent": 80, "basis": "4/5 tasks completed; publish step pending", "done": ["..."], "remaining": ["..."]},
  "files": {
    "<path exactly as in facts.files>": {
      "summary": "one or two sentences on the file's role in this session",
      "symbols": {
        "<qualname exactly as in facts>": {
          "was": "≤2 sentences, \"\" if added",
          "now": "≤2 sentences, \"\" if removed",
          "example": {"before": "parse('1,2') → ['1', '2']", "after": "parse('1,2') → [1, 2]"},
          "category": "accuracy | speed | refactoring",
          "why": "reason, citing evidence (ev:<event uuid>)"
        }
      },
      "data_changes": [{"what": "...", "why": "... (ev:<uuid>)", "category": "..."}]
    }
  },
  "lessons": [{"ts": "<event ts, copied exactly>", "event_ref": "<event uuid>", "learned": "pytest failed on empty input → added guard in parse()"}]
}
```

Rules (build.py enforces the starred ones):
- ★ Only paths in `facts.files` and only symbols whose status ≠ `unchanged`. Use `symbols` only where `symbol_support` is true. Everything else (facts `data_changes`, `csv`, `sections` for markdown/text, plain diffs) is described under narrative `data_changes`.
- ★ Every `why` contains at least one `(ev:<uuid>)` citing a real `facts.events` uuid — the user message that asked for it, the failing test that prompted it, the edit itself. Never invent a reason the events don't support; if the only evidence is the edit, cite the edit and say what it does. A file with no events of its own (a `git_only` discrepancy) cites the user message or command most plausibly responsible, and says it was changed outside the tools.
- ★ `example.before`/`after` look like runnable calls with results: `f(x) → y` (`->` and `=>` also accepted). `before` is `""` only for added symbols. For refactors, before and after results are equal — that's the point. For classes, show construction + a method call; for constants, `NAME → value`.
- ★ `goal.source` is `user_msg#<uuid>` of a user_msg event (usually `session.goal_candidate`); restate the goal crisply, don't paste it.
- ★ `lessons[].ts` equals the referenced event's `ts`. Lessons are for the reader: what the session revealed about their code, design or environment (a failing test, a user correction, a bug found by dogfooding, a platform behaviour) → what changed because of it. Not Claude's own tooling slips (a missing CLI like `jq`, a typo in an ad-hoc inspection script, a retried command): those stay in the report's Diagnostics. 0 lessons is fine.
- One `category` per symbol: `accuracy` = behaviour/correctness changed (incl. new features, and config that changes behaviour), `speed` = performance, `refactoring` = same behaviour, different structure (incl. docs-only and test-only changes).
- `progress.percent`: prefer task completion (`tasks` done/total) when tasks exist; if `tasks` is empty, judge against the completion indicator and say so in `basis`.
- Scope: every changed file gets a `summary`. Per-symbol entries go to public / top-level symbols of the files that carry the session's main changes; describing a class covers its methods unless a method changed for its own reason. Tests, fixtures and small helpers may be summary-only. `<module>` may be skipped. build.py warns only about gaps in files where you described some symbols.

## 4. Validate and build

```bash
python3 $SV/scripts/build.py $OUT/facts.json $OUT/narrative.json --apply-patch $OUT/narrative.patch.json
```

This merges the patch, validates the result, and only if it passes writes `narrative.json` plus `narrative.meta.json`. The meta file records which events and changes the narrative covers, which is what makes the next `--delta` small. On errors nothing is written: each line names the JSON path, what's wrong, and valid alternatives. Fix the patch and re-run until it passes. Do not edit facts.json, or narrative.json directly, to make errors go away. Then:

```bash
python3 $SV/scripts/build.py $OUT/facts.json $OUT/narrative.json -o $OUT/dist/index.html
```

Tell the user the path; it opens directly from disk (`file://`), no network needed.

## 5. Publish as a private claude.ai artifact

Default target: a claude.ai artifact. It is visible only to the user until they share it from its page, so creating or updating it needs no confirmation. Do this when the artifact server's `publish_files` tool is available; if it is deferred, load it with ToolSearch.

1. If you haven't this session, read the artifact server's `guide` with topic `pages`. Don't restyle the report to its design advice: build.py's output is what gets published.
2. List the files. This also refuses any page that loads from another host:
   ```bash
   python3 $SV/scripts/artifact_files.py $OUT/dist
   ```
3. If `$OUT/artifact.json` exists, it holds `{slug, url}` from an earlier publish. Call `get_artifact(slug)` and republish with `slug`, `base_version` = its `version`, and `shared_live` = its `read` when that is `users`, `org` or `public`. Otherwise create a new artifact with `title` = the printed `title` and `icon: "chart"`. Pass each batch's entries as `files`; later batches are republishes in patch mode.
4. Write `{"slug": …, "url": …}` to `$OUT/artifact.json` (Write tool) and give the user the url. Say you *created* or *updated* the report, never that you *published* it: it isn't shared until they share it.

Sharing (named people, the org, a public link) happens on the artifact's page on claude.ai; no tool here can do it. Viewers need a claude.ai account in the user's organization. People outside it are on the fallback below.

Fallbacks:
- **Viewers outside the claude.ai org, or no artifact tools** (ask first, since it deploys to Cloudflare): `$SV/scripts/publish.sh $OUT/dist $SID` uploads to Cloudflare Workers behind Cloudflare Access, at `https://<session-id>-session-viz.<sub>.workers.dev`. It fails loudly if wrangler is missing or not logged in; relay the fix it prints. One-time setup is in `$SV/README.md` § Hosting.
- No URL needed: hand over `$OUT/dist/index.html`.

Never publish to GitHub Pages: those URLs are public even from a private repo.

## Project mode: every session of this project

When the user wants the whole project ("visualize this project", "all sessions"):

```bash
python3 $SV/scripts/project.py            # or --project <repo path | ~/.claude/projects/<dir>>
```

It extracts and builds every session (cached; only changed transcripts are redone) into `${SESSION_VIZ_OUT:-~/.cache/session-viz}/project-<encoded-cwd>/dist/`: `index.html` lists sessions, `s/<session-id>/index.html` is each report. A session's page includes its narrative from `$OUT/<session-id>/narrative.json` (§4 writes it). Entries that no longer match the facts are dropped and the rest still renders ("partial"). The page is facts-only only if the goal or progress itself is invalid. project.py prints each session whose narrative is missing, partial, or behind (newer events, or code changed since it was written), with its `/session-viz --session <path>` command. With an existing narrative, that run is the cheap delta path.

### Special requests (`--requests <file.md>`)

The user may pass a markdown file, often a freeform list, of extra content for the homepage or session pages, or things to remove. For example: "a table of the 5 best runs under an hour", "drop the cost chips", "show each session's test runs at the top". **Every time the skill runs with `--requests`, agree the result in plan mode before building**, even if the same file was used before:

1. Run `project.py` once without changes so summaries and facts are fresh, and read the current `<project out>/site.json` if one exists (the previous agreement).
2. Enter plan mode (EnterPlanMode tool; load it with ToolSearch if it's deferred). Read the requests file and `python3 $SV/scripts/project.py --catalog`, which lists the data sources and their fields, where-ops, derive expressions, aggregations, block kinds, formats and every hideable default section.
3. In the plan, map each request to exactly one of:
   - **computed block**: a `query` over a source, recomputed on every build. Prefer this for anything data-shaped.
   - **authored block**: markdown or fixed table/list/stats written now, with `as_of`. Only for content no source has.
   - **removal**: a `hide` id.
   - **can't do as asked**: say why and offer the closest computed alternative.

   Show the plan as a table: request → block (title, kind, position, source, filter/derive/sort/limit/columns) or hide id. Also list the defaults that stay. Make vague words concrete and put the definition in the block's `note`. For example, "best" might mean `progress - 10 * errors`, "runs" sessions, "recent" the last 7 days. Ask with AskUserQuestion when a definition is a real choice, not a guess. Keep previously agreed blocks unless a request changes or drops them.
4. ExitPlanMode for approval, and iterate on the user's feedback.
5. After approval, write `<project out>/site.json` (block shapes are in the `--catalog` output and `$SV/scripts/blocks.py`'s docstring). Then run `python3 $SV/scripts/project.py --check-site`. It validates the file and prints every block resolved against the real sessions. Fix errors and sanity-check the rows; an empty table usually means a filter is wrong. Then run `project.py` to build, and tell the user what each request became.

Without `--requests`, project.py reuses the stored site.json as is.

Relay that list to the user and offer to write narratives for the sessions they pick. For each, follow §1–§4 with `--session <that transcript path>` (§2 can reuse `$OUT/<sid>/facts.json`, which project.py already wrote), then re-run project.py. Publishing is §5 with the project dir: `artifact_files.py <project out>/dist` lists the index and every `s/<session-id>/index.html`, which go into one artifact so the relative links between them keep working. Keep its `{slug, url}` in `<project out>/artifact.json`. Cloudflare fallback: `$SV/scripts/publish.sh <project out>/dist project-<name>`, ask first.
