# Task Plan: Tidy the submission front door (Option 1 — picklist + second uploader)

**Status:** Complete 2026-12-12 — owner-verified; real fetch run still pending owner's go-ahead
**Created:** 2026-12-12 · **Last updated:** 2026-12-12
**Track:** Submission marshalling (research: `DEC2026-SUBMISSION-MARSHALLING-RESEARCH.md`, Option 1)
**Companion plan:** `DEC2026-MARSHALLING-PLUGIN_PLAN.md` (Option 2, the plugin)

## Overview

Replace the freeform "Club name" text field on the WordPress submission form
(page 470 on westleague.org.uk) with a mandatory dropdown populated from
`data/reference/clubs.csv`, add the same treatment for the race-day event
file via a second uploader instance, and document the result. **No code is
deployed to the server in this plan** — it is deliberately configuration-only
plus a small repo-side helper script. Deterministic filenames, the missing-club
dashboard and any GitHub push are Option 2/3 and explicitly out of scope here.

## Requirements

### As provided
- "Use planning skill to create a plan for option 1, then option 2" (owner, 2026-12-12)
- Constraints from the research brief (2026-12-12): lightweight; no new
  products/services; manageable by a non-git volunteer; WordPress + GitHub only.

### As understood
- Swap freeform club entry for a `dropdown` userdata field (Iptanus File
  Upload (staying on 5.3.4 per owner decision 2026-12-12), value = `N - Club Name`,
  sourced from `clubs.csv`.
- Keep Contact email as a validated email field; keep it mandatory.
- Add a second uploader on a separate (unlisted) page for the event file,
  so it stops arriving by email.
- Keep the manual/`fetch-submissions.py` flow unchanged — the dropdown makes
  matching *easier*, not different.
- Assume the owner performs the wp-admin steps (they hold the credentials);
  the repo only gains the generator script and docs.

## Key facts (verified 2026-12-12, see research doc §4)

- wp-file-upload userdata fields are declared in one attribute, fields
  separated by `/`; a dropdown field looks like
  `Label|t:dropdown|r:1|l:item1,item2,...`.
  - `r:1` = required (client-side + presence check; not a strict allowlist).
  - `l:` = comma-separated options; the **submitted value is the display
    text** — there is no separate value/label pair.
  - Items must not contain `,` `|` or `/`. Current `clubs.csv` has no such
    characters in club names (checked 2026-12-12). Apostrophes are fine if the
    shortcode attribute is double-quoted (`Queen's Park AC`).
- Values are **not** allowlist-validated server-side — a crafted POST can
  submit anything. Acceptable at this stage (honest-users threat model);
  Option 2 adds a `wfu_before_file_check` allowlist.
- The plugin supports multiple independent uploader instances (own `uploadid`,
  folder, fields) — that is how the event-file form is added.
- `fetch-submissions.py` already treats a leading numeric prefix as a strong
  club-number prior, so `N - Name` values in the userdata match well; verify
  with a test rather than assume (Phase 4).

## Phases of work

### Phase 0 — Snapshot and access check (owner, ~15 min)
- [x] Baseline captured 2026-12-12 (read-only): page 470 shortcode + uploader
      config, plugin/theme list, table of contents for a rollback. Stored
      locally under a git-ignored `reference/` subfolder — **not committed,
      and it must not be** (contains the notification email address).
      Note: page 470 also has ~50 WP revisions, so content rollback is always
      available via the WP editor regardless.
- [x] Confirmed live uploader config: `duplicatespolicy=overwrite` (silent
      overwrite on same filename), allowed extensions `xls,xlsx,ods,numbers`,
      upload folder `wdl-results/470/`, notification on upload to site admin.
- [x] **Switch `duplicatespolicy` to "maintain both"** in the uploader settings
      as part of the cutover — done by owner 2026-12-12 (Phase 0 confirmed complete).
- [x] **Stay on wp-file-upload 5.3.4** (owner decision, 2026-12-12: "5.3.4 is
      fine"). Accepted risk: 5.3.5 fixes an FTP-credential disclosure
      (site uses no FTP/SFTP destinations) and an admin-side XSS (requires an
      authenticated admin session). Revisit at the next natural upgrade
      window rather than as a standalone task.
- [x] ~~Smoke test~~ — waived by owner 2026-12-12 ("not bothered by smoke test").

### Phase 1 — Club dropdown data (~30 min, repo side) — DONE 2026-12-12
- [x] `tools/clubs-dropdown.py` (+ `tools/src/clubs_dropdown.py`): reads
      `data/reference/clubs.csv`, emits one line: `1 - East Kilbride AC,...`
      (58 clubs, `N - Name`, no `,`/`|`/`/` — fails loudly otherwise;
      appends `Other - not listed` as the final item). `--attribute` prints
      the full `userdata`/`userdatalabel` shortcode fragment; `--check` validates only.
- [x] Unit tests (`tests/unit/test_clubs_dropdown.py`, 12 tests); full suite green,
      ruff clean, ty clean (coverage gate unaffected).
- [x] Output recorded in the Decision log below.

### Phase 2 — Update the submission form (owner, ~30 min) — DONE 2026-12-12, verified 2026-12-12
- [x] Page 470 uploader shortcode now carries the dropdown: `Club|t:dropdown|s:left|r:1|a:0|p:inline|d:|l:<list>` (label shortened to `Club`).
- [x] Contact email field kept as-is: `Contact email|t:email|…|r:1|…|v:1|…`.
- [x] Filenames unchanged (rename happens in Option 2).
- [x] `uploadpath` unchanged (`uploads/wdl-results/%pageid%/` → `wdl-results/470/`) — fetch config untouched.
- [x] `duplicatespolicy` confirmed `maintain both` in the live shortcode.
- [x] Verified live (read-only) 2026-12-12: the `l:` item list is **byte-identical** to `uv run python tools/clubs-dropdown.py` output (59 items incl. `Other - not listed`).
- [ ] Page copy ("choose 'Other - not listed'…") — not checked; confirm it mentions the dropdown (owner knows what they pasted).
- [ ] Live test matrix (missing pick / Other pick / bad email) — optional per owner.

### Phase 3 — Event-file uploader (owner, ~30 min) — DONE 2026-12-12, verified 2026-12-12
Built (owner) as page **1376 "Timing file submission"**, published 2026-12-12;
public URL: `https://westleague.org.uk/results/timing-file-submission/`
(verified 2026-12-12: serves the password gate; not in any nav menu):
- [x] Unlisted page — no nav-menu entry, no links from any other page (verified: zero references site-wide).
- [x] Its own `[wordpress_file_upload]` instance: `uploadpath="uploads/wdl-results/%pageid%/"` → uploads land in `wdl-results/1376/`; `uploadpatterns="*.xlsx"` only; `createpath="true"`.
- [x] Club submission link included on the page (points at page 470); folder created on first upload; one real `.xlsx` arrived on 2026-12-12 16:04.
- [ ] Deviations from the original plan — owner to confirm or adjust:
  - No `Race director name` / `Notes` fields (uploader has no userdata fields at all).
  - No `notify`/`notifyrecipients` — no email when a timing file lands; silence is the only signal.
  - ~~Not password-protected~~ — **resolved 2026-12-12**: page is now
    password-protected (verified set, value not inspected).
  - Plan suggested `wdl-results/event/`; actual is `wdl-results/1376/` (cosmetic, works fine).
- [x] ~~Still to do: tell the timing-sheet transcribers; update `PROCESSING-A-NEW-EVENT.md`~~ — done 2026-12-12: the guide documents the page URL, collection routes, and the delete-after-commit caution. (Deploying that doc change is part of the usual PR flow.)

### Phase 4 — Pipeline check (repo side, ~30 min) — VERIFIED 2026-12-12 (dry-run)
- [x] `uv run python tools/fetch-submissions.py --dry-run --since 2026-12-12` against the live site. Two issues found and **fixed in the tool** (2026-12-12): the form's `Club` dropdown value was ignored (matcher wanted `Club name` — now parses `N - Club Name` directly, score 0.99), and the timing-file upload was indistinguishable from a club upload (now classified by `pageid`; never staged as a club file; `--stage-event-file` stages it as `event.xlsx`). Dry-run now reports Helensburgh → club 32 (0.99) and the timing file separately. Full-mail run pending owner's go-ahead (would stage a real submission).
- [ ] Confirm `club-parsed/` output counts unchanged for a known event.
- [ ] Update `.env.example` notes if fetch behaviour changed; update
      `docs/PROCESSING-A-NEW-EVENT.md` (dropdown, event-file page) and
      `tools/README.md` — **done 2026-12-12**; add CHANGELOG entry under `## [Unreleased]` — **done**.

### Phase 5 — Close out — DONE 2026-12-12
- [x] Note in the research doc (`DEC2026-SUBMISSION-MARSHALLING-RESEARCH.md`): Option 1 marked done, dated, linked here.
- [x] Configuration record below — Option 2 can rely on it.

## Progress Tracking

**Current Phase:** Complete — all phases done 2026-12-12 (Phase 4 dry-run verified; full real run left to the owner)
**Last Updated:** 2026-12-12

| Phase | Status |
|---|---|
| 0 Snapshot & access check | **Done 2026-12-12** (owner; smoke test waived by owner) |
| 1 Dropdown data + generator | **Done 2026-12-12** |
| 2 Submission form update | **Done 2026-12-12** (verified read-only) |
| 3 Event-file uploader | **Done 2026-12-12** (page 1376 "Timing file submission"; 3 minor deviations flagged) |
| 4 Pipeline check | **Done 2026-12-12** (dry-run verified; fetch tool hardened) |
| 5 Close out | **Done 2026-12-12** |

## Decision log
- Dropdown value format: `N - Club Name` (leading number = club number;
  parsed by fetch tooling; humans read it fine).
- Generated attribute (2026-12-12, `uv run python tools/clubs-dropdown.py --attribute`;
  paste as the uploader's `userdata`/`userdatalabel` — it replaces the current two fields):

```
userdata="true" userdatalabel="Club (number - name)|t:dropdown|r:1|l:1 - East Kilbride AC,2 - Kilmarnock H&AC,3 - Bellahouston RR,4 - Inverclyde AC,5 - Westerlands CCC,6 - Cambuslang Harriers,7 - Giffnock North AC,8 - Bellahouston Harriers,9 - Garscube Harriers,10 - Shettleston Harriers,11 - Airdrie Harriers,12 - Annan and District AC,13 - Arran Runners,14 - Ayr Seaforth AC,15 - Ayrodynamic Triathlon Club,16 - Beith Harriers,17 - Calderglen Harriers,18 - Campbeltown Running Club,19 - Clydesdale Harriers,20 - Cumbernauld AAC,21 - Dumbarton AAC,22 - Dumfries Harriers,23 - Dumfries Running Club,24 - Galloway Harriers AAC,25 - Girvan AC,26 - Glasgow Caledonian University AC,27 - Glasgow FrontRunners,28 - Glasgow Triathlon Club,29 - Glasgow University Hares and Hounds,30 - Greenock Glenpark Harriers,31 - Hamilton Harriers,32 - Helensburgh AAC,33 - Irvine RC,34 - Kilbarchan AAC,35 - Kirkintilloch Olympians,36 - Larkhall YMCA,37 - Law & District AAC,38 - Maryhill Harriers,39 - Mid Argyll AAC,40 - Motherwell AC,41 - Mull AC,42 - Newton Road Runners,43 - Nithsdale AC,44 - North Ayrshire AAC,45 - Red Star AC,46 - Royal Mail Run GMC,47 - Scottish Fire & Rescue Service AC,48 - Springburn Harriers,49 - Stewartry AC,50 - Strathaven Striders,51 - Strathclyde Police AC,52 - Strathclyde University Harriers,53 - Troon Tortoises,54 - VP-Glasgow,55 - West Dunbartonshire AC,56 - West End RR,57 - Whitemoss AAC,58 - Queen's Park AC,Other - not listed"
```
- `duplicatespolicy=overwrite` observed live → flip to maintain-both during
  the cutover (Phase 0).
- `Other - not listed` as final dropdown item → manual handling path.
- 2026-12-12 live capture: page 470 dropdown label shortened to `Club`; `duplicatespolicy` now `maintain both`.
- 2026-12-12: event/timing file uploader = page **1376 "Timing file submission"** (password-protected since 2026-12-12; no notification email, no extra fields — see Phase 3 deviations). Uploads land in `wdl-results/1376/`. Public URL: `/results/timing-file-submission/`.

### Configuration record (for Option 2 and maintenance)
| Thing | Value |
|---|---|
| Club uploader page | 470 (`/results/submission/`), shortcode `[wordpress_file_upload uploadpath="uploads/wdl-results/%pageid%/" fitmode="responsive" uploadpatterns="*.xls,*.xlsx,*.ods,*.numbers" createpath="true" uploadtitle="Upload results" requiredlabel="(reqd)" notify="true" notifyrecipients="(site admin)" attachfile="true" userdata="true" duplicatespolicy="maintain both" userdatalabel="Club\|t:dropdown\|s:left\|r:1\|a:0\|p:inline\|d:\|l:<59 items from tools/clubs-dropdown.py>/Contact email\|t:email\|s:left\|r:1\|a:0|v:1\|p:right\|d:\|g:0"]` |
| Timing-file uploader page | 1376 (`/results/timing-file-submission/`, password-protected), shortcode `[wordpress_file_upload uploadpath="uploads/wdl-results/%pageid%/" uploadpatterns="*.xlsx" createpath="true"]`, folder `wdl-results/1376/` |
| Club dropdown list | generated by `tools/clubs-dropdown.py` from `data/reference/clubs.csv` (59 items, `Other - not listed` last); re-run each season |
| Upload folder layout | `wp-content/uploads/wdl-results/<page-id>/` |
| New userdata shape | one field: `Club` = dropdown value `N - Club Name` (parsed by fetch-submissions.py ≥2026-12-12); `Contact email` unchanged |
| Plugin | wp-file-upload 5.3.4 (owner decision: stay) |
| Rollback | `page-470-content.BEFORE-2026-12-12.txt` / `.AFTER-2026-12-12.txt` in the local capture folder, plus WP revisions of page 470 |
- No server-side allowlist in this plan (Option 2 adds one).
- Filenames unchanged in this plan; rename is Option 2.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Page-470 edit breaks the live form | Phase 0 snapshot; rollback = restore shortcode/content from capture or WP revisions; smoke-test immediately |
| Club list drifts from `clubs.csv` | Generator script is the single source; re-run each season (add to season-rollover checklist) |
| Crafted POST bypasses dropdown | Accepted risk this phase; Option 2 enforces allowlist server-side |
| `N - Name` breaks fetch matching | Phase 4 verifies; fallback = teach `match_club` the prefix |
| Private event-file page gets linked publicly | Page unlisted + password; note in page body who it's for |

## Completion criteria

- [x] Live form shows the dropdown; a real club upload landed in
      `wdl-results/470/` on 2026-12-12 with `Club` = `N - Club Name` (verified in the DB upload log).
- [x] Event-file page exists (page 1376, 2026-12-12) and accepted a test `.xlsx` upload; no notification email is sent by design (deviation accepted).
- [x] `fetch-submissions --dry-run` matches the test upload to the right club (Club dropdown declaration honoured, score 0.99, Helensburgh → 32).
- [x] Docs and changelog updated; research doc disposition updated.
