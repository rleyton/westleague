# Task Plan: DEC2026 Tidyup 3 — ruff + ty setup, dead-code removal

## Overview

Install and configure **ruff** (linting) and **ty** (type checking) as uv-managed
dev dependencies, then action the fixes they surface together with the dead code
identified by the December 2026 dead-code analysis (vulture sweep + knowledge-graph
queries + def-usage sweep). Everything lands on one branch and one PR.

## Requirements

### As Provided

- Work on a branch — never commit directly to `main` (Richard, standing rule)
- Install and set up ruff and ty
- Action any fixes, then create a PR for the fix with a solid summary
- Use the planning skill, and any other applicable skill

### As Understood

- ruff and ty join the uv dev group (`uv add --dev ruff ty`); configuration lives
  in `pyproject.toml`; the Makefile and CI gain the checks.
- "Action any fixes" covers:
  - **Category A** dead code from the analysis — confirmed-dead assignments,
    imports and constants with zero behaviour change.
  - **Category B** fossil cluster — code that is dead in production but kept
    alive only by tests: the `unmark()` subsystem in `adapter_format.py` and its
    knock-ons (`get_competition_breakout`, `CompetitionsBreakouts`, the `markdown`
    dependency). Non-behaviour-changing, so in scope.
  - Whatever safe fixes ruff and ty surface.
- **Category C is deliberately out of scope**: the 4 unreachable lines in
  `adapter_results.py` change behaviour for real submissions if "fixed", and are
  a documented owner decision (`docs/TESTING.md`). They stay.
- Test-suite noise (vulture false positives on fixtures/mocks) is not actioned.

## Phases of Work

### Phase 1: Branch and plan — ✅ Completed 2026-12-10

- [x] Branch `tidy/dec2026-tidyup3` off `main` (at `8495831`, post-upgrade merge)
- [x] This planning document (`docs/planning/completed/DEC2026-TIDYUP3_PLAN.md`)

### Phase 2: Install and configure ruff + ty — ✅ Completed 2026-12-10

- [x] `uv add --dev ruff ty` — ruff 0.17.7, ty 1.3.0
- [x] Configure in `pyproject.toml`:
      - [x] `[tool.ruff]` — **decision:** ruff 0.17's unconfigured defaults are
            much broader than the traditional E4/E7/E9/F set (199 findings across
            ~20 rule families on first run). A curated selection is recorded
            instead: `F` (pyflakes — the dead-code net), `E4`, `E7`, `E9`, `W6`.
            Wider families (I/LOG/TRY/S/SIM/PLC/PLR/PLW/RUF013/B) are recorded
            as per-family future decisions in the config comment.
      - [x] `[tool.ty]` — baseline configured (see Phase 5).
- [x] Makefile: `lint` and `typecheck` targets + `help` text + `.PHONY`
- [x] CI: the `test-quality` job's commented-out lint placeholder replaced with
      real `uv run ruff check .` and `uv run ty check` steps (no longer
      `continue-on-error`)
- [x] `.gitignore`: `.ruff_cache/` added (ty creates no cache directory)

### Phase 3: Dead-code removal — ✅ Completed 2026-12-10

- [x] Category A — all confirmed-dead spots removed:
      - [x] `tools/process-results.py`: `SOURCE_DATA` assignment (+ comment),
            `leagueResults = {}`
      - [x] `tools/src/utils_config.py`: `BASE_ADJUSTMENTS`,
            `DEFAULT_START_YEAR`, `DEFAULT_EVENT`
      - [x] `tools/src/adapter_times.py`: `newtimes` assignment
      - [x] `tools/src/adapter_points.py`: `totalRunners`, `competitionBreakout`
      - [x] `tools/src/adapter_team_results.py`: `clubName` assignment
      - [x] `tools/team-results.py`: `clubParticipantsColumns` (rename leftover)
      - [x] `tools/src/adapter_format.py`: dead comments (old `markdownFromFile`
            call replaced by `render()`, stray `# markdown = Markdown()`)
- [x] Category B — the fossil cluster removed:
      - [x] `unmark()` + `__md` + the `unmark_element` registration + the
            markdown imports from `adapter_format.py`
      - [x] Corresponding tests removed from `tests/unit/test_adapter_format.py`
      - [x] `get_competition_breakout()` + `CompetitionsBreakouts` removed
            (their only production caller was the dead `competitionBreakout`
            line) + their tests
      - [x] `uv remove markdown` — the dependency was used exclusively by the
            cluster
- [x] One knock-on fixed: `test_extracts_names_column` patched
      `adapter_excel.NAMES`, an import ruff correctly removed as unused — the
      patch was inert (the module never reads `NAMES`), so it was removed from
      the test rather than restoring dead code to satisfy it.

### Phase 4: Ruff triage and fixes — ✅ Completed 2026-12-10

- [x] First run with the curated config: 55 findings (199 unconfigured).
- [x] 45 auto-fixed (`--fix`, safe fixes only): 37 unused imports (F401),
      3 placeholder-less f-strings (F541), unused `except ... as e` bindings
      (F841).
- [x] 10 fixed by hand:
      - 3 × F841 unused `result`/`base` assignments in tests (call kept,
        binding dropped; the `base` line was a pure pathlib expression, removed
        whole)
      - 3 × E721 `type(x) == int/float/bool` → `is` (exact semantics kept;
        `isinstance` would be looser — `bool` is an `int` subclass)
      - 4 × E722 bare `except:` → `except Exception:` (all in defensive
        test blocks; only KeyboardInterrupt/SystemExit propagation changes)
