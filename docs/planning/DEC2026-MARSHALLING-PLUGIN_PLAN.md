# Task Plan: "wdl-marshal" — WordPress marshalling screen for submissions (Option 2)

**Status:** Not started — plan only, awaiting Option 1 and the owner go-ahead
**Created:** 2026-12-12 · **Last updated:** 2026-12-12
**Depends on:** `completed/DEC2026-SUBMISSION-TIDYUP_PLAN.md` (Option 1 — the club dropdown
and the event-file uploader must exist first)
**Research:** `DEC2026-SUBMISSION-MARSHALLING-RESEARCH.md` §5 Option 2

## Overview

A small, self-contained WordPress plugin — working name **`wdl-marshal`** —
that turns the existing wp-file-upload uploaders into a managed submissions
inbox: deterministic file naming at upload time, an admin screen showing who
has and hasn't submitted per event, a "download all as zip" button, a
missing-clubs chase-list email, and a light audit trail. It gives a
non-git volunteer the whole marshalling job inside wp-admin.

**Explicitly out of scope (parked, not cancelled):** the "Publish" button
that commits to GitHub and opens the PR (Option 3), athlete self-submission
(reach goals a/b/c), and any change to the results pipeline itself.

## Requirements

### As provided
- "Light weight"; no new products or services; usable by somebody who does
  not know git (owner, 2026-12-12).
- Plan only — do not build yet (owner, 2026-12-12: "a plan for option 1,
  then option 2").

### As understood
- The plugin augments the existing site; it does not replace wp-file-upload
  (ingestion stays there) and does not touch GitHub.
- All data it stores stays on the WordPress host (same MySQL DB); nothing is
  sent anywhere except the optional chase email (to the league admin only).
- Filenames become deterministic: `<club-number>.<original-stem>.xlsx`
  (club uploads) and `event.xlsx` (event uploader).
- Single maintainer (the league), small volunteer admin team; plugin must be
  boring to install, update and uninstall (uninstall deletes its table and
  options, nothing else).

## Key facts (verified 2026-12-12, see research doc §3–4)

- wp-file-upload 5.3.4 (owner declined the 5.3.5 upgrade, 2026-12-12) exposes
  `wfu_before_file_check`
  (receives `file_path`, `user_data`; may set `error_message` to reject) and
  `wfu_before_file_upload` / `wfu_after_upload` (full record incl. `filepath`,
  `user_data`, `upload_result`).
- The club dropdown from Option 1 submits `N - Club Name`; events are
  distinguishable by uploader instance (`uploadid` / page id).
- The plugin's own admin "Uploaded Files" screen lists files but offers no
  export, grouping, or chase list — that is the gap this fills.
- `clubs.csv` (58 clubs, cols `Number,Club name,Website,Aliases`) is the
  source of truth for the picklist and the missing-clubs diff; it ships with
  the plugin as a bundled CSV refreshed per season (or read via an option
  pointing at an uploaded copy).
- WP cron is page-load-driven; fine at this site's traffic; document how to
  wire a system cron if the chase email ever matters on schedule.

## Proposed design

**Type:** regular plugin (not mu-plugin), installed by zip upload in
wp-admin; self-contained (no Composer dependencies); PHP ≥ 8.0; requires
AND depends on wp-file-upload (checked on activation with a clear error).

**Storage:** one table `{$wpdb->prefix}wdl_submissions`:

| column | type | notes |
|---|---|---|
| id | BIGINT PK | auto-increment |
| uploader | VARCHAR(16) | `club` or `event` (which uploader produced it) |
| event_key | VARCHAR(32) | season+event, from settings map (`2026-27/2`) |
| club_number | INT NULL | parsed from dropdown value; NULL for event file |
| club_name | VARCHAR(190) | as submitted |
| contact_email | VARCHAR(190) | as submitted (never leaves the host) |
| original_filename | VARCHAR(255) | pre-rename |
| stored_filename | VARCHAR(255) | post-rename, e.g. `17.Calderglen.xlsx` |
| uploaded_at | DATETIME | |
| reviewed_at | DATETIME NULL | set by "Mark reviewed" / bulk action |

Uninstall (`uninstall.php`) drops the table + options. Nothing else is touched.

**Behaviour hooks:**
- `wfu_before_file_check` (both uploaders): parse club number from `user_data`
  (`^(\d+)\s*-\s*`); unknown → hard error message on the form; valid →
  rewrite `file_path` to `<n>.<sanitised stem>.xlsx` (event uploader: force
  `event.xlsx`); enforce `.xlsx` only.
- `wfu_after_upload` (success only): insert row; set a transient notice
  "Submission recorded for <club>".
- Allowlist check here is the server-side enforcement Option 1 lacks.

**Admin screens** (menu "Submissions", capability `manage_options`):
1. *Event view* — dropdown of configured events; table of rows (club, file,
   uploaded-at, reviewed tick-box); bulk actions: **Download .zip**,
   **Mark reviewed**; per-row download link.
2. *Missing clubs* — clubs from bundled CSV with no row for the selected
   event; includes aliases note; big count; **"Email chase list"** button →
   `wp_mail` to the configured admin address with the list; logs the send
   (one per event per 24 h unless forced).
3. *Settings* — season/event list (one "current event" + page-id mapping),
   admin email, clubs-CSV refresh (upload new CSV), retention note.

**Clubs CSV refresh:** settings screen accepts an uploaded `clubs.csv`
(validated: `Number,Club name`, unique numbers) so season rollover needs no
file edits on the server.

**Non-goals restated:** no writing outside wp-admin + the two existing
upload folders; no reading of email; no GitHub API calls; no cron jobs other
than the optional chase-email trigger.

## Phases of work

### Phase 0 — Decisions (owner, 30 min)
- [ ] Plugin home: this repo under `wordpress/wdl-marshal/` (recommended —
      one home for league tooling, versioned with the season) vs separate
      repo. Decide before Phase 1.
- [ ] Event key format (`2026-27/2` recommended) and where the page-id → event
      map lives (plugin settings, not code).
- [ ] Chase-email recipient(s) and wording.
- [ ] Confirm uninstall semantics (drop table vs keep for archive — owner's
      call; default: drop, with an export-CSV button for the archive first).
- [ ] Confirm Option 1 is live (this plan is blocked on it).

### Phase 1 — Skeleton & storage (build, ~half a day)
- [ ] Plugin header, activation/deactivation/uninstall, capability checks,
      text domain, `readme.txt`.
- [ ] Table creation (dbDelta), settings option with defaults, Settings
      screen (event map, admin email, clubs-CSV upload + validation).
- [ ] Bundled `clubs.csv` copy + parse helper (shared by rename/missing logic).

### Phase 2 — Upload-time integration (~half a day)
- [ ] `wfu_before_file_check` handler: parse/validate club (allowlist against
      clubs table), rename plan for both uploaders, `.xlsx` enforcement,
      clear error messages shown on the form.
- [ ] `wfu_after_upload` handler: insert row; transient admin notice.
- [ ] Manual test matrix on staging/local WP (see Phase 5): valid club,
      unknown club, crafted POST with bogus club, `.xls` vs `.xlsx`, event
      file path, re-upload same club (suffix `-2`, never overwrite).

### Phase 3 — Admin screens (~1 day)
- [ ] `WP_List_Table` subclass for the event view (sort/paginate/search,
      reviewed tick, bulk zip via `ZipArchive` streamed to browser).
- [ ] Missing-clubs panel (SQL `NOT IN` against clubs table), count, list.
- [ ] Chase-email action + 24 h rate limit + send log (option).
- [ ] CSV export of all rows for the event.
- [ ] Notices/escaping audit (`esc_html`, nonces, capability checks on every
      handler — review checklist stapled to the PR).

### Phase 4 — Packaging & docs (~half a day)
- [ ] Build script (`make`-style zip from the plugin folder), install notes.
- [ ] `readme.txt` for humans: install, configure (event map, CSV upload),
      usage walk-through with screenshots.
- [ ] Update `docs/PROCESSING-A-NEW-EVENT.md` (marshalling section), the
      research doc disposition, CHANGELOG (`## [Unreleased]`).

### Phase 5 — Verification & rollout (go/no-go)
- [ ] Unit-ish tests for the pure parts (name sanitiser, club-number parser,
      missing-clubs diff, CSV export) with plain PHP assertions run under
      `php` CLI or a tiny PHPUnit harness — whichever runs without a WP
      install; document the command in the plugin readme.
- [ ] Install on a staging copy of the site (or the live site off-peak) and
      run the Phase 2 matrix end-to-end with a test season.
- [ ] One real club submission round-trip: upload → renamed → listed →
      zip-downloaded → copied into `club-submissions/` → `fetch-submissions`
      or manual commit → CI green.
- [ ] Rollback plan verified: deactivate plugin → uploads behave exactly as
      Option 1 (rename enforcement disappears; files keep original names).
- [ ] Handover note to the marshal: 1-page sheet, laminated if helpful.

## Progress Tracking

**Current Phase:** Not started (blocked on Option 1)
**Last Updated:** 2026-12-12

| Phase | Status |
|---|---|
| 0 Decisions | Pending |
| 1 Skeleton & storage | Pending |
| 2 Upload-time integration | Pending |
| 3 Admin screens | Pending |
| 4 Packaging & docs | Pending |
| 5 Verification & rollout | Pending |

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Plugin conflicts with wp-file-upload internals changing | Pin to the `wfu_*` hook API only; retest on every wp-file-upload update (add note to season rollover checklist) |
| Hook fires before upload with wrong `file_path` semantics | Covered by Phase 2 manual matrix; bail out with a loud admin notice if assumptions fail at runtime (log + leave file untouched) |
| PII (contact emails) in DB | Table lives on the WP host only; never committed to the repo; uninstall drops it; document retention (e.g. wipe after season close) |
| Event file given a club number by mistake | Rename logic keys off which uploader instance fired, not the club field |
| WP-Cron chase email never fires (low traffic) | Document system-cron invocation of `wp-cron.php`; also render the count prominently on wp-admin instead of relying on email |
| Scope creep into Option 3 (push button) | Explicitly out of scope; any GitHub API code is rejected in review for this milestone |

## Completion criteria

- [ ] Marshal for event 2 can: see uploads arrive, identify missing clubs,
      download a ready-to-commit zip, and record what they handled — without
      touching a terminal.
- [ ] Renamed files match `<club>.<stem>.xlsx` (club uploads) and `event.xlsx`
      (event upload) in a real submission round-trip.
- [ ] Option 1 flow unaffected with the plugin deactivated.
- [ ] Docs updated; research doc marks Option 2 delivered; owner sign-off.

## Parked with this plan

Option 3 (push-to-GitHub button in wp-admin), Option 0 (web-upload runbook),
Option 4 (status quo), reach goal (a)–(c) (post-publication corrections form /
roster / athlete self-submission). See the research doc disposition section.
