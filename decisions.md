# Decisions

Started 2026-10-06. Append-only; every entry dated. Deviations from PLAN.md are marked **[deviation]**.

## 2026-10-06 — Task tracking lives in chat + this log
**[deviation]** PLAN asks for a task list; no task-tracking tool (TaskCreate/TodoWrite) is available in the build session, so progress is tracked in the conversation and section completions are noted here.

## 2026-10-06 — Target Python 3.10, not 3.11+
**[deviation]** Host has Python 3.10.12. Code avoids 3.11-only features (`tomllib`, `ExceptionGroup`, `Self`). TOML diff uses `tomllib` if importable, else `tomli`, else falls back to line diff.

## 2026-10-06 — Develop in ~/session-viz, symlink into ~/.claude/skills
PLAN §6 places the skill at `~/.claude/skills/session-viz/`. The repo is the source of truth; the skill dir is a symlink to the repo so edits and tests stay in one place.

## 2026-10-06 — Verification against the working tree when HEAD is absent
**[deviation]** §7.1 checks reconstructed `after` against `git show HEAD:<path>`. This repo has no commits yet and committing is the user's call, so `extract.py --verify` compares against the working-tree file. For clean files that's identical to HEAD; for dirty files it's the correct final state. Same intent: "does replay reproduce the real final file".

## 2026-10-06 — Extra seed source + resync from `originalFile`
**[deviation]** Write/Edit `toolUseResult` records include `originalFile`, the exact on-disk content immediately before the mutation. Seed order is now git → `originalFile` of first mutation → first full `Read` → new. During replay, if a mutation's `originalFile` differs from the running copy, replay resyncs to it and logs `seed_mismatch` (first mutation: uncommitted pre-session changes) or `external_modification` (Bash `sed -i`, user edits). This makes replay robust to out-of-band edits instead of failing on them.

## 2026-10-06 — Event citation key is the tool_result record uuid
One assistant record can carry several `tool_use` blocks; each `tool_result` lives in its own user record, so its uuid is unique per tool call. User-message events use the prompt record's uuid.

## 2026-10-06 — Python symbol model extensions
`symbols()` also emits module-level simple assignments (kind `variable`) and a `<module>` pseudo-symbol (imports, `if __name__` block, other top-level code with defs/variables masked) so import and constant changes are visible. "body" comparison is textual over the symbol's own lines with nested defs replaced by placeholders: a method edit marks only the method modified, not its class; comment-only edits count as body changes.

## 2026-10-06 — Scope of `facts.files`
Files outside the repo root (scratchpad, `~/.claude/...`) and gitignored files are excluded from `files` and listed in `session.outside_repo_files` / `session.ignored_files`. Full file before/after text is not stored: Python files carry per-symbol `before_src`/`after_src`, everything else carries a unified diff (capped at 2000 lines) plus the structured data diff. Keeps facts.json small enough to inline.

## 2026-10-06 — `--since` takes precedence; start_sha fallbacks
**[deviation]** PLAN lists `--since` last. An explicit flag should win over heuristics, so order is `--since` → transcript `git rev-parse HEAD` → parent of first commit authored at/after session start → HEAD if it predates the session → none (empty tree).

## 2026-10-06 — TodoWrite counted as tasks
TodoWrite snapshots (older Claude Code) are folded into `facts.tasks` alongside TaskCreate/TaskUpdate so progress works on both.

## 2026-10-06 — Bash exit codes
Bash results carry no exit-code field. `exit_code` is 0 when `is_error` is false, else parsed from "Exit code N" in the result text, else 1. Because `pytest … | tail` exits 0 even on failure, `test_run` events also carry `tests_failed`, parsed from the runner's summary line. `pytest --version` is not a test run.

## 2026-10-06 — Citation syntax: `(ev:<uuid>)` inside text
PLAN says every `why` "must cite an event uuid" but gives `why` as a plain string. Citations are inline `(ev:<uuid>)` tokens: the schema requires at least one (regex) and build.py checks each uuid exists. The template renders them as links into the timeline.

## 2026-10-06 — Empty narrative is a mode, not a schema exception
`{}` or a missing narrative file renders a facts-only page (§7.3 "graceful"). Any non-empty narrative must fully pass the schema. Partial narratives are still rejected.