- [x] `uv run ruff check .` — **All checks passed**

### Phase 5: ty triage and fixes — ✅ Completed 2026-12-10

- [x] First run: 85 diagnostics. 25 were `invalid-parameter-default` —
      annotations that lied (`x: str = None`): fixed to `x: str | None = None`
      across 6 modules (annotation-only, zero runtime effect).
- [x] The honest annotations surfaced the real contract underneath: the
      function bodies require non-None values (e.g. string concatenation with
      `base_file_name: str | None`), plus ~35 pandas-inference limits
      (`DataFrame.__init__` with lists, `groupby` on unions, `Styler.hide`).
      Forcing these quiet would mean behaviour changes (None guards) or
      signature changes — out of scope for a tidy-up.
- [x] **Decision:** record the 60 pre-existing diagnostics in a ty
      **baseline** (`ty-baseline.json`, a preview feature); `ty check` now
      fails only on NEW diagnostics. Regenerate deliberately with
      `uv run ty check --update-baseline` and review the diff.
- [x] `uv run ty check` — **All checks passed** (60 baselined)

### Phase 6: Verification — ✅ Completed 2026-12-10

- [x] `make test` — **308 passed** (316 − 8 removed fossil tests), **99.43%
      coverage** (gate 85%)
- [x] `make` — full pipeline; every CSV/HTML/markdown artefact byte-identical;
      the 19 PDFs differed only by the footer timestamp (19/19 verified
      identical to HEAD apart from the stamps) and the churn was reverted —
      dead-code removal moves no output
- [x] `git status` shows only intended changes

### Phase 7: Commit, push, PR — ✅ Completed 2026-12-10

- [x] Three logical commits: code changes, toolchain setup, plan doc
- [x] Branch pushed; PR opened with a solid summary (#70)
- [x] CI green on the new ruff/ty workflow steps — confirmed: run
      48633586772 (`test (3.14)`, `test-quality` with the new ruff+ty gates,
      codecov 100% of diff) all pass

### Phase 8: Documentation guidance — ✅ Completed 2026-12-10

Richard's directive (2026-12-10): the documentation must ensure ruff/ty are
run and must stay **at least as good as now — all new code should be clean**.

- [x] Enforcement verified empirically before documenting: a probe file with
      an unused import + a lying `x: str = None` annotation was caught by
      both tools (ruff: 2 findings; ty: 1 NEW diagnostic — the baseline
      correctly did not cover it); both suites green again after removal.
- [x] `AGENTS.md`: new "Code quality" section under Essential Commands (the
      bar, the no-`# noqa`/no-narrowing rule, the baseline-is-a-ceiling rule,
      the new-code-clean rule) + an Important Notes bullet.
- [x] `docs/TESTING.md`: new "Linting and Type Checking" section + the CI
      pipeline list now names the `test-quality` gates.
- [x] Committed and pushed to the same branch/PR.

## Progress Tracking

**Current Phase:** All phases complete
**Status:** Completed
**Last Updated:** 2026-12-10

| Phase | Status |
| --- | --- |
| 1 — Branch and plan | ✅ |
| 2 — Install and configure ruff + ty | ✅ |
| 3 — Dead-code removal | ✅ |
| 4 — Ruff triage and fixes | ✅ |
| 5 — ty triage and fixes | ✅ |
| 6 — Verification | ✅ |
| 7 — Commit, push, PR | ✅ |
| 8 — Documentation guidance | ✅ |

## Notes

- **ruff rule selection is deliberately narrow.** ruff 0.17's unconfigured
  defaults flag 199 findings on this legacy codebase; the curated
  `F/E4/E7/E9/W6` set keeps the signal (dead code, real errors, deprecations)
  without demanding a legacy refactor. Enabling the remaining families is a
  per-family decision for future rounds — the candidates are listed in the
  `pyproject.toml` comment.
- **ty uses a baseline, not suppression comments.** The 60 baselined
  diagnostics are pandas-inference limits and `= None` defaults whose bodies
  require real values; fixing them properly means contract changes, which is
  future work, not tidy-up.
- **The gates are one-way ratchets.** ruff must stay at zero findings and the
  ty baseline must only shrink (each fixed diagnostic regenerated in the same
  commit); new code is clean from day one. Codified in AGENTS.md and
  TESTING.md so neither agents nor humans can weaken them without an owner
  decision.
- **Category C remains parked**: the 4 unreachable lines in
  `adapter_results.py` (documented in `docs/TESTING.md`) change behaviour for
  real submissions if "fixed" — owner decision, untouched.
- **Addition beyond the original plan:** `.gitignore` gained `.ruff_cache/`,
  and AGENTS.md's Makefile block now lists `make lint` / `make typecheck`.
- **Test count change is expected:** 316 → 308 (6 unmark-subsystem tests +
  2 `get_competition_breakout` tests removed with the code they covered).

## Completion Criteria

- [x] ruff and ty installed, configured, and green
- [x] Dead code removed; pipeline output unchanged
- [x] Test suite green with coverage ≥ 85% (99.43%)
- [x] PR open with a solid summary; CI green (run 48633586772)
- [x] Documentation guidance codifies the gates: ruff/ty must be run and must
      stay at least as good as now; all new code is clean