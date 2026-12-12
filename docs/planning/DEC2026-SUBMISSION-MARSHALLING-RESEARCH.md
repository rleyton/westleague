# DEC2026-SUBMISSION-MARSHALLING-RESEARCH — Lightweight marshalling of club submissions and the event file

**Status:** Options triaged 2026-12-12 — **Option 1 → planned**
(`completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md`), **Option 2 → planned**
(`DEC2026-MARSHALLING-PLUGIN_PLAN.md`). Options 0, 3, 4 and the §7 reach
goals are **parked** (may be picked up later; nothing built yet).
**Scope:** how a **non-git volunteer** could look after incoming club
submissions (and the race-day `event.xlsx`), without introducing new
products, services or infrastructure. WordPress (westleague.org.uk) and
GitHub (this repo) are the only platforms in play.

Companion reading: `completed/DEC2026-WEB-UPLOAD_PLAN.md` (why the current
rsync-over-SSH `fetch-submissions` tool exists),
`completed/DEC2026-WEB-UPLOAD-RESEARCH-WORDPRESS.md` (the earlier
GitHub-credentials-on-WordPress analysis), `PROCESSING-A-NEW-EVENT.md`
(current human flow), `AGENTS.md` (repo conventions).

---

## 1. The problem in one paragraph

Clubs upload `.xlsx` files to a WordPress page (Iptanus File Upload, page
ID 470). Today, getting those files into this repo — and from there through
CI into published results — requires someone who is comfortable with a
terminal, `uv`, SSH keys, git branches and a PR. The league's volunteers
(team managers, club captains, the race-day transcriber) are not, and the
README already says "the league will point you at it". The ask: tidy the
front door (a club picklist instead of free text), make the marshalling a
job a non-technical volunteer can do end-to-end, and explore — as a reach
goal — letting athletes self-submit.

## 2. Constraints (as stated by the owner, 2026-12-12)

1. **No new technical products.** No new SaaS, no new hosted services, no
   new accounts beyond the existing WordPress site and GitHub repo.
2. **Manageable by somebody who does not know git.** "Marshal" = receive,
   check, rename, file, chase missing clubs, publish.
3. The deterministic pipeline stays: PR review before publish, CI-generated
   results, `main` protected. Marshals must not be able to publish
   unreviewed output.
4. No club file may ever contain anything the public repo can't hold
   (see privacy notes, §8).

## 3. What exists today

| Piece | State |
|---|---|
| Upload form | Iptanus File Upload **5.3.4** on page 470 (5.3.5 exists but owner declined it, 2026-12-12). Fields: freeform *Club name*, freeform *Contact email*. Stored in plugin DB tables; file in `wp-content/uploads/wdl-results/470/`. |
| Form email | Notification per upload (goes to `richard@leyton.org`); no filename/userdata in the email. |
| Fetch | `tools/fetch-submissions.py` (rsync + `wp-cli` over SSH) matches clubs fuzzily against `data/reference/clubs.csv`, stages `<club>.<stem>.xlsx`, `git add`s. Requires uv, SSH key, repo clone — **not usable by a non-git volunteer**. |
| Review/publish | `git push` → `results.yml` regenerates → PR → human merges → Pages publishes. |
| Event file | Emailed by the race-day transcriber (until 2026-12-12); now uploaded via the password-protected “Timing file submission” page (page 1376) and committed by hand into `club-submissions/event.xlsx`. See `completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md`. |
| Tracking who's missing | Nothing automated for humans; `missingTeamSubmissions.csv` is only produced *after* a full pipeline run. |
| Template | `WestDistrictLeagueTeamTemplate-2026.xlsx` hosted from WordPress uploads (not in repo). |

Verified locally against a snapshot of the live site (`reference/wordpress/`,
now without `wp-config.php`): WP 7.1.5, CF7 6.1.7 (installed but unused for
this flow), wp-file-upload 5.3.4 source.

## 4. What the research established (Dec 2026)

Sources: plugin docs & source, GitHub docs, plugin directory searches.
Full URL trail in the companion section at the end; earlier WordPress-side
research stands and is not repeated here.

**WordPress side**