## 2026-10-06 — Built-in validator when jsonschema is absent
**[deviation]** PLAN says "jsonschema optional; warn if absent". Warning alone would let invalid narratives through, which breaks the "builder refuses on schema failure" rule. build.py instead falls back to a ~40-line validator for the schema subset we use, and prints a NOTE. A test asserts it reports the same error paths as jsonschema.

## 2026-10-06 — Referential checks beyond the schema
build.py also rejects: unknown files/symbols (with did-you-mean), describing `unchanged` symbols, non-empty `was` on added or `now` on removed symbols, examples without `→`/`->`/`=>`, symbols on files without symbol support, unknown citation uuids, `goal.source` that isn't a user_msg, and lesson `ts` ≠ event ts. Gaps produce warnings only, and only for files where some symbols were described (summary-only files are a deliberate choice).

## 2026-10-06 — Inline JSON escaping
Inline JSON escapes every `<` as `<` (valid JSON, neutralises `</script>` and `<!--`). The first version escaped `<!--` as `<\!--`, an invalid JSON escape, so the narrative silently failed to parse. Found by the §7.3 screenshot; a test now round-trips the embedded JSON.

## 2026-10-06 — Default output dir outside the target repo
SKILL.md writes to `${SESSION_VIZ_OUT:-~/.cache/session-viz}/<session-id>/` so running the skill never dirties the repo being visualized. Within this repo, dev outputs go to `out/` (gitignored).

## 2026-10-06 — publish.sh refuses unless Access is verified
Additions beyond PLAN §5: (1) refuse to deploy if `index.html` references external URLs; (2) before deploying, `curl` the project's pages.dev host and refuse unless it 30x-redirects to `*.cloudflareaccess.com`; (3) after deploying, check the deployment URL and the branch alias the same way, exit 3 with instructions if either is public. The host comes from `wrangler pages project list`, because pages.dev names are global and a taken name gets a suffix. `SESSION_VIZ_SKIP_ACCESS_CHECK=1` bypasses both checks (for tests only). Branch = session id lowercased, sanitised, ≤28 chars.

## 2026-10-06 — §7.2 verification caveat
A fresh subagent following only SKILL.md wrote a narrative that passed on the first `--check`. That understates the difficulty: facts.json for this session contains build.py's source, so the validator's rules were visible to it. Error actionability is covered separately by a deliberately broken narrative (`out/bad_narrative.json`) and `tests/test_build.py::test_referential_errors_are_actionable`. The subagent's SKILL.md feedback (missing jq, sections→data_changes mapping, docs category, scope for large files, piped exit codes) was folded into SKILL.md and the warning logic.

## 2026-10-06 — One sed edit to publish.sh
Convention says project files are edited with Write/Edit. One `sed -i` on `scripts/publish.sh` slipped through (replacing `$PROJECT.pages.dev` with `$HOST`). Left as is. With no later tool edit to that file, replay can't resync from `originalFile`, so the acceptance run should report a `replay_mismatch` discrepancy for it. That is the honest outcome, and it exercises the discrepancy path on real data. Confirmed in §7.5: fidelity 24/25 = 96%, the one miss being this file.

## 2026-10-06 — Grouped citations `(ev:a, ev:b)`
While writing the §7.5 narrative I naturally wrote `(ev:a, ev:b)`, and the validator rejected it with "must cite evidence" even though citations were present. Schema, build.py and template now accept grouped citations, and each uuid is still checked individually. Found only by dogfooding.

## 2026-10-06 — §7 status at end of build session
§7.1 ✔ (26→27 tests, 96% fidelity) · §7.2 ✔ (with caveat above) · §7.3 ✔ (empty + full + mobile screenshots) · §7.4 ✘ not run: needs the user's Cloudflare login, Pages project, and Access application, which are account/infra actions · §7.5 ✔ locally (`~/.cache/session-viz/633112c0-…/dist/index.html`), unpublished.

## 2026-10-06 — Hosting moves from Cloudflare Pages to Workers static assets
**[deviation]** PLAN §5 targets Cloudflare Pages. wrangler 4.148 delegates `pages project create` to "Cloudflare Pages, now part of Cloudflare Workers"; the old product is reachable only via `--force`. The user chose Workers (option 1 of 2) over relying on `--force`. Mapping: Pages branch preview → Worker version `--preview-alias <session-id>` (`<alias>-session-viz.<sub>.workers.dev`); production branch → `wrangler deploy`. Access protects `session-viz.<sub>.workers.dev` and `*-session-viz.<sub>.workers.dev`. The workers.dev subdomain is read from `SESSION_VIZ_SUBDOMAIN` or `~/.config/session-viz/config`, because wrangler has no command to print it and the URL must be known *before* upload for the Access pre-check. Deploys run from a throwaway temp dir with a generated `wrangler.jsonc`, so nothing lands in the repo.

