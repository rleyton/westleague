# Task Plan: Web upload for club Submissions — `fetch-submissions` tool

**Status:** ✅ Implemented 2026-12-11 — all phases complete except the owner
acceptance run (first real invocation). Moved to `completed/`; the PR carries
this document for review.
**Created:** 2026-12-11 · **Last updated:** 2026-12-11
**Owner decisions to date:** 2026-12-11 (see "Decisions recorded")
**Scope:** Automate getting club Submission workbooks from the WordPress upload
form on westleague.org.uk into `data/<season>/<event>/club-submissions/` in this
repo — everything up to (but not including) `git commit`/`push`. CI
(`results.yml`) and the human merge gate are unchanged.

Companion material:

- Research: `DEC2026-WEB-UPLOAD-RESEARCH-WORDPRESS.md`,
  `DEC2026-WEB-UPLOAD-RESEARCH-GITHUB.md`,
  `DEC2026-WEB-UPLOAD-RESEARCH-ALTERNATIVES.md` (this directory)
- User guide: [`../PROCESSING-A-NEW-EVENT.md`](../PROCESSING-A-NEW-EVENT.md) (§3a manual route, §3b tool usage)
- Research companions (same directory): `DEC2026-WEB-UPLOAD-RESEARCH-WORDPRESS.md`,
  `DEC2026-WEB-UPLOAD-RESEARCH-GITHUB.md`, `DEC2026-WEB-UPLOAD-RESEARCH-ALTERNATIVES.md`
  — note these stayed in `docs/planning/` proper; move them here too if the
  owner tidies the folder.

---

## Requirements

### As provided (owner, 2026-12-11)

- Keep PR creation **largely manual** — no auto-commit, no auto-PR from the web tier.
- Download the files — **and possibly the provided user data** (club name,
  contact email from the form) — to the local git tree.
- Enable staging of the files into `data/<season>/<event>/club-submissions/`,
  matching each file to its club, because "the filename is not reliable" — via a
  script.
