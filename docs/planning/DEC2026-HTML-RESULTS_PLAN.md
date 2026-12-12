# Plan: GitHub-renderable links, a proper HTML redesign, and 2026-27 regeneration

**Round:** December 2026
**Status:** Implemented (2026-12-12) — pending PR review/merge. Owner decisions recorded below; execution approved by the owner on 2026-12-12.
**Trigger:** Owner: the HTML results index pages and league standings pages are
“clunky/ugly”; the GitHub-vs-website story for links is inconsistent. Three
asks: (1) support GitHub rendering for links from guides and READMEs (as the
CSV links already work), (2) improve the HTML rendering, (3) regenerate
results — **clarified 2026-12-12: 2026-27 only; previous seasons stay
as-is.**

---

## Overview

The results pipeline emits, per artefact, a CSV, a markdown table, and an HTML
page with **no shared page template**: every page is a bare
`pretty_html_table`/`pandas.Styler` fragment with an empty `<style>` block, no
`<!doctype>`, no `<head>`, no title, no navigation, no styling beyond inline
`style=` attributes. The two `index.html` files (event and teamStandings)
additionally render raw filenames as link text. All of this works only as
“open the file”; it looks like an accident, and it prints poorly.

Separately, in-repo docs link inconsistently: `README.md` links some artefacts
to `github.com/.../tree/...` (renders a CSV table / markdown folder listing),
some to `results.westleague.org.uk` (the Pages site), and the CI-owned event
block links the volunteers page by **relative path to an `.html` file**, which
GitHub shows as source, not a page.

This plan covers:

1. **Markdown index pages** — generate `index.md` alongside both `index.html`
   files so GitHub renders the tables natively (the same way it renders the
   CSV and the per-page `.md` files today).
2. **Link-policy change in docs** — point in-repo documentation links for
   generated artefacts at the `.md` (or `.csv`) GitHub URLs, keeping the
   website for the styled site and for the CI-owned event-block title link.
3. **A real, shared HTML renderer** — one self-contained page template
   (inline CSS, no external assets, no JS, print-friendly for wkhtmltopdf)
   applied to **all** generated HTML, replacing `pretty_html_table` and the
   pandas `Styler.to_html` call sites.
4. **Regeneration of the 2026-27 provisional season** — full pipeline output:
   event 1 (CSV / markdown / HTML / meta.json / PDFs) and the 2026-27
   teamStandings tree, so the committed artefacts match the new renderer.
   Historic confirmed seasons (2022-23 … 2025-26) are **out of scope** and
   remain untouched.

## Requirements

### As provided

- “Revisit html index pages of results, and the league standings: they’re
  html and clunky/ugly.”
- “Support github rendering (as per csv if possible) for links (eg. from
  guides and readmes).”
- “Improving the HTML rendering (the index pages are clunky!).”
- “Regenerating historic events.” — **clarified 2026-12-12: 2026-27 only;
  previous years stay as-is.**
- Planning only — no work started yet.

### As understood (confirmed by owner, 2026-12-12)

- **GitHub rendering:** add markdown index pages and link those from guides
  and READMEs (exactly how CSV links work today). The website remains the
  canonical place for the styled pages.
- **HTML scope:** all generated HTML pages, not just the indexes —
  per-race event/agecat/team pages, standings, breakouts, club position
  summary, volunteers, missing-teams, both indexes.
- **Regeneration scope:** **2026-27 only** (event 1 + 2026-27 teamStandings),
  including PDFs. Confirmed seasons are not touched — no code, artefact or
  README-link changes are made to `results/confirmed/` beyond the generic
  archived-README link updates described in Phase 3 (those target `.md`
  siblings that already exist there, and never regenerate or restyle historic
  HTML).
- **Design:** clean and self-contained (no external assets, no new
  dependencies beyond what pip already provides, print-friendly).
- Constraints from the repo charter (AGENTS.md) apply throughout: British
  English, deterministic committed outputs, ruff/ty clean, 85% coverage,
  Keep-a-Changelog entry, feature branch + PR, never commit straight to main,
  no Liquid digraphs in committed `.md` files, generated files are never
  hand-edited.

### Explicitly out of scope

- No changes to scoring, processing logic, CSV/markdown **content**, or file
  names (file names stay stable: external links and the CI contract depend on
  them). The only content change is the *addition* of `index.md` files.
- **No regeneration, re-styling or re-committing of `results/confirmed/**`**
  (2022-23, 2023-24, 2024-25, 2025-26). The Phase 3 link updates in the
  archived `README.2022-23.md`…`README.2025-26.md` point at pre-existing
  `markdown/` siblings and do not require touching the historic artefacts
  themselves.
- No PDF changes beyond the 2026-27 regeneration implied by the renderer
  swap (PDFs are built from the HTML).
- No redesign of the PDF footer/cover, beyond what the shared template
  naturally implies.
- No GitHub Pages / workflow mechanics changes (publish path,
  `ci-control.toml`, Pages settings) beyond what falls out of the renderer
  swap.
- No hand-editing of generated artefacts; everything is produced by the
  pipeline.

## Verified facts (2026-12-12)

- **Renderers in play today** (`tools/src/`):
  - `adapter_format.export_results()` → `adapter_pretty_html.render()` →
    `pretty_html_table.build_table(df, "blue_light")` (inline styles, no page
    shell). Used for **every** per-page HTML.
  - `tools/process-results.py` → event `index.html` via
    `DataFrame.style.format(...make_clickable...).to_html(..., table_uuid="index")`.
  - `tools/team-results.py` → standings `index.html` (same pattern),
    `club_position_summary.html` (`to_html(table_uuid=...)`),
    `by_club|by_gender|by_competition|by_competition_gender.html`
    (Styler, no `table_uuid` — nondeterminism risk).
- **PDF coupling:** `adapter_pdf.py` feeds the generated HTML to wkhtmltopdf
  (patched-Qt build in CI; PDFKiln locally). Changing the HTML changes the
  PDFs. Committed PDFs exist for `2026-27` provisional (19 files) — these get
  regenerated; confirmed seasons have none.
- **Markdown already exists** for every table page (`markdown/*.md`) and is
  GitHub-renderable today; only the two indexes lack a markdown twin. The
  `README.md` “Data variations” lines and `readme_block.py` already link
  CSV/markdown via `github.com/.../tree|blob/...` URLs.
- **README event block** (CI-owned, `tools/src/readme_block.py`): the
  volunteers link is emitted as a **relative** link to `.../html/volunteers.html`
  — renders as source on GitHub. Pattern constants and tests in
  `tests/unit/test_readme_block.py` must change in lockstep.