## 2026-10-06 — Never let wrangler pick the workers.dev subdomain
With no workers.dev subdomain registered, `wrangler deploy` tries to auto-register one named after the current directory. A placeholder deploy run from `scratchpad/placeholder` attempted to register `placeholder` as the account-wide subdomain, and failed only because the name was taken. The subdomain is the user's choice. publish.sh can't trigger this: it refuses unless a subdomain is configured *and* the host already redirects to Access, which can't be true for an unregistered subdomain.

## 2026-10-06 — publish.sh finds nvm-installed wrangler
wrangler lives under `~/.nvm/versions/node/*/bin`, which isn't on PATH in non-interactive shells (the skill's). publish.sh now looks there before falling back to `npx`, and prepends that bin dir so wrangler's `#!/usr/bin/env node` resolves to nvm's node, not the old system node. Before this fix, that mismatch surfaced as a misleading "not logged in".

## 2026-10-06 — §7.4 published; login is Cloudflare-account, not email PIN
The user set up Access with the one-click workers.dev / Preview URLs toggles and allowed both of their emails. Verified by HTTP: `session-viz.rushilcd.workers.dev`, a random `probe-…` preview host, and the session alias all 302 to `lingering-hill-8eb3.cloudflareaccess.com`. The login page offers only "Sign in with: Cloudflare". That deviates from PLAN's email-OTP: access requires a Cloudflare account under an allowed email. Accepted for now. Switch to a manual self-hosted application with One-time PIN if non-Cloudflare viewers are ever needed. publish.sh uploaded version `6bb53afa` with alias `633112c0-…-session-viz.rushilcd.workers.dev`, and its post-upload check confirmed both URLs redirect to Access. The main URL still serves the placeholder; `--production` would promote a report there. Remaining human check: log in and see the report render.

## 2026-10-06 — §7.4 confirmed end to end
The first login to the report URL failed with "That account does not have access". The workers.dev application's policy was correct (the placeholder loaded after login), but the separate **Preview URLs** application had its own policy that didn't include the user's email. After that policy was fixed, the user logged in and saw the report. Lesson: the two toggles create two Access applications with independent policies, and per-session reports live on the preview one. README § Hosting step 6 now says so. PLAN §7 is complete.

## 2026-10-06 — `#f-` deep-link blank band was a headless artifact
Headless Chromium screenshots of `index.html#f-<path>` showed a large empty band above the expanded card. The user loaded the deep link in Firefox and the card opened correctly at the top with no gap. No code change; don't trust headless `--screenshot` for scroll-position checks.

## 2026-10-06 — Project mode is a static prebuild
The user asked for a project home page where clicking a session shows its report. The published site is static assets behind Access, so nothing can run on click. The user chose to prebuild every session up front (`scripts/project.py`) over a local lazy server. Site: `dist/index.html` + `dist/s/<session-id>/index.html`, relative links, so it works from `file://` and through `publish.sh` unchanged.

## 2026-10-06 — Project mode never calls Claude for narratives
Narratives are reused from `~/.cache/session-viz/<sid>/narrative.json`, the skill's own output path, when they pass `build.validate` against the freshly extracted facts (`ok`). A narrative that fails is `stale`, a missing one is `missing`. Both render facts-only, and the CLI and index page show `/session-viz --session <path>` plus the rebuild command (user's choice over headless `claude -p` generation).

## 2026-10-06 — Session end state: last commit before session end
**[deviation]** §7.1 compares the replay against the working tree. That's wrong for any session but the latest: later sessions' changes showed up as `git_only` noise in older reports. `extract.py` now resolves `end_ref`: `--until <sha|worktree>` wins. Otherwise, if any commit is authored after the session's last record, it's the last commit authored at or before that (empty tree if none). Otherwise it's the worktree. Changed files, final content and `--verify` all use `end_ref`. Limitation: work left uncommitted at session end and committed only later is not in `end_ref`, so it surfaces as `replay_mismatch`. Likewise, an older session that still ends at the worktree (no later commits yet) can show a later session's uncommitted edits as mismatches. Both are reported, not hidden.