- wp-file-upload userdata fields support a **`dropdown` type** (and `list`).
  Options are a comma-separated list with no value/label split — submitted
  value is the display text; items may not contain `,`, `|` or `/`.
  `r:1` makes it required. Configurable entirely from wp-admin (shortcode or
  the drag-and-drop composer) — **no code required to add a club picklist**.
- There is **no server-side allowlist check** for dropdown values (client
  side enforces; a crafted POST could send anything). A ~20-line
  `wfu_before_file_check` filter can enforce it if we ever care.
- **`wfu_before_file_check` / `wfu_before_file_upload`** receive the file
  path + `user_data` and can **rename the file server-side** — this is how
  `<club-number>.<stem>.xlsx` naming happens deterministically (small custom
  code, ~50 lines with the allowlist).
- The plugin's admin "Uploaded Files" page lists uploads and per-file
  details (including the userdata) but has **no CSV export, no
  per-event grouping, no chase list, no "mark reviewed" tick**. Custom code
  or nothing.
- The plugin supports **multiple independent uploader instances** (own
  `uploadid`, folder, extensions, fields) — a second uploader for the
  **event file** is pure configuration (own page, own folder, own fields).
- Free version = one file per upload; enough.
- No plugin on wordpress.org does "athletes self-report race result →
  compiled club submission" (see §7). Closest adjacent options: **Fluent
  Forms free** stores entries in DB and exports CSV/Excel/ODS/JSON free —
  the only free form plugin with that combination; Contact Form 7 stores
  *nothing* (mail-and-forget; uploads deleted after send — CFDB7/Flamingo
  recover the entries but not the file, and add another moving part);
  WPForms Lite stores nothing; Formidable free is unverified and weak.

**GitHub side**

- **Web upload works fully in a browser**: branch dropdown → Add file →
  Upload files → drop files → "Create a new branch for this commit and
  start a pull request". Limits: 25 MB per file, 100 files per upload,
  `.xlsx` fine. Requires **write access** to the repo. Binary files show no
  diff in the PR (review happens on the regenerated results, not the diff).
- **GitHub Desktop** (macOS/Windows only) is the supported no-CLI client.
- Nothing in GitHub requires git knowledge for the *upload* path if the
  branch/folder conventions are written down and the volunteer has write
  access.
- `results.yml` fires on any branch push touching `data/*/club-submissions/**`,
  so **any** of these routes converges on the same automated PR.

## 5. Options, lightest to heaviest

### Option 0 — Documentation only: "GitHub web upload" runbook

Write a one-page runbook: volunteer with write access opens the repo →
`data/2026-27/2/club-submissions/` → *Add file → Upload files* → new
branch `submissions/2026-27-event-2` → PR titled e.g. "Submissions: 2026-27
event 2". CI does the rest. Volunteer needs: a GitHub account, repo write
access, and the runbook.

**Pros:** zero build, zero new software, ships this week.
**Cons:** binary diffs are opaque; filename discipline still manual (clubs
upload `asdfgh.xlsx`); every volunteer needs write access to a public repo;
event file would also be dragged in by hand; nothing stops a half-remembered
process; still two UIs (WordPress + GitHub).

Useful as the *floor* that any later option degrades to.

### Option 1 — Tidy the front door (WordPress config only, still no code)

1. Replace the freeform **Club name** text field on page 470 with a
   **dropdown** populated from `data/reference/clubs.csv` (e.g.
   `3 - Bellahouston RR`, …; plus `Other / not listed` with a free-text
   fallback field). Keep **Contact email** as email-validated field.
2. Keep the same uploader for the club file; **add a second uploader** on a
   separate (unlisted, or password-protected) page for the **event file**
   (`.xlsx` only, fixed filename field optional) with an email notification
   to the league admin.
3. Keep manual download/commit/push exactly as today (or combine with the
   Option 0 runbook).

**Pros:** kills the typo'd-club-name matching problem outright (the
`fetch-submissions` matcher becomes a fallback rather than the front line);
no code, no new products; ~an hour of admin work; easily reverted.
**Cons:** files still arrive with arbitrary filenames; no chase list; a
non-git marshal still needs *some* way to commit; the 60-club list must be
regenerated from `clubs.csv` each season (paste, not sync).

### Option 2 — Small companion plugin ("wdl-marshal", ~300–400 lines PHP)

A mu-plugin or tiny plugin installed on the existing WordPress, doing only
what the stock plugins can't:

1. **Deterministic rename** on upload (`wfu_before_file_check`): read the
   club dropdown value, map to club number, rename to
   `<number>.<original-stem>.xlsx`. Folder layout stays
   `wp-content/uploads/wdl-results/<page-id>/`.
2. **Admin "Submissions" screen** (`WP_List_Table`, `manage_options`): per
   event (a configured `page_id → season/event` mapping), show uploads with
   club, contact, filename, uploaded-at; a **"Missing clubs" panel** listing
   clubs from `clubs.csv` with no upload yet; **download all as .zip**;
   optional **"Mark reviewed"** flag (own table).
3. **Chase list**: daily WP-Cron (or a button) emails the marshal/league
   admin "14 of 58 clubs still missing for Event 2". (Note: WP-Cron only
   fires on page loads — fine for a low-traffic league site, or point a
   system cron at `wp-cron.php`.)
4. **Event file** gets the same treatment on its own uploader page.

Still no git anywhere. The hand-off to the repo is either (a) as today —
someone technical runs `fetch-submissions` / drags files into GitHub, now
with tidy filenames and a missing-clubs list — or (b) **one button**:
"Push to GitHub", which commits the new files to `submissions/<season>-event-<n>`
and opens/updates the PR via the GitHub API (the Option-A design in
`DEC2026-WEB-UPLOAD-RESEARCH-WORDPRESS.md` §5/§6 — App installation token or
fine-grained PAT in `wp-config.php`).

**Pros:** the marshal lives entirely in the WordPress admin they already
know; the repo receives deterministic filenames; public-repo hygiene is
unchanged (only the file goes to GitHub, never the contact email); each
stage is independently useful; degrades gracefully (skip the button, keep
the rest).
**Cons:** ~1–2 days build + test; a small codebase to maintain across WP
and plugin upgrades; if (b) is chosen, a GitHub credential lives on the web
host (mitigated: App installation token, single repo, contents+PR only —
see prior research §5); the picklist is a pasted list until someone writes
the CSV→shortcode generator.

### Option 3 — Everything in WordPress; GitHub invisible (Option 2 with the button mandatory)

Option 2 with the push button as the *only* publish path, so no human ever
sees GitHub: upload → WP renames → marshal reviews in WP admin → presses
"Publish" → branch + commit + PR → CI → maintainer merges (or auto-merge on
green? — **not recommended**, keep a human merge).

**Pros:** truly zero git for everyone below the merge step; audit trail in
WP (who pushed what, when).
**Cons:** the WordPress host becomes a write-capable GitHub client — this is
the design the earlier research weighed as Option A and the owner instead
chose the rsync pull. Revisit only if the maintainer running
`fetch-submissions` is the bottleneck. **Do not auto-merge.**

### Option 4 — Status quo plus tidy-ups

Add the dropdown (Option 1.1), keep
everything else, stay on plugin 5.3.4. Cheapest real improvement; leaves the
git wall in place.

### Comparison

| | 0. Web-upload runbook | 1. Picklist only | 2. Companion plugin | 3. + push button | 4. Status quo |
|---|---|---|---|---|---|
| New code | none | none (config) | ~300–400 lines PHP | + GitHub client | none |
| New services | none | none | none | none (GitHub App ≠ new product) | none |
| Git knowledge needed | basic browser use | basic | **none** | **none** | yes |
| Deterministic filenames | ✗ | ✗ | ✓ | ✓ | ✗ |
| Missing-club chase list | manual | manual | ✓ | ✓ | manual (post-hoc CSV) |
| Effort | hours | hours | 1–2 days | +0.5–1 day | minutes |
| Risk added | low | low | low-med | med (credential on WP) | none |

## 6. Recommended shape

**Do Option 1 now; build Option 2 as the "marshalling screen"; treat Option
3 as a later decision with fresh eyes.** Concretely:

1. **This week:** add the club dropdown (keep plugin at 5.3.4 per owner decision);
   (source: generate the comma-separated list from
   `data/reference/clubs.csv` — 58 clubs, manageable as a paste; write the
   20-line helper once, keep it in `tools/` so it can be re-run each season);
   add `Other / not listed` escape hatch; switch Contact email to `t:email`
   validated; add the second uploader for the event file on an unlisted
   page. Re-run `fetch-submissions` (or Option 0 runbook) unchanged —
   matching gets easier, not different.
2. **Next:** the Option 2 plugin, but ship the read-only parts first
   (missing-club dashboard + zip download), **without** the push button.
3. **Defer the push button** until the read-only screen has been used for
   one event (2026-27 event 2). If the marshal is still blocked on a
   technical helper, flip it on; if not, keep the current commit step.
4. Keep `fetch-submissions.py` regardless — it remains the fallback and the
   pre-merge sanity check.

This sequencing keeps every step reversible and never leaves the site
worse than today.

## 7. Reach goal: athlete self-submission

**The uncomfortable fact first:** athletes do not possess the official
result. Official times come from the timing sheets transcribed into
`event.xlsx`; official places from the finish-line recorders. A self-reported
"I ran 12:34" or "I finished 3rd" is not evidence of either, and the league
scoring (team points from official placings) cannot consume it. So
"athletes submit their times and the club submission builds itself" is not
achievable as stated — not because of software, but because the authority
lives with the officials' sheets.

What **is** achievable, in increasing order of ambition:

**(a) Post-publication corrections form** — highest value, lowest risk.
Once provisional results are up, an athlete/manager "spot an error" form
(WP + Fluent Forms free, or CF7) collecting: event, race, athlete,
what's wrong, what it should be, contact. Submissions route to the
maintainer and map 1:1 onto the existing **adjustments** mechanism
(`data/adjustments/<season>/<event>/<race>.adjustments.csv`). This turns
corrections from email-tennis into a triage queue and reuses the pipeline's
own correction path. No public write access to anything; no new data model.

**(b) Pre-event roster/ declaration form** — club enters athletes with
consent; feeds a starter list and lets the results team cross-check spelling
of names before race day. Real value (name spellings are a top correction
source) but it is *more* admin for clubs, and it duplicates what clubs
already send; adopt only if a club asks.

**(c) Incremental "build-up" of a club submission from athlete entries** —
possible in the narrow sense: a per-athlete form (club dropdown, name, age
category, race) accumulates rows in (e.g.) Fluent Forms; on demand, an
admin exports CSV → a small Python step converts to the club submission
workbook layout → club captain reviews, downloads, and uploads it as the
official submission as today. Every link works with free tools (Fluent
Forms free exports CSV/Excel; the conversion is a pandas job in this repo).
But be honest about the limits:
- self-declared times/places would still be **advisory**; the official
  submission remains the club's responsibility from the official sheets;
- duplicate and fictitious entries are trivially created; there is no
  authority to reject them short of club review;
- minors' data: collecting names of child athletes + consent needs a
  privacy notice and a retention story; the public repo must never carry
  anything beyond what published results already carry;
- admin overhead: someone must police the inbox per event.

**Recommendation:** explore (a) as a genuine improvement; park (b) and (c)
until (a) has been used for a season. (c) is technically feasible without
new products but organisationally backwards — it automates the part of the
workflow clubs already tolerate, not the part they find painful (getting
the official sheets transcribed in time). If the goal is "remove the
spreadsheet", a better reach goal is automating the **transcription of
the timing sheets** (e.g. photo-of-sheet → structured data), which is a
different research question entirely and should not be smuggled in here.

## 8. Cross-cutting notes

- **Public repo hygiene.** Club files become public on merge. They should
  contain runner names and categories — already public in results — and
  **never** contact emails. wp-file-upload keeps contact emails in its own
  tables; the repo tooling already drops them; any new push path must do the
  same (commit only the `.xlsx`; never the form data).
- **Picklist maintenance.** `data/reference/clubs.csv` is the source of
  truth; add a `tools/clubs-dropdown.py` (or a make target) that prints the
  `,`-separated `number - name` list for the uploader page; regenerate each
  season. Comma/pipe/slash in names must be sanitised (no current club hits
  this). Include `Other / not listed` → routes to manual handling.