- Transfer mechanism: **rsync** (over SSH, "ssh trust").
- The tool must be **configurable** (remote host/path are parameters, not
  hard-coded): remote host `jones.mythic-beasts.com`, WordPress base
  `www/www.westleague.org.uk/wordpress`, uploads in
  `wp-content/uploads/wdl-results/470` (`470` = the submission page's ID).
- **The default fetch must only pull files uploaded since the last run** —
  never the full history by accident (owner, 2026-12-11).
- Club names/emails in the form are **freeform text with typos**; combined with
  the filename they should be matchable.
- Documentation to be updated; processing results should have its own guide
  (done: `docs/PROCESSING-A-NEW-EVENT.md` reworked 2026-12-11; this plan covers
  keeping it accurate as the tool lands).

### As understood

- End state: one command (`uv run python tools/fetch-submissions.py …`) that
  pulls new uploads from the server, prints a match report, renames/copies
  each file to `<club>.<stem>.xlsx` under `club-submissions/`, and `git add`s
  them — then stops. The human reviews, commits, pushes; CI opens/updates the
  PR as today.
- Nothing about the WordPress form changes; no new public endpoint, no new
  secret beyond the SSH key the owner already uses.
- Non-`.xlsx` uploads (Numbers/`.ods`) are out of scope for automation (loud
  skip + warning) — the pipeline only reads `.xlsx`.
- `event.xlsx` (transcribed by the volunteer recorder from the manual sheets) stays manual; see Appendix A and
  [`../PROCESSING-A-NEW-EVENT.md`](../PROCESSING-A-NEW-EVENT.md).

## Decisions recorded (2026-12-11)

1. No auto-commit/auto-PR from the web tier. Manual commit + push stays.
2. Transport: **rsync over SSH**; tool configurable via `.env` keys + CLI
   flags; defaults are the host/path confirmed by the owner (see
   "Requirements" and Phase 0).
3. Club matching uses **both** freeform signals (form club-name + email)
   **and** filename tokens, fuzzily matched against `data/reference/clubs.csv`;
   ambiguous/below-threshold ⇒ reported as unmatched, never guessed.
4. Matching aid: a curated alias list stored as an `Aliases` column in
   `data/reference/clubs.csv` (pipe-separated, keyed by club row), appended
   as real submissions reveal new variants.
5. Tool lives at `tools/fetch-submissions.py`, repo conventions (stdlib-first,
   `utils_logging`, `uv run`), tests under `tests/unit/`.
6. Staging name: `<club>.<sanitised-original-stem>.xlsx`.
7. Auto-`git add` (with `--no-add` escape hatch).
8. Non-`.xlsx` files: skip with a loud warning.
9. Remote files are never deleted/moved (a future `--archive-remote` may move
   them into a `processed/` folder — not in scope now).
10. Ledger of already-staged files kept local and git-ignored
    (`.fetch-submissions-ledger.json` at repo root).
11. Phase 0 findings (2026-12-11): the form's userdata **is** in the DB —
    `wp_west_wfu_log` (508 rows, actions upload/download/delete) joined to
    `wp_west_wfu_userdata` (512 rows; properties `Club name`, `Contact
    email`) on `uploadid`. Read via `php8.3 /usr/bin/wp db query` over SSH
    (default `wp` uses PHP 7.4 and fatals). Table names via `.env` config.
12. Owner actions requested (2026-12-11, optional improvements, not blocking):
    (a) switch the uploader's duplicate policy from `overwrite` to
    `maintain both`; (b) enrich the notification email with filename +
    userdata (audit trail); (c) optionally add a required "Club number"
    dropdown to the form for deterministic matching.
13. **Default scope of a run is uploads since the last successful run**
    (ledger marker: `last_uploadtime`). No marker + no `--since`/`--all` →
    the tool refuses to fetch (prevents accidental full-archive pulls).
    Unmatched uploads carry over via a `pending` list; terminal outcomes
    (staged or skipped) advance the marker.
14. wp-cli must be invoked as `php8.3 /usr/bin/wp` (default `php` is 7.4 and
    fatals on Contact Form 7). wp-cli replaces any REPLACE(…) calls in SQL —
    wp-cli silently swallows result rows for queries containing write-keyword
    function names (learned on the server 2026-12-11).
15. Matcher: combines form userdata (name/email), filename tokens, alias table
    and numeric filename prefix; coverage floors + sequence similarity; wins
    only with margin (≥ 0.80 and ≥ 0.10 clear, or ≥ 0.95 outright); anything
    else is reported unmatched. VP-type clubs absent from `clubs.csv` (e.g.
    "Victoria Park (VP-Glasgow)") are legitimately unmatchable — registry
    addition needed from the owner.

## Phases

### Phase 0 — Pre-flight — ✅ done 2026-12-11 (findings below)

- [x] SSH key auth works: `ssh jones.mythic-beasts.com` as `rleyton` (BatchMode).
- [x] Exact remote path confirmed: `www/www.westleague.org.uk/wordpress/wp-content/uploads/wdl-results/470/`
      (home-relative; absolute: `/home/rleyton/www/…`). Uploader config confirms:
      `uploadpath = uploads/wdl-results/470/` (page ID 470, matches the page's `page-id-470`).
- [x] `rsync` and `wp-cli` available — **but `wp` defaults to PHP 7.4, which
      fatals** (Contact Form 7 requires ≥ 8.3); use `php8.3 /usr/bin/wp …`
      (php8.0–8.5 all installed). Verified working.
- [x] **Userdata IS available in the DB** (an earlier `wp db tables` ran under
      PHP 7.4 and silently failed — correcting that false negative):
      - `wp_west_wfu_log` (508 rows; `action` ∈ {upload, download, delete};
        `uploadtime`, `filepath`, `filehash`, `uploadid`, `pageid`).
      - `wp_west_wfu_userdata` (512 rows; exactly two properties: `Club name`
        propkey 0, `Contact email` propkey 1), joined to the log on
        `uploadid` — 2 rows per upload.
      - Query verified: `SELECT … FROM wp_west_wfu_log l JOIN wp_west_wfu_userdata u
        ON u.uploadid = l.uploadid WHERE l.action='upload' …` returns filename +
        club name + email per upload.
      - No custom tables needed; **wp-cli route confirmed** (via `php8.3 /usr/bin/wp db query`).
- [x] Plugin config read from `wfu_params_*` (hex-encoded JSON): file types
      `*.xls,*.xlsx,*.ods,*.numbers`; max 50 MB; `forcefilename=false`;
      **`duplicatespolicy=overwrite`** (silent re-upload overwrite risk);
      notifications ON → `richard@leyton.org`, template without filename/
      userdata (hence no info in emails today).
- [x] Uploads folder: 141 files, 3.5 MB (138 `.xlsx`, 1 `.xls`, 1 `.ods`, 1 `.numbers`).
- [x] **Owner actions (recommended, not blocking):** switch `duplicatespolicy`
      to `maintain both`; optionally enrich the notification email with
      `%filename%` + userdata (useful audit trail); optionally add a required
      "Club number" dropdown to the form for deterministic matching.

### Phase 1 — Skeleton and config

- [x] Branch `feat/fetch-submissions` (or similar); never work on `main`.
- [x] `tools/fetch-submissions.py` skeleton: argparse (`--season`, `--event`,
      `--dry-run`, `--no-add`, `--map FILE=CLUB` (repeatable),
      `--since/--all`), `.env` loading consistent with `tools/src/utils_config.py`
      conventions (read via `python-dotenv` as the rest of the repo does — check
      how `utils_config.py` loads it and mirror that), logging via
      `utils_logging.init_logging()`.
- [x] `.gitignore`: add `.fetch-submissions-ledger.json` (coordinate with
      owner's existing uncommitted `.gitignore` changes — do not clobber).
- [x] Ledger read/write (JSON; key = sha256 of file content; value = source
      name, size, mtime, staged-as path, staged-at timestamp).
- [x] Config resolution: CLI flags > `.env` keys > built-in defaults
      (host/path defaults from Phase 0). Unit tests for resolution order.

### Phase 2 — Pull (rsync)

- [x] `rsync -az --ignore-missing-args --files-from=<list>` pull into a
      **git-ignored** staging dir (`.fetch-staging/`), never straight into
      `data/`; only the uploads selected by the marker query are transferred.
      `--dry-run` reports matches without touching the network for files.
- [x] Filter to spreadsheet extensions (`.xlsx` actionable; `.ods`/`.numbers`
      collected and reported as "manual handling needed").
- [x] Already-processed uploads are never re-fetched: selection is by
      `uploadtime > marker` plus the `pending` list; content hashes are stored
      in the ledger for audit.
- [x] Clean error messages when rsync/SSH fails (host unreachable, key
      rejected, path wrong) with the exact command that failed.

### Phase 3 — Userdata retrieval (wp-cli over SSH — confirmed available)

Phase 0 confirmed the join works: `php8.3 /usr/bin/wp db query "SELECT l.uploadid,
FROM_UNIXTIME(l.uploadtime) AS uploaded, SUBSTRING_INDEX(l.filepath,'/',-1) AS file,
MAX(IF(u.property='Club name',u.propvalue,NULL)) AS club_name,
MAX(IF(u.property='Contact email',u.propvalue,NULL)) AS email
FROM wp_west_wfu_log l JOIN wp_west_wfu_userdata u ON u.uploadid = l.uploadid
WHERE l.action='upload' GROUP BY l.uploadid ORDER BY l.uploadtime DESC"`.

- [x] Fetch all rows (join log↔userdata, `action='upload'`) via one `php8.3 /usr/bin/wp db query … --skip-column-names` over SSH; parse TSV.
- [x] Config keys for the query inputs so the SQL isn't hard-wired to one host:
      table names in `.env` with the discovered defaults (`wp_west_wfu_log`,
      `wp_west_wfu_userdata`).
- [x] Only files that exist remotely matter (the tool pulls via rsync, then
      joins to this metadata by filename).
- [x] Never write userdata to disk; keep in memory/stdout only.
- [x] Fallback if wp-cli/DB becomes unavailable later: filename-only matching with
      everything flagged "unverified — confirm club before committing". (The
      notification-email route is unnecessary now that the DB route is confirmed.)
- [x] Note: use `action='upload'` only — `download`/`delete` rows exist (508 total) and must be ignored.

### Phase 4 — Club matching

Cross-check incoming files against the **userdata** (Phase 3: club name +
contact email from `wp_west_wfu_userdata`) and the **filename tokens**, both
fuzzy-matched against `data/reference/clubs.csv`:

- [x] Normaliser: lowercase; strip punctuation; collapse whitespace; drop
      trailing legal-form tokens (`ac`, `a c`, `athletic club`, `harriers`,
      `rr`, `rc`, `cc`, `running club`, …) as *secondary* keys only.
- [x] Candidate generation from `data/reference/clubs.csv`: normalised full
      name, token subsets, alias-table hits, and number prefix if the remote
      filename starts with digits (`3.brr.xlsx` → club 3, strong prior).
- [x] Scoring: weighted combination of filename-token overlap, userdata-name
      similarity (`difflib.SequenceMatcher`), email-domain hint; threshold
      (start: accept ≥ 0.85 with clear margin ≥ 0.10 between best and
      runner-up; else unmatched). Thresholds in module constants, tuned on
      real data in Phase 6.
- [x] Seed club aliases (from live submissions): Bellahouston RR
      (`bellahouston road runners`, `bella road runners`), Irvine RC
      (`irvine running club`), VP-Glasgow (`victoria park city of glasgow`,
      `vpcog`, `vp glasgow`, `victoria park`) — stored in the `Aliases`
      column of `data/reference/clubs.csv` (owner preference 2026-12-11).
- [x] `--map <file>=<club-number>` override for manual resolution; recorded in
      the ledger so re-runs stay consistent.

### Phase 5 — Staging, git add, report

- [x] Build target name `data/<season>/<event>/club-submissions/<club>.<sanitised-stem>.xlsx`;
      collision handling (never overwrite an existing file — suffix `-2`,
      warn loudly).
- [x] `git add` staged files unless `--no-add`.
- [x] Final report: per-file line (club no., matched name, source filename,
      bytes, staged-as path), unmatched list with the form's userdata for
      manual resolution, counts. Exit non-zero if anything unmatched or any
      error occurred; zero only when everything staged cleanly.
- [x] No network writes, no commits, no pushes — by construction.

### Phase 6 — Tests and quality gates

- [x] Unit tests (in `tests/unit/`, auto-marked): config resolution; ledger;
      normaliser; matcher (fixtures incl. real-world name variants like
      "Shettleston Harriers" / "shettleston harriers AC" / "S. Harriers");
      target-path building; report exit codes; rsync/wp-cli invocation mocked
      via subprocess doubles.
- [x] Fixture data under `tests/unit/fixtures/` (no real personal data —
      synthetic names/emails; real club names from `clubs.csv` are fine).
- [x] `uv run pytest` green; `make lint` (ruff) clean; `make typecheck` — no
      new ty diagnostics vs `ty-baseline.json`.
- [x] Suggest an integration-ish test with a fake rsync (a shell script in
      tmp_path that copies fixture files) if cheap; keep it out of CI if it
      needs network/SSH.

### Phase 7 — Docs and landing

- [x] `docs/PROCESSING-A-NEW-EVENT.md` §3b: replace "not built yet" with the
      real usage (flags, examples, failure modes); §3a remains as fallback.
- [x] `tools/README.md`: add the tool with a one-line description.
- [x] Moved to `docs/planning/completed/` with this update (owner sign-off
      given as "complete the plan", 2026-12-11).
- [x] CHANGELOG: Unreleased entry.
- [x] PR opened: [#83](https://github.com/rleyton/westleague/pull/83) (2026-12-11); owner merges.

## Progress tracking

**Current phase:** complete; PR #83 open, awaiting owner review/merge
**Last updated:** 2026-12-11

| Phase | Status |
|---|---|
| 0 Pre-flight (server facts) | **Done 2026-12-11** — SSH ok; path confirmed; userdata route confirmed (wp-cli + `php8.3`); PHP-7.4 gotcha found; wp-cli REPLACE() quirk found |
| 1 Skeleton & config | **Done** — `tools/fetch-submissions.py` + `tools/src/fetch_submissions.py`; `.env` keys; ledger + staging git-ignored |
| 2 Pull via rsync | **Done** — `--files-from`-scoped rsync; **default = uploads since last run** (owner requirement 2026-12-11); `--since/--all` for backfills |
| 3 Userdata retrieval | **Done** — single wp-cli query (log ⨝ userdata); TSV tolerant of tabs in free-text fields |
| 4 Club matching | **Done** — normaliser, coverage floors, numeric-prefix hint, alias list in the `Aliases` column of `clubs.csv` (VPCOG set + Bellahouston/Irvine variants; VP-Glasgow confirmed as Victoria Park City of Glasgow, 2026-12-11); validated against the 16 real uploads since 2026-11-01 (dry-run: 15 match, 1 `.ods` skipped) |
| 5 Staging & report | **Done** — `<club>.<stem>.xlsx`, collision-safe, `git add` (`--no-add` to skip), non-zero exit on unmatched |
| 6 Tests & gates | **Done** — `tests/unit/test_fetch_submissions.py` (22 tests); full suite 398 passed; ruff clean; ty clean |
| 7 Docs & PR | Guide + tools README updated 2026-12-11; PR pending |

**Verified end-to-end (read-only, 2026-12-11):** `--since 2026-11-01 --dry-run`
covered all 16 uploads since 2026-11-01: 15 would stage with correct clubs
(incl. VPCOG→54 via alias), 1 skipped as `.ods`. No data was written to the
server or the repo.

## Completion criteria

- [x] `tools/fetch-submissions.py --dry-run` against the real server lists new
      uploads with correct club matches and changes nothing (2026-12-11:
      16 uploads; 15 staged-ready, 1 unsupported `.ods`).
- [ ] A real run stages correctly-named files into
      `data/2026-27/<event>/club-submissions/`, stages them (`git status`
      shows A entries), and leaves unmatched files clearly reported.
- [ ] Re-run is a no-op (ledger) unless new uploads appeared.
- [x] No contact emails or userdata persisted anywhere in the repo
      (`git grep` clean — they flow memory → stdout only; the ledger stores
      only filenames, hashes and club numbers); userdata appears only on stdout.
- [x] `uv run pytest`, `make lint`, `make typecheck` all green; no new ty
      baseline entries (400 passed; coverage 96.78%).
- [ ] Guides updated; tool documented in `tools/README.md`.
- [ ] Owner has run it once end-to-end on a real event.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Plugin renames/dedupes files on upload (`overwrite` is the **current** setting — silent overwrite risk) | Switch to `maintain both` (owner action, Phase 0); ledger keyed on content hash, not name |
| Userdata query fails (DB perms/schema drift) | Tool degrades to filename-only matching, everything flagged "unverified"; owner sees the error with the exact `wp db query` used |
| Form's freeform club name too garbled to match | `--map` manual override; "unmatched" bucket always surfaced for human resolution |
| Wrong club auto-matched | High threshold + margin + `--map` override + human review before commit (nothing is committed by the tool) |
| Remote path drifts (WP update moves uploads) | All host/path in `.env`; failure messages print the exact rsync command tried |
| wp-cli invoked with default PHP 7.4 → fatals | Documented: always `php8.3 /usr/bin/wp …`; single helper wraps the call; no wp-cli needed for rsync |
| Owner's in-flight untracked files collide | Tool never touches `data/` beyond `git add`-ing its own staged outputs; never cleans |
| Personal data in terminal scrollback/logs | Report is local-only; userdata never written to disk; docs remind about screen-sharing |

## Notes and open questions

- **Staged filename stem**: keep sanitised original stem (e.g.
  `14.Shettleston-submission.xlsx`) — provenance beats tidiness. Reviewer may
  veto to `14.xlsx`.
- **Alias table**: start from git history of past submission filenames; keep
  the table small and obviously correct; it ships in the PR for review.
- **Non-xlsx**: counted and reported, skipped. LibreOffice headless
  conversion could be added later as `--convert` if the owner wants it.
- **Email-notification fallback** implies enabling "notify on upload" in the
  plugin config if not already on; costs one admin-email per submission.
- `.env` vs CLI: `.env` holds host/path (like the rest of the tooling);
  CLI flags override for one-offs.
- 2026-27 only for `.gitignore`d submission workbooks — when 2027-28 starts,
  review `.gitignore` (as noted in `.gitignore` itself and the README).

## Appendix A — decisions deliberately not taken

Auto-commit from WordPress/Worker (rejected — owner wants manual PRs), email
intake (viable future option, esp. for `event.xlsx`), Google Forms (sign-in
wall), form SaaS + webhook (no free uploads+webhooks combo), GitHub issue
forms / git-based CMS / Staticman (accounts required / unmaintained), static
page with no backend (impossible). Full evidence with URLs: the three
`DEC2026-WEB-UPLOAD-RESEARCH-*.md` notes in this directory. This plan began
as an options paper on 2026-12-11; the owner's choices same day are folded
into the "Decisions recorded" section above.
