# Review: Excel Migration Plan (docs/planning/completed/EXCEL_MIGRATION_PLAN.md)

**Reviewer's scope:** read the plan, inspect the committed work on branch
`excel-migration`, and re-verify its claims independently. No files were
modified; this review is the only artefact added.

**Verdict:** the plan is well-documented, honestly scoped, and its central
claims hold up under independent re-verification. It is safe to proceed to
the owner-side follow-ups (lockfile refresh, end-to-end run, PR), with the
items listed in §6 — in particular the lockfile hygiene and the stale internal
details — before the merge.

---

## 1. What the plan sets out to do

Replace the Google Sheets ingestion step (gspread → `tools/sheets-to-csv.py` →
`adapter_sheets.py`) with a local Excel intake
(`tools/event-to-csv.py` → `adapter_event_excel.py`, openpyxl-based), produce
byte-identical CSV outputs, and then delete the Sheets integration entirely.
Downstream pipeline (`club-submissions-to-csv.py`, `process-results.py`,
`team-results.py`) must not change.

The plan documents an 8-phase path: scope confirmation → adapter → tests →
entry point + config → equivalence validation → Sheets removal → docs →
verification + wrap-up. It declares honest deviations (pipenv unavailable on
the machine, downstream run blocked, PR deferred).

**State at review time (2026-12-10):** branch `excel-migration` has two local
commits on top of `main` (f5c184b) — `eb8acc6` ("Replace Google Sheets
integration with local Excel processor") and `bb23285` ("Update documentation
… complete plan"). The working tree is otherwise clean except one unrelated
staged symlink (§5, item O).

---

## 2. Verification of the plan's central claims

### 2.1 Full test suite — **confirmed (271 passed, 89.04% coverage)**

Re-ran in the project-constrained isolated venv (Python 3.11.15, pandas
1.5.3, numpy 1.26.4, openpyxl 3.1.5; repo files untouched, output redirected
to temp):

```
271 passed, 55 warnings in 0.47s
TOTAL  721 stmts, 79 missed, 89.04%  (gate: --cov-fail-under=85)
```

- `adapter_event_excel.py`: **100% coverage** (131 stmts, 0 miss) — matches the
  plan's 62-test, 100% claim.
- The 11 modules at 100% match TESTING.md exactly (`adapter_clubs`,
  `adapter_event_excel`, `adapter_format`, `adapter_gender`, `adapter_json`,
  `adapter_pretty_html`, `adapter_team`, `adapter_team_results`,
  `utils_config`, `utils_consts`, `utils_functions`).
- `adapter_results.py` (77.06%), `adapter_pdf.py` (0.00%) — the 0% gap is
  correctly recorded in TESTING.md.
- 271 passing tests across 13 test modules — matches.
- Note: the numbers were produced on Python 3.11 with slightly newer pytest /
  pytest-cov than the lockfile pins (pytest 8.4.2, pytest-cov 7.0.0). The
  formal Python 3.9 `pipenv run pytest` (and CI) remains the authority.

### 2.2 Ingestion equivalence vs. the committed baseline — **confirmed**

The plan's Phase 5 claim was re-run end-to-end: real workbook copied to
`data/2026-27/1/event.xlsx` (owner's file, identical size 299,372 bytes to
the root workbook), fresh temp workbench, new pipeline executed:

```
7 × times.csv  — IDENTICAL to committed baseline
7 × places.csv — IDENTICAL
volunteers.csv — IDENTICAL
7 × meta.csv   — values identical; row ordering differs (pandas 1.5.3 sorts
                 the dict-derived index; committed baseline predates this)
```

The ordering difference reproduces byte-for-byte: e.g. `U12_Boys.meta.csv`
regenerated is `Date,Distance,Event,Implicit Gender?,Recorded Times,Recorded
places,Start time` vs committed `Event,Distance,Date,Start time,Implicit
Gender?,Recorded Times,Recorded places`. Sorted comparison confirms identical
values — the plan's "environment artefact on a dead load" framing is accurate
(see §5, item D for one nuance).

### 2.3 Dependencies / lockfile — **confirmed, with a hygiene gap**

- `Pipfile`: `gspread` removed. ✅
- `Pipfile.lock`: JSON re-validated by the plan and by me; no `gspread`,
  `google-auth`, or `google-auth-oauthlib` remain. ✅
- `_meta.hash` is stale (left intentionally; pipenv unavailable here). ✅ as
  documented — but the surgery also left **10 orphaned transitive packages**
  that nothing imports (`requests`, `requests-oauthlib`, `oauthlib`, `rsa`,
  `pyasn1`, `pyasn1-modules`, `certifi`, `charset-normalizer`, `idna`,
  `urllib3`). `pipenv lock` will prune them; until then the lock is not clean
  (§5, item A).

### 2.4 File deletions and dead imports — **confirmed**

Deleted: `tools/src/adapter_sheets.py`, `tools/sheets-to-csv.py`,
`tools/process-captured-datato-csv.py`, `tests/unit/test_adapter_sheets.py`.
`tools/process-captured-datato-csv.py` was a near-exact duplicate of the old
entry point (only logging strings differ — verified by diff), deletion justified.
The single-line dead `from src.adapter_sheets import load_volunteers,
load_results` was removed from `process-results.py`, `team-results.py`,
`club-submissions-to-csv.py` — verified the removed lines appear nowhere else
and no caller remains (grep). The old `load_meta_row` dead stub and the stray
`next` no-op were dropped as planned.

### 2.5 Docs — **confirmed (with one small drift)**

`CLAUDE.md`, `tools/README.md`, `TESTING.md` all reflect the new pipeline;
coverage figure corrected to 85% (both places in CLAUDE.md); the service
account note is gone; `adapter_sheets` mentions inside provenance docstrings
remain deliberately. Root `README.md` verified to have no ingestion references.

One drift: the Phase 7 completion notes say TESTING.md now records **"89.04%,
271 tests, 13 modules"** — accurate — but the "Test Organization" tree in
TESTING.md still lists only 3 test modules (3 of 13) and the CI section still
says tests run on "Python 3.9, 3.10, and 3.11" (CI matrix is 3.9 only). These
are flagged in the plan as deliberately out of scope; they should not be
carried into the merge unresolved (§5, item C).

### 2.6 Config / .env / launch config — **confirmed**

`utils_config.py` adds `EVENT_WORKBOOK` (override or derived
`data/{year}/{event}/event.xlsx`); `.env` carries no `EVENTSHEET` (the whole
block — active line + six commented historical URLs — removed); the commented
`EVENT_WORKBOOK` example is kept. `.vscode/launch.json` retargeted to
`event-to-csv.py`. The old pipeline's `gspread.service_account()` +
`open_by_url` code path is gone.

### 2.7 `.env` committed-but-ignored — **confirmed, not fixed**

`.env` is in `.gitignore` yet tracked (pre-existing). The plan flags this as
out of scope; it remains tracked.

---

## 3. What is genuinely good about the plan

- **Honest deviation reporting.** Every deviation is documented in the plan
  itself: pipenv/lockfile gap, Python-3.9 validation gap, downstream-run
  deferral, PR deferral, meta.csv ordering artefact. The plan does not claim
  something it did not check.
- **Behavioural parity, not just a smoke test.** The Excel adapter is tested
  against the committed baseline with byte-level diffs, not just unit tests.
  The Phase 5 gender-truncation (`ac6740b` port) and format-aware date
  rendering were caught *only* because of this diff — a good example of
  validating the real environment instead of trusting the code.
- **Real in-memory openpyxl tests** instead of mocks — materially better than
  the old mock-based suite; they exercise the same cell-access path the
  pipeline uses.
- **Nice error handling:** missing workbook fails with
  `FileNotFoundError: Event workbook not found: <path>` (verified).
- **Commit hygiene:** commit messages are clear; the two-commit split
  (implementation + docs) is reasonable.

---

## 4. Independent findings — issues the plan does not surface (or understates)

### A. Leftover dependencies in Pipfile.lock — the surgery left orphans (medium)

Verified: the lock still contains packages whose only chain was via gspread —
`requests`, `requests-oauthlib`, `oauthlib`, `rsa`, `pyasn1`, `pyasn1-modules`,
`certifi`, `charset-normalizer`, `idna`, `urllib3` — none imported anywhere in
the repo (verified by import sweep). pipenv's stale-hash warning will not
catch these; a re-lock will. This is a cosmetic-but-real hygiene gap: the
lockfile will claim these are direct/transitive dependencies until the owner
runs `pipenv lock`.

### B. meta.csv row-order artefact is documented but the real nuance is missing (low)

The plan says meta.csv is "a dead load" — which is true of the *in-memory
read* (`process-results.py:107`, `record["meta"]`), but meta.csv is still
load-bearing in one place: `fetch_events_from_dir()` globs `*.meta.csv` to
discover events. So meta.csv must continue to be written — it does. Also note:
re-running the new pipeline in the repo **will** produce uncommitted meta.csv
diffs (ordering) as a side effect. The plan acknowledges this deliberately
("not fixed"); the one thing it does not say is the git-noise expected if the
owner re-runs ingestion in the repo. Items: decide whether to re-lock the data
files or keep them at the committed baseline.

### C. Stale docs shipped alongside the migration (low, but cheap)

UNCHANGED (deliberate in the plan, but not resolved before merge):

- `TESTING.md` CI section: "Python 3.9, 3.10, and 3.11" vs. the actual
  CI matrix (3.9 only) — and the plan's own Phase 7 note admits this.
- `TESTING.md` Test Organization tree: 3 of 13 modules listed (stale).
- `CLAUDE.md` "Race Types and Competition Structure" section still lists
  U11/U13/U15/U17, while the season uses U12/U14/U16/U18.

These are all one-line fixes; leaving known-wrong text in the docs that the
migration is explicitly refreshing is worth not shipping as-is.

### D. `.vscode/launch.json` — `pytest: Run Unit Tests Only` runs nothing (low)

Flagged in the plan ("worth fixing in the same pass") but not fixed: the
configuration filters `-m unit`, and **zero** tests in the repo carry the
`unit` marker (verified — grep finds no `pytest.mark` anywhere). Pre-existing,
not introduced by this migration, but the config is broken in a visible way.

### E. Dead constants left behind (low)

`RESULT_TIME_RANGE` and `RESULT_PLACE_TEAM_RANGE` remain in
`utils_consts.py` with nothing importing them (the old adapter was their only
consumer; the new one uses column/row constants). The plan explicitly allows
this ("may be replaced by column/row constants") but did not remove them.

### F. `test_adapter_event_excel.py` has a gap at the real-world path (low)

The strongest real-world case — times stored as **`datetime.timedelta`**
(`[h]:mm:ss` cells, as confirmed in the real workbook) — is covered only via
`normalise_cell` unit tests (bypassing `load_result_times`) and the end-to-end
Phase 5 diff. There is **no unit test of `load_result_times` (or the full
pipeline) rendering a `timedelta` cell in column D**. The race_sheet helper
only builds `datetime.time` and text cells. The byte-identical diff proves
this works in practice, but a pinned unit test would make the regression
visible to the suite.

Related: no test pins the `datetime.datetime` non-midnight render
(`"2026-01-17 11:45:00"`) through `load_result_meta`; only `normalise_cell`
directly.

### G. Stale `.mypy_cache` references (cosmetic)

`.mypy_cache/3.14/src/adapter_sheets.*` still exist — git-ignored local
artefacts. Harmless; no action needed beyond noting.

### H. `.env` remains tracked despite being git-ignored (pre-existing, out of scope)

Not a migration regression — flagged in the plan for the owner. Worth stating
explicitly that the migration did not fix it: `.env` is tracked, contains
no secrets but is ignored by convention. Suggest `git rm --cached .env` in a
separate PR.

### I. Plan bookkeeping vs. reality (low)

- Phase 5 header says "COMPLETE" but its own checklist leaves
  `- [ ]` on the end-to-end run item. Phase 8's completion criteria then
  claim "End-to-end pipeline … verified", which is misleading without the
  "delegated to owner" qualifier. Both can be satisfied by editing the
  checklist to "[~]" or ticking with a note — as written, the doc reads as
  fully complete while honestly deferring the most expensive check.
- Phase 5 notes cite the baseline as "commit `729350a`" — some baseline CSVs
  were last modified in `c0eec48` (2026-11-06, "U12B fix for VPCOG"), the
  plan's citation is approximately right (`729350a` covers a subset).
- `TESTING.md`'s coverage figure (89.04%) is accurate today, but it is a
  point-in-time snapshot — any future coverage drop below 85% will make the
  doc stale again without any action from this migration.

### J. One unrelated staged symlink (must not be swept into the PR)

`git status` shows a staged, uncommitted `results/provisional/2024-25 ->
../confirmed/2024-25` symlink — unrelated to the migration and not part of
either commit. If the owner runs a broad `git add -A` or commits without
checking the index, it lands in the `excel-migration` branch. It should be
reviewed and either dropped from the index (`git reset`) or committed as its
own, deliberately.

---

## 5. What was NOT verified (by design, honestly documented)

These are accurately noted by the plan, so listing them here as *open items*,
not flaws:

1. **Formal `pipenv run pytest` on Python 3.9** — skipped; CI is the check.
2. **`pipenv lock` / refreshed `_meta.hash`** — the `gspread`/`google-auth`
   blocks are removed but the hash is stale; `pipenv` will warn (not fail).
   **Action: owner runs `pipenv lock` (or `pipenv install`) once, then commits.**
3. **End-to-end pipeline** (`club-submissions` → `process-results` →
   `team-results`) — blocked in this environment (club-submissions input not
   in the repo; `wkhtmltopdf` missing). **Action: owner re-runs it in a
   provisioned environment.**
4. **Push / PR** — deferred per owner instruction. Confirm the branch
   `excel-migration` (2 commits) is the intended target and not main.
5. **Committed meta.csv files in the repo** still match the old pipeline;
   a fresh new-pipeline run will diverge in row ordering only (cosmetic, but
   will show up as a diff).

---

## 6. Recommended owner checklist before merge

1. Run `pipenv lock` (or `pipenv install`) in a Python 3.9 environment;
   commit the refreshed `Pipfile.lock`. Confirm the lock then prunes the
   orphaned transitive packages listed in §4-A.
2. Re-run the full pipeline (`event-to-csv` → `club-submissions-to-csv` →
   `process-results` → `team-results`) in a provisioned environment and
   compare results with the known-good output (2025-26 or 2026-27 event 1).
   Note: this is the only check that actually exercises `process-results.py`
   on migrated data.
3. Decide on the stray `results/provisional/2024-25` symlink (drop from index
   or commit deliberately).
4. Resolve the three doc drifts in §4-C (CI Python versions, stale test
   tree, CLAUDE.md age categories) and the broken `pytest: Run Unit Tests
   Only` launch config in §4-D — all trivial.
5. Remove the dead `RESULT_TIME_RANGE` / `RESULT_PLACE_TEAM_RANGE` constants
   (§4-E), or leave them with a comment.
6. Consider adding one unit test for `load_result_times` rendering a
   `timedelta` cell (§4-F).
7. Settle the meta.csv ordering policy (§5-5): either re-lock the data files
   (new pipeline, sorted order) or keep the committed baseline. Either
   is defensible; do it deliberately.
8. Commit the PR against `main` with the plan's references and the
   delegated items called out in the PR description.

---

## 7. Summary verdict

**The migration is sound and honestly documented, and its key claims check
out.** The new adapter is 100% covered, the full suite passes (271 / 89.04%),
the ingestion output is byte-identical for all time/place/volunteer files and
value-identical for meta.csv, and the Sheets integration is genuinely gone.

The migration is **not finished** in the formal sense: the lockfile is stale
and orphaned, CI has not run on this branch, and the downstream pipeline has
not been exercised end-to-end. Until the owner finishes those (items 1–3 of
§6), this should be reviewed as "complete ingestion migration, unverified
downstream", not "done".

The technical risk surface is small: the one real behavioural hazard — Excel
typed cells vs. gspread display strings — was identified up front, pinned by
tests, caught by the Phase 5 diff, and resolved (gender truncation, format-aware
dates). The residual risks are operational (lockfile hygiene, stale docs, no
3.9/CI run) rather than correctness risks.