- **Filenames.** Target convention stays `<club-number>.<stem>.xlsx`
  (pipeline glob accepts it). With Option 2 the rename happens at upload;
  until then, document the convention on the submission page.
- **Event file.** Same treatment (second uploader, own page, same rename +
  chase mechanism). Low effort, closes the last email-attachment gap.
- Upgrade wp-file-upload — **declined by owner 2026-12-12** (stays on
  5.3.4; see `completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md` Phase 0). Revisit at the next natural upgrade.
- **`reference/wordpress/` snapshot**: it held a live `wp-config.php`
  locally; it was removed (confirmed absent 2026-12-12) and the directory is
  git-ignored (`reference/**`). Locally stored credentials that *were* there
  should be treated as exposed — rotate the DB password and AUTH/SECURE keys
  if they were ever reused elsewhere. The snapshot is stale the moment the
  live site changes; prefer the live site for anything authoritative.
- **GDPR/UK GDPR.** Any athlete-facing form needs a privacy notice, lawful
  basis, and a retention/deletion path; club contact emails stay in WP,
  never in the repo; results data is already public. Keep the marshal's
  dashboard behind `manage_options`.
- **What does not change:** PR review before merge, CI-generated results,
  the provisional nature of results, the adjustments mechanism.

## 9. Decisions the owner needs to make → resolved 2026-12-12 (see §10)

1. Option 1 — **done 2026-12-12** (`completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md`).
2. Option 2 scope — **yes, full option incl. missing-club dashboard + chase email; push button (Option 3) deferred** (planned, `DEC2026-MARSHALLING-PLUGIN_PLAN.md`).
3. Option 0 runbook — **parked**.
4. Reach goals — **parked** (7a best candidate if picked up later).
5. Event file — **migrate to a second uploader** in Option 1, not after event 2.
6. wp-file-upload 5.3.5 upgrade — **declined** (owner, 2026-12-12); stay on 5.3.4.

## 10. Disposition (owner, 2026-12-12)

| Option | Disposition |
|---|---|
| 0 — Web-upload runbook | **Parked.** Fallback doc if ever needed; costs nothing to write later. |
| 1 — Picklist + event-file uploader (config only) | **DONE 2026-12-12** — dropdown live on page 470 (verified byte-identical to generator output), timing-file uploader live (page 1376, password-protected), fetch tool hardened for both (`--stage-event-file`, dropdown-aware matcher). `completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md` |
| 2 — "wdl-marshal" companion plugin | **Planned** (after Option 1) — `DEC2026-MARSHALLING-PLUGIN_PLAN.md` |
| 3 — Push-to-GitHub button / wp-admin publish | **Parked.** Revisit only if the marshal is blocked on git after Option 2 ships. |
| 4 — Status quo + plugin upgrade | **Superseded** by Options 1–2. Plugin 5.3.5 upgrade **declined** 2026-12-12 (owner stays on 5.3.4). |
| 7a — Post-publication corrections form | **Parked**, best reach-goal candidate if/when picked up. |
| 7b — Pre-event roster form | **Parked** |
| 7c — Athlete self-submission builds club submission | **Parked** — not recommended as stated; see §7(c) caveats. |
| Event file via second uploader | **Adopted** into Option 1 (Phase 3). |

## 11. Sources

Repo: `tools/fetch-submissions.py`, `tools/src/fetch_submissions.py`,
`.github/workflows/results.yml`, `data/reference/clubs.csv`,
`docs/PROCESSING-A-NEW-EVENT.md`, `docs/planning/completed/DEC2026-WEB-UPLOAD*.md`,
wp-file-upload 5.3.4 source in `reference/wordpress/wp-content/plugins/wp-file-upload/`,
live submission page (westleague.org.uk/results/submission/, page 470).

Web (checked 2026-12-12): Iptanus File Upload docs & field reference
(iptanus.com: filters-and-actions, upload-form-options, form-fields);
wordpress.org plugin pages and support forum (wp-file-upload, Flamingo,
CFDB7, Fluent Forms, WPForms Lite, Formidable); Contact Form 7 docs
(file upload); GitHub docs (adding files via web, branch management,
GitHub Desktop OS support); wordpress.org plugin directory search for
athlete self-submission tooling (none found). Items that could not be
verified at all are flagged inline above.