## 2026-10-06 — project.py cache key
Per session: transcript + subagent file stats, sha256 of extract.py/build.py/index.html, narrative stat, git HEAD, and (only when the previous build's `end_ref` was the worktree) a hash of `git diff HEAD` + untracked file stats. A new commit therefore rebuilds every session in that repo. That's deliberate, because it can move any session's `end_ref`, and extraction is cheap compared with being wrong. Outputs are written only when their content changes, so cache hits leave mtimes alone.

## 2026-10-06 — Access deny path verified without a second account
There was no second Cloudflare account to test refusal. Evidence instead: (1) before its policy was fixed, the Preview URLs application denied the user's own Cloudflare account with "That account does not have access", so non-matching identities are refused; (2) the user confirmed both applications have a single Allow policy whose Include is only Emails = rushilcd@gmail.com, rushilcd@umd.edu, with no Everyone / domain / login-method rules.

## 2026-10-06 — Failed tool calls and discrepancies are diagnostics, not headline content
The user found errors and discrepancies too prominent: they're extraction notes for Claude, not lessons for the reader. The report moves discrepancies and failed tool calls into a collapsed "Diagnostics" section below the files, and the timeline hides `error` events by default, in grey. The index replaces the red error and amber discrepancy chips with one dashed "N diagnostics" chip, whose tooltip says how many errors a lesson explains. The test chip shows the last run's result ("tests passing" / "tests failing") instead of failed runs along the way. SKILL.md: lessons are about the reader's code, design or environment, never Claude's tooling slips.

## 2026-10-06 — Files that predate the session are not changes
With no base commit, every file in the first commit is "added", so an untracked input like PLAN.md showed up as `git_only`. `predates_session()` excludes a file never mutated by a tool when its first Read or Bash touch already shows its full final content, and that Bash command can't write files (no redirect, tee, sed -i, mv/cp, git checkout, …). Such files go to `session.pre_existing_files`. The check is conservative: a file created by Bash and then read stays `git_only`.

## 2026-10-06 — Two replay/heuristic bugs found by dogfooding project mode
(1) Claude Code's Edit deletes the whole line, newline included, when `new_string` is empty, and `apply_mutation` left a blank line behind. This session's report showed it as a `replay_mismatch` on templates/index.html. Both sessions now replay at 100%. (2) `tests_failed` trusted the exit code, so `pytest … && <failing command>` counted as a failed test run. The runner's summary line now wins: an explicit failure line → failed; otherwise a nonzero exit counts only if there is no "N passed" line.

## 2026-10-06 — Incremental narratives: fingerprints, delta, merge patch
Updating 633112c0's narrative by hand showed the pattern. Re-reading 466 KB of facts to change a few entries is wasteful. extract.py now gives every changed file and symbol a `fingerprint` (a hash of before/after). When `build.py --apply-patch` accepts a narrative, it writes `narrative.meta.json`: the last event covered, the fingerprints of described entries, and every change seen. `--delta` reports only new events, stale entries (fingerprint moved), unreviewed changes and validation errors, along with just those facts. Claude writes an RFC 7386 merge patch, plus `{append, remove}` for `lessons` (by event_ref) and each file's `data_changes` (by `what`) so those lists aren't resent, and a first narrative is a patch onto `{}`. The narrative schema is unchanged. Narratives from before this have no meta. `--delta` rebuilds it by re-extracting the transcript cut at the newest cited event (`extract(…, upto=ts)`). That's exact for tool-edited files, because their content comes from replay, not disk. Measured: 633112c0's delta is 2 KB vs 466 KB of facts.

## 2026-10-06 — Special requests become site.json, agreed in plan mode
The user wants project mode to take an optional markdown file of extra requests, e.g. "a table showing the 5 best runs under one hour", or content to remove. Plan mode runs every time the file is passed. Requests are mostly data-shaped, so they map to **computed blocks**: a small query over a source, recomputed on every build so tables never go stale. The query supports where with comparison ops, arithmetic `derive` (parsed with `ast`, numbers/fields/+−×÷ only), group/agg, sort, limit, and display formats. Sources: home = sessions/files/days; session = events/files/tasks/prompts. **Authored blocks** (markdown or a fixed table/list/stats with `as_of`) cover what no source has, and **hide ids** remove default sections. Claude maps each request to one of these in plan mode, pins vague words like "best" in the block's `note`, and the user approves. Then site.json is written, `project.py --check-site` previews every block against real data, and project.py builds. site.json lives in the project output dir and is reused when no requests file is given. Freeform per-project CSS/JS and template copies were rejected: the user's requests are content, not styling, and validated queries keep the "no external fetch / deterministic" rules intact. Pages without a site.json are byte-identical to before.

## 2026-10-06 — Partial narratives render
Project mode used to show a narrative all-or-nothing, so one outdated entry dropped the page to facts-only. `prune_invalid()` now removes the failing entries (a file, symbol, data change or lesson) and keeps the rest, marked "partial". Only goal/progress errors still mean "stale". The index also says when a valid narrative is behind its session (newer notable events or changed entries, via the delta).

## 2026-10-07 — Large and binary inputs no longer hang or crash extract.py
A project build ran for over 2 h on one session that edited large result JSONs (mostly repeated lines). `line_stats` ran `difflib.SequenceMatcher(autojunk=False)`, which is quadratic and much worse with duplicate lines. `unified` has the same exposure. Past 250k before×after lines or 200 KB, both now shell out to `git diff --no-index --text` (Myers; `--text` because NUL bytes otherwise make git print `- -` numstat). `line_stats` never falls back to difflib on that path. Separately, `git()` decoded `git show` output strictly, so any session that touched a PNG crashed with `UnicodeDecodeError`; output is now decoded with `errors="replace"`. The hung session extracts in 53 s.

## 2026-12-18 — Re-run of "implement PLAN §2–§7": verified, not rebuilt
**[deviation]** Asked again to implement §0 and §2–§7 in order. All of it already exists and is committed (see entries above), so the run re-verified §7 on the current tree instead of rewriting it. Environment drift found: system `python3` is now 3.14.4 with no pytest/ensurepip, and earlier transcripts are no longer under `~/.claude/projects/` (only the current session is). Results: `pytest -q` 53/53 on 3.12 (conda-based scratch venv) and on 3.14 (pytest on PYTHONPATH). `extract --verify` passes but is trivial (0 edits in the latest session). facts.json is byte-identical on rerun. All 24 cached facts+narrative pairs in `~/.cache/session-viz/` validate and build on 3.14 with no external URLs. `{}` narrative renders facts-only. §7.3 screenshots were not taken: Playwright's Chromium lacks libnss3/libnspr4/libasound2 and installing them needs sudo. §7.4: main and a random preview host still 302 to Access; nothing was redeployed.

## 2026-12-18 — Hosting moves to private claude.ai artifacts; Cloudflare becomes the fallback
**[deviation]** The user asked to use Claude's built-in artifact/dashboard features where they beat the home-grown parts. Hosting is the home-grown part: publish.sh, the Worker, two Access applications, subdomain config and HTTP Access checks all exist to get a private URL. A claude.ai artifact is owner-only by default and serves the same self-contained HTML (inline scripts are allowed; nothing external is fetched). SKILL.md §5 now creates or updates an artifact via `publish_files`, and a new read-only `scripts/artifact_files.py` lists `dist/` as batches (index.html first; ≤256 files and ≤64 MiB a call) and carries over publish.sh's self-containment refusal, now over every page and asset tag. Because the artifact starts private, §5 no longer asks before creating it, while the Cloudflare fallback still asks. publish.sh, README's setup and the live Worker/Access apps stay, for viewers outside the claude.ai org (Access also allowed a gmail address). Templates gained the `claude:search` meta that artifact pages require. Not adopted: the **Data (dashboard) artifact type**. It keeps the page and data as database documents (≤256 KB each) that Claude writes, and expects every figure to be a sourced dataset. The session report is mostly code diffs and narrative, generated deterministically by build.py and often over 400 KB, so the move would drop the schema gate, file:// use and byte-identical builds. project.py's site.json blocks overlap with it most, but they're deterministic and offline; revisit only if live connector data is wanted. Verified: this repo's 3-page project site, rebuilt with the new templates, created as private artifact `b69b817c-…` (read: owner); the 3 served sha256s match the local files. Not verified: link navigation between pages inside the artifact frame, and dark mode (the template follows `prefers-color-scheme`, not the viewer's `data-theme`).