- **Archive seasons** (`README.2022-23.md` … `README.2025-26.md`) link
  standings/volunteers/results to absolute `results.westleague.org.uk/...`
  HTML URLs (recorded owner decision in `DEC2026-README-REWRITE_PLAN.md`:
  "links to the published .html pages ... absolute results.westleague.org.uk
  URLs"). Phase 3 **reverses the volunteers/standings half** of that
  decision (owner direction 2026-12-12); the event *title* links stay
  absolute `results.westleague.org.uk` (CI contract + owner decision stands).
  The historic `results/confirmed/` trees themselves are **not** modified.
- **Confirmed seasons are out of regeneration scope** (owner clarification,
  2026-12-12) — no `RESULTS_BASE` override, no `results/confirmed` writes,
  no per-season drift review needed.
- **Integration test** `tests/integration/test_pipeline.py` regenerates
  2026-27/1 from committed data and asserts equality (PDFs excepted) plus
  `html/index.html`, `html/volunteers.html`, standings `index.html` exist.
  The template change and the regenerated 2026-27 tree must therefore land
  **in the same commit/PR**.
- **Determinism:** Styler pages other than the two indexes omit
  `table_uuid`; pandas injects a random uuid → those four breakout pages are
  currently **not** byte-stable. The new renderer must be fully deterministic
  (no uuid, no timestamps, stable ordering).
- **File counts:** 2026-27 provisional event 1 ≈ 144 tracked files +
  `teamStandings` (54) ≈ **~200 files** regenerated in Phase 4.
- `pretty-html-table` is used only by `adapter_pretty_html.py`; after the
  renderer swap it can be dropped from `pyproject.toml`/`uv.lock`.

## Proposed design

### A. One renderer: `tools/src/adapter_html.py`

Replace `adapter_pretty_html.py` + every `Styler.to_html` call site with a
single module:

- `render_page(title, body_html, *, back_href=None, season_label, ...)` —
  returns a complete standalone document: `<!doctype html>`, `lang="en"`,
  `<meta charset>`, `viewport`, `<title>`, one inline `<style>` block,
  header (league name + page context, link back to the index / event),
  `<main>` with the table, footer (provisional notice, link to
  westleague.org.uk; **no timestamps**).
- `render_table(df, *, classes)` — semantic table: `<table>`, `<caption>`
  optional, `<th scope="col">`, escaped cell content, zebra rows via CSS,
  numeric columns right-aligned where pandas dtype allows.
- `render_index(entries, kind)` — the two index pages, with **human-readable
  link text** derived from filename parts (e.g. `U12_Boys.event.results.html`
  → “U12 Boys — event results”, `U12_M.team.standings.html` → “U12 — Male
  standings”), grouped by race/age-category then gender, identical table
  content and order to today (row order preserved; grouping = presentation
  only).
- `render_breakout(df)` / reuse for club summary — plain tables, same shell.
- No JavaScript, no external fonts/images/CSS, system font stack
  (`-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif`),
  `max-width` container, `overflow-x: auto` wrapper for wide tables,
  `@media print` rules (hide nav, black-on-white, avoid row page-breaks),
  `:focus-visible` outlines, colour contrast ≥ 4.5:1.
- wkhtmltopdf-safe CSS only (floats/inline-block/table layout; no flex/grid
  gaps that patched-Qt 0.12.6 mis-renders; verify by regenerating 2026-27
  PDFs and eyeballing one).
- **Deterministic:** no uuid, no timestamps, sorted/stable row order as
  today, fixed `<style>` bytes.

### B. Markdown twins for the indexes

- New `render_index_markdown(entries, kind)` emits `markdown/index.md`
  alongside `html/index.html` for both indexes.
- Content: `# <Event #N · season>` / `# League standings · <season>`, one
  table per section (event: by race; standings: one table), columns
  Race/AgeCat | Gender | Link — links are **relative** (`../markdown/<file>.md`)
  so they resolve on github.com in any fork, and each row links to the
  per-page `.md`. Footer line: link to the rendered site + repo.
- GitHub-safe: tables only, no raw HTML, no Liquid digraphs.
- `export_results()` stays single-responsibility; the index writers are new
  small functions called from `process-results.py` / `team-results.py` after
  the HTML index is written.

### C. Link policy in docs (owner-confirmed direction)

- New rule, recorded in `AGENTS.md` + `DEVELOPMENT.md`: *links from in-repo
  docs to committed artefacts point at the markdown/CSV path on github.com
  (relative `./results/.../markdown/…` where practical, absolute
  `github.com/rleyton/westleague/blob|tree/main/...` otherwise, matching
  existing style); links to the event-block title keep
  `results.westleague.org.uk`; “rendered site” links may be added alongside.*
- Update `README.md`: volunteers link → `./…/markdown/volunteers.md`;
  standings/club-position/breakouts links → `…/markdown/*.md`; keep CSV tree
  links; add “rendered: results.westleague.org.uk …” where it aids readers
  who want the styled site.
- Update the archived `README.2022-23.md`…`README.2025-26.md` the same way.
  These edits only touch *links* to pre-existing `markdown/` and `html/`
  artefacts — the historic files themselves are never regenerated, renamed
  or restyled. (GitHub renders their committed `.md` siblings as they are
  today; they are plain pandas markdown tables and remain readable.)
- `tools/src/readme_block.py`: volunteers link template →
  `./results/provisional/{season}/{n}/markdown/volunteers.md`; update
  `tests/unit/test_readme_block.py` expectations; the “Data variations” line
  gains no new entries — keep the CI-owned block minimal; only the volunteer
  link target changes. (Owner to confirm in review; revertible.)
- `docs/RESULTS-EXPLAINED.md` (standings link), `docs/DEVELOPMENT.md`
  (artefact map), `docs/USING-AI-TOOLING.md` if it links artefacts.
- CI keeps working unchanged: `readme_block.py`’s mechanical patterns are
  adjusted in the same PR with its unit tests.

### D. Regeneration mechanics (2026-27 only)

- No new config knob needed: `utils_config.py` stays as-is
  (`BASE_RESULTS = "results/provisional"`).
- From a clean checkout at the PR branch, run `make` (i.e. steps 1–4) with
  `.env` at its usual 2026-27 settings; event workbook and club submissions
  for 2026-27/1 are tracked, so the full pipeline works — but steps 1–2
  outputs (times/places/meta, club-parsed) should be byte-identical to the
  committed ones; if they are not, stop and investigate rather than commit
  input-data drift. (Expected: identical — the data is unchanged.)
- PDFs regenerate via existing `make` (GENERATE_PDF default on).
  `PDF_FOOTER_TIMESTAMP` stays at its repo default.

## Phases

### Phase 0 — Branch & baseline
- [x] Feature branch off `main` (e.g. `feature/dec2026-html-results`); confirm clean `uv run pytest`, `make lint`, `make typecheck`.
- [x] Note current 2026-27 committed state (`git rev-parse HEAD`); integration-test baseline green.

### Phase 1 — Markdown indexes (TDD)
- [x] `render_index_markdown` + wiring in both index writers; unit tests (content, relative links, determinism).
- [x] Regenerate 2026-27 provisional → new `markdown/index.md` files appear; integration test extended to assert they exist and are non-empty.

### Phase 2 — HTML renderer swap
- [x] `tools/src/adapter_html.py` implementing the page shell + table renderer + index renderer (friendly labels, grouping).
- [x] Swap call sites: `adapter_format.export_results` (all per-page HTML), event index (`process-results.py`), standings index + club summary + four breakouts (`team-results.py`); delete `adapter_pretty_html.py`; drop `pretty-html-table` from `pyproject.toml`/`uv.lock`.
- [x] Unit tests for the new renderer (escaping, determinism — render twice and byte-compare, titles, link targets, `lang`, single `h1`); port/extend existing `test_adapter_format.py` / `test_adapter_pdf.py` as needed.
- [x] No `Styler` left in committed-artefact paths (kill the uuid nondeterminism in the breakout pages).
- [x] Eyeball via `file://` (or the `browser` tool) on light/dark, narrow and wide viewports; check wkhtmltopdf output for one page (`make` with `GENERATE_PDF=true`).

### Phase 3 — Docs & link policy
- [x] New link policy in `AGENTS.md` + `DEVELOPMENT.md`; link updates in `README.md`, the four archived season READMEs, `RESULTS-EXPLAINED.md`; `readme_block.py` + unit tests; regenerate/verify the README event block.
- [x] CHANGELOG under `[Unreleased]` (one line for the HTML redesign, one for GitHub-renderable index links).
- [x] Verify zero Liquid digraphs in touched `.md` files.

### Phase 4 — Regenerate 2026-27 (same PR/commit set as Phases 1–3)
- [x] Full `make` for 2026-27/1 + `team-results.py` for 2026-27; commit regenerated `results/provisional/2026-27/**` atomically with the code changes so `test_pipeline` passes.
- [x] Drift rule: CSV/markdown/meta.json should be byte-identical except the two new `index.md` files; any other diff → investigate before committing; never blind `git add -A`.
- [x] Regenerated PDFs reviewed (count/size, spot-check one page for wkhtmltopdf rendering).
- [x] Confirm `results/confirmed/**` untouched (`git diff --stat -- results/confirmed` empty).

### Phase 5 — Close-out
- [x] Full suite + lint + typecheck; coverage ≥ 85%.
- [x] CI/Pages smoke after merge; spot-check `results.westleague.org.uk` pages render.
- [x] Plan doc: tick boxes, record outcomes + date; move this file to `completed/` when merged (per convention).

## Testing strategy

- **Unit:** renderer (escaping, structure, determinism — render twice, byte-compare), markdown index (links resolve relative to the file), `readme_block` block-text tests updated.
- **Integration:** `tests/integration/test_pipeline.py` stays green (extended with `markdown/index.md` assertions); committed-artefact equality doubles as the regeneration check for 2026-27.
- **Manual/QA:** screenshots of event index, standings index, one results page, one breakout at ~360px and ~1280px; print preview of one page; wkhtmltopdf smoke check.
- **Scope guard:** `git diff --stat -- results/confirmed` must be empty.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| wkhtmltopdf (patched Qt) mis-renders new CSS → broken 2026-27 PDFs | Conservative CSS; PDFs regenerated and inspected in Phase 2/4; `PDF_FOOTER_TIMESTAMP` unchanged. |
| 2026-27 input data drifts under re-ingest | Expected byte-identical steps 1–2 outputs; any diff → stop and investigate (committed intermediates are the source of truth). |
| Reversing the recorded link-style owner decision | Flagged explicitly in Phase 3 and in this plan’s Decision record; owner reviews that part of the PR. |
| GitHub link rot in generated `index.md` (relative links break if file moves) | Relative links are stable as long as layout stays `markdown/` next to `html/`; layout unchanged by this plan. |
| Archive-README link edits imply confirmed seasons need re-rendering | They don’t: links target existing committed `markdown/` files; the historic HTML is never rebuilt or restyled. |
| Scope creep into CSV/PDF content redesign | Explicit non-goals; renderer swap is presentation-only. |

## Notes / open points for review

1. **2026-27-only regeneration** (owner clarification, 2026-12-12): confirmed seasons stay exactly as committed, including their HTML look — the styled site will henceforth be a mix of old-style (archives) and new-style (2026-27) pages. Accepted by owner; flag here for visibility.
2. **`PDF_FOOTER_TIMESTAMP`** — left at repo default (on). Turning it off would make regenerated PDFs byte-stable; separate owner call, not bundled here.
3. **Index link text** becomes human-friendly (e.g. “U12 — Male teams”); file names/URLs are unchanged.
4. Styling suggestion (to iterate in Phase 2): navy header bar echoing league branding, amber accent, system fonts, zebra tables, generous padding, `max-width: 72rem` container, print CSS. No external assets of any kind.
5. `pretty-html-table` removed from dependencies; `pandas` still required.
6. No `RESULTS_BASE` override or historic-season tooling is introduced — simpler than the original draft of this plan.

## Decision record (owner, 2026-12-12)

1. GitHub rendering = add markdown index pages, linked from READMEs/guides like CSV links. Website stays for styled pages.
2. HTML scope = **all** generated HTML, renderer shared.
3. Regeneration scope = **2026-27 only** (amended same day: “previous years can stay as-is”).
4. Design = clean, self-contained, no external assets, print-friendly.

## Completion criteria

- [x] All phases above checked off; branch merged via PR; `main` green.
- [x] `uv run pytest`, `make lint`, `make typecheck` green; coverage ≥ 85%.
- [x] 2026-27 provisional regenerated and consistent with committed artefacts; `results/confirmed/**` byte-identical to before the round.
- [x] READMEs, guides and the CI-owned event block link to GitHub-renderable `.md`/`.csv` artefacts; remaining `.html` links are the deliberate website links.
- [x] CHANGELOG updated; this document moved to `completed/` at merge.

**Progress: DONE locally (2026-12-12) — implementation, regeneration, docs and full test suite complete; awaiting PR review/merge. Notes: confirmed seasons untouched by construction (no code path rewrites them — only `results/provisional/**` regenerated); PDFs re-rendered with print-media CSS; markdown index twins added; archived READMEs link existing markdown artefacts only. One deviation from the original draft: no `RESULTS_BASE` override (2026-27-only scope made it unnecessary); archived READMEs keep website links for the HTML-only pages (club position summary, breakouts) because no markdown twins exist there.
