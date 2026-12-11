# DEC2026 — Web upload routes: alternatives to the WordPress form

**Date:** 2026-12-11 · **Status:** research only — no implementation decisions taken · **Author:** research agent
**Scope:** routes other than "static page on GitHub Pages + direct-to-GitHub commit" (covered separately). Focus: club-captain Excel submissions (`<club>.xlsx`, typically <200 KB) uploaded by non-technical users, landing in `data/<season>/<event>/club-submissions/` on a branch so the existing `data/**/club-submissions/**`-triggered workflow can pick them up. The rare `event.xlsx` (transcribed by a race-day volunteer) is treated separately (§8).

**Requirement recap.** Any route that lands a file on a branch (or triggers a workflow that does) plugs into the existing automation "for free". The routes below are assessed against: £0 running cost preferred; non-technical uploader; low maintenance; spam/malware resistance; and PR-before-merge as the human gate.

**How to read prices.** All figures were checked against public pricing/docs in November–December 2026 and change without notice. Every figure below carries a source; verify before committing to a plan.

---

## 1. Google Forms + Apps Script → GitHub API

### How it works
Forms collects the file (file-upload question), an installable `onFormSubmit` Apps Script trigger fires, the script reads the file content from Drive (`DriveApp.getFileById(...)`), base64-encodes it and commits it to a branch via the GitHub REST API, then optionally opens a PR (`POST /repos/{owner}/{repo}/pulls`). End-to-end this is a well-trodden pattern (see the Money Forward developers blog: form → Apps Script → GitHub commits/PR).

### Key facts (verified)
- **File-upload questions always require the respondent to sign in with a Google account** — any Google account (personal Gmail or Workspace). This cannot be disabled. Google support: *"To answer this question, responders need to sign in to a Google Account."* Files land in a folder in the form owner's Drive; the owner's quota applies. Per-file size is selectable (1/10/100 MB/1/10 GB; default 10 MB); the form-level total has its own cap (default 1 GB, adjustable up to 1 TB).
- **Apps Script quotas** (consumer gmail.com account, 2026 docs): UrlFetch calls 20,000/day, triggers 90 min/day total runtime, 6 min per execution, 50 script projects; Workspace accounts: 100,000/day, 6 h/day. A club-submission form uses <10 calls per upload — irrelevant. (Values from Google's "Quotas for Google Services" page.)
- **Scopes:** needs `https://www.googleapis.com/auth/script.external_request` for `UrlFetchApp`, plus a Drive read scope to read the uploaded blob. Set explicitly in `appsscript.json`; otherwise Apps Script auto-detects (most scripts get prompted to authorise on first run — fine, it's a one-time owner action).
- **Token storage:** a fine-grained PAT (`contents: write` on the one repo, `pull requests: write` if opening PRs) stored in **Script Properties** — not in code, not in the repo. Properties are visible to anyone who can edit the script, so script access must be limited to the owner account. Alternative: a classic PAT with `repo` scope (broader — avoid).
- **PR creation works** — Apps Script can call any GitHub REST endpoint. Simpler: create a branch per upload (or commit straight to a single `submissions/incoming` branch) and let the *existing* "files landed under club-submissions → branch → PR" pipeline do the rest. No PR API call needed if the existing workflow already opens PRs on push.

### Failure modes / maintenance
- **Account dependency:** the script runs as the owning Google account. If that person leaves the league, ownership transfer of the form + script + Drive folder is manual and fiddly.
- **Silent breakage:** trigger failures notify only the owner by email; nobody else notices if Drive fills up or the token expires. Add a self-test email or a weekly "heartbeat" check if adopted.
- **Google account requirement friction:** club captains without a Google account cannot upload at all. This is the single biggest UX objection and it is absolute, not configurable.
- Files accumulate in Drive (must be cleaned up or scripted away).
- Quota exhaustion is a non-issue at this volume; 6-minute execution cap is fine for a 200 KB file.

### Verdict
Workable, £0, but **only acceptable if "captain must have a Google account" is acceptable**. Most UK grassroots volunteers do have one, but "please sign into Google" is still a real barrier and support burden ("I can't sign in"). Medium setup effort (a day), low ongoing cost.

Sources:
- File-upload requires sign-in: https://support.google.com/docs/answer/7322334 (file upload question type) and https://support.google.com/docs/answer/15473134
- Quotas: https://developers.google.com/apps-script/quotas
- UrlFetchApp + `script.external_request`: https://developers.google.com/apps-script/reference/url-fetch/url-fetch-app and .../reference/url-fetch
- Apps Script → GitHub PR example: https://global.moneyforward-dev.jp/2025/10/17/automating-issues-and-prs-using-github-api-and-google-apps-scripts/ and https://hawksey.info/blog/2016/08/working-with-github-repository-files-using-google-apps-script-examples-in-getting-writing-and-committing-content/
- Script Properties / tokens: https://developers.google.com/apps-script/guides/properties

## 2. Email intake (clubs email the file to a dedicated address)

### 2a. Scheduled GitHub Action + IMAP polling
A cron-scheduled workflow logs into a mailbox (IMAP over TLS) with `imaplib`, finds unseen messages with `.xlsx` attachments, validates, commits to a branch, marks messages seen. This is a proven pattern (e.g. shawnhoover.dev's email-to-git blog post; numerous "poll Gmail from GitHub Actions" projects).

Key facts & caveats:
- **Gmail:** needs 2FA + an **App Password** (or OAuth); "less secure apps" is dead. Fine for a dedicated `submissions@` Gmail.
- **Microsoft 365:** basic-auth IMAP is disabled; you need OAuth2/Graph. If the league uses M365, prefer the webhook routes in §2b instead.
- **GitHub schedule caveats (documented):** `schedule` events may be delayed under load, and in **public repositories** scheduled workflows are **automatically disabled after 60 days without repository activity** — a quiet off-season will silently stop ingestion unless someone notices (or activity resumes). Manual `workflow_dispatch` remains as fallback.
- Credentials as encrypted repo/environment secrets; never echoed. Risk surface is acceptable but the mailbox password is a standing credential in CI. Use a **dedicated mailbox**, not a personal one.
- Robustness chores: UID-based fetch with `BODY.PEEK[]`, `Seen` flag only after successful commit, dedupe by `Message-ID`, quarantine non-conforming mails to a folder, sender allowlist by club domain where possible.

### 2b. Inbound-parse webhook → Worker → commit (or repository_dispatch)
Instead of polling, an inbound-parse provider POSTs each received mail to an HTTP endpoint:

- **Mailgun:** Free plan = 100 emails/day, **1 inbound route** — enough for one league inbox. Webhooks signed with HMAC-SHA256; attachments as base64 JSON or raw MIME. Requires DNS MX records for a subdomain (e.g. `mail.westleague.org.uk`). Payload can exceed GitHub's `client_payload` limits, so the receiver must either commit directly via the Git Data API or stage the file to R2 and have the workflow fetch it.
- **Postmark inbound:** **no longer on free/Basic** — inbound requires Pro ($16.50/mo) as of late 2026. Effectively ruled out on cost grounds.
- **SendGrid Inbound Parse:** free only during 60-day trial; then paid. Ruled out for £0.
- **Cloudflare Email Routing + Email Workers (free):** email routed to a Worker; the Worker parses MIME (e.g. postal-mime), gets the raw attachment bytes (≤25 MiB message size), verifies sender/allowlist, and either (i) commits directly to GitHub via Git Data API, or (ii) stores to R2 (free: 10 GB) and calls `repository_dispatch` (`POST /repos/{owner}/{repo}/dispatches`, requires a `repo`-scoped classic PAT or fine-grained equivalent; 64 KB client_payload cap means the file itself must not ride in the payload). Email Routing is free on Workers free plan; the Worker counts against the 100k req/day budget (trivially fine).
  - Caveat: requires the league's domain DNS to be on Cloudflare (or a subdomain delegated to Cloudflare). Domain must allow MX changes.
  - `repository_dispatch` payload limit: 10 top-level properties, <64 KB total — fine for "message-id + R2 key".
- **Resend** also offers inbound on its free plan (3k emails/mo, 100/day) with webhooks — a viable alternative to Mailgun if DNS/signup is easier; attachment handling is via API-fetched URLs.

### Verdict
Email is the most natural UX for non-technical captains ("just email your file to submissions@…"), and the Cloudflare Email Routing + Worker variant is **£0 and robust**, with one DNS change and ~a day of Fun Script-Grade code. The pure-IMAP cron variant is simplest but has the 60-day-disable and credential-in-CI drawbacks. Either way, **all inbound email must be treated as hostile**: no auto-merge; PR review (or at least automated checks + owner's eyeball) is the gate.

Sources: https://shawnhoover.dev/notes/email-to-git-workflow.html ; https://mailgun.com/pricing/ + https://help.mailgun.com/hc/en-us/articles/203068914 ; https://postmarkapp.com/pricing ; https://developers.cloudflare.com/email-service/platform/limits/ ; https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows (60-day disable, schedule delays); https://docs.github.com/en/rest/repos/repos (repository_dispatch, `repo` scope).

## 3. GitHub-native issue forms as the upload UX (brief — owned by the GitHub-capabilities workstream)

Finding in one line: **not viable for automation today.** Issue forms cannot accept file uploads natively; users drag files into the issue body. Those attachments land on `github.com/user-attachments/...` (or `user-images.githubusercontent.com`) URLs that are **not downloadable by any token** — GitHub Support has confirmed the API does not support issue attachments, and community reports through 2026 show 404s with GitHub App tokens, fine-grained PATs and classic PATs alike. Public-repo links sometimes resolve anonymously in a plain browser session, but never reliably from CI (requires a browser session). Some `body_html` `?jwt=` signed-URL extraction has been demonstrated for *images* in public repos with a ~300 s lifetime; file attachments (`user-attachments/files/...`) are not covered. Net effect: a workflow cannot reliably fetch the file, so the "paste the file in an issue → Action commits it" design fails at the fetch step. Treat any "issue form + attachment" design as "manual download by a human" — i.e. no better than today's download-and-commit flow, with extra steps. Details left to the parallel GitHub-capabilities research; cross-reference when merging.

See discussion: https://github.com/cli/cli/issues/9046 , https://github.com/orgs/community/discussions/162417 , https://github.com/github/gh-aw/issues/21242

## 4. Form-backend SaaS + webhook → serverless → GitHub

Pattern: hosted form endpoint receives multipart POST (with file) → webhook to a tiny function (Cloudflare Worker / Netlify Function) → function fetches the file (signed URL from the provider, or payload) → commits to GitHub branch → existing workflow opens PR.

Free-tier reality check (Oct–Dec 2026 pricing pages):

| Service | Free tier | File uploads | Webhooks | Notes |
|---|---|---|---|---|
| **Formspree** | 50 submissions/mo | **No** (from Personal, $10–15/mo) | **No** (from Professional, $20–30/mo) | Personal ($10–15/mo) gets uploads (1 GB, 25 MB/file); webhooks need Professional. Not viable £0. |
| **Formbold** | 250 submissions/mo, 10 forms | **No** (Starter $6–8/mo) | **No** (Starter+) | Generous free tier but uploads/webhooks both paywalled. |
| **Basin** | 50/mo, 1 form, 100 MB storage | **Yes** (100 MB stored) | **No** (paid; Starter ~$12.50/mo) | Uploads yes, webhook no → dead end for automation on free tier. |
| **Forminit (ex-Getform)** | 100/mo, 100 MB storage | **Yes** (25 MB/file) | reportedly paid-only (sources conflict; Pro $19/mo) | Closest free fit, but webhook gating kills automation; verify before relying on it. |
| **Web3Forms** | 250/mo | paid (Pro ~$15/mo) | paid | Same shape. |
| **Netlify Forms** | 100 submissions/mo (free) | Yes (counts as submissions) | via build hooks, not per-submission file URLs | Would still need a Netlify-hosted build/deploy + token; convoluted but £0. |

**No credible form backend offers, on a genuinely free tier, both file uploads and webhooks.** The cheapest fully-working combination is ~US$6–20/month (Formbold Starter or Formspree Personal + webhook hack). Given the league explicitly prefers £0, this route only makes sense if a small monthly fee is acceptable; otherwise it loses to §1/§2/§5.

If adopted anyway: keep form backend → webhook → Worker → GitHub; put reCAPTCHA/Turnstile on the form; restrict allowed file types at the backend **and** in the Worker; the webhook must be signature-verified (Formspree signs webhooks HMAC-SHA256; Formbold etc. similar).

Sources: https://formspree.io/plans, https://help.formspree.io/hc/en-us/articles/115008380088-file-uploads, https://help.formspree.io/hc/en-us/articles/360015234873-Webhooks, https://formbold.com/pricing, https://usebasin.com/pricing (via comparison), https://forminit.com/, https://web3forms.com/pricing, plus cross-checked comparisons at splitforms.com and formplume.com (dated 2026-09/10/11).

## 5. Cloudflare Workers / Pages Functions as a thin upload→GitHub bridge

### How it works
A static page (can live on GitHub Pages, the existing WordPress site, or Cloudflare Pages) POSTs `multipart/form-data` to a Worker. The Worker: checks size (≤ ~2 MB), filename extension (`.xlsx` only), magic bytes (see §7); verifies a Cloudflare Turnstile token; reads club id from a hidden field; fetches a fine-grained GitHub PAT from Worker secrets; creates a blob → tree → commit on a branch (e.g. `upload/<club>-<timestamp>` or a shared `submissions/incoming` branch) via the Git Data API; the push then triggers the existing results workflow, which opens the PR to `main`. Optionally store metadata in R2 (free tier: 10 GB, 1M Class A ops) as an audit trail.

### Numbers (Workers Free plan, official docs, Dec 2026)
- 100,000 requests/day; **10 ms CPU** per invocation (Error 1102 on excess — fine: base64 + JSON for ~200 KB is well under); 128 MB memory; 50 subrequests/invocation; 100 MB max request body (Free/Pro zone) — vs the ~200 KB payload, irrelevant.
- Pages Functions share the same quotas. R2 free: 10 GB-month storage, 1M Class A, 10M Class B operations, free egress — staging via R2 is effectively always free at this volume.
- GitHub Git Data API: blob ≤ 100 MB hard repo limit; fine-grained PAT scoped to the single repo with `contents: write` (+ `pull_requests: write` if the Worker opens the PR itself — otherwise rely on the existing push-triggered workflow to open it).

### Failure modes / maintenance
- Worker is yours: you own secrets rotation (PAT expiry — fine-grained PATs max 1-year lifetime; set a calendar reminder or use a GitHub App), Turnstile secret, and code updates.
- Abuse without auth: anyone with the URL can POST. Mitigate with Turnstile + extension/magic-byte checks + size cap + PR-before-merge gate. Rate-limit by IP if desired (Workers KV or just Turnstile's built-in).
- Token in Worker secret = same blast-radius class as GitHub Actions secrets; scope it minimally.
- No third party in the chain besides GitHub and Cloudflare; both free tiers comfortably sufficient.

### Verdict
**Best technical fit of all routes evaluated**: £0, full control, minimal moving parts, plugs directly into the existing push→workflow→PR automation, no Google account needed for uploaders, no DNS changes required. Cost: a day of careful implementation and ongoing ownership of ~150 lines of Worker code.

Sources: https://developers.cloudflare.com/workers/platform/limits (limits), https://developers.cloudflare.com/workers/platform/pricing (free tier), https://developers.cloudflare.com/r2/pricing (R2 free tier), https://developers.cloudflare.com/email-service/platform/limits/ (25 MiB inbound), Git Data API via https://docs.github.com/en/rest/git (create blob/tree/commit/ref).

## 6. Prior art: open-source "form → git commit" projects (status Dec 2026)

- **Decap CMS** (formerly Netlify CMS) — actively maintained (v3.19.0, Dec 2026; 15 releases in the last year; ~15.5k weekly npm downloads). It is a Git-backed CMS, not a turnkey upload form: every editor must authenticate — either with their own GitHub account via OAuth, or via Netlify Identity/Gateway. **It cannot do anonymous or token-only uploads**, and giving 25 club captains write access to the results repo is exactly the wrong direction. It *could* work with each captain as a repo collaborator committing their own file via the media library, but that is worse than the problem it solves. Not suitable; noted for completeness. (https://decapcms.org/, https://decapcms.org/state-of-decap/)
- **Staticman** — the canonical "form → static site → git PR" service. Effectively unmaintained: last meaningful activity years ago, Travis CI badge, requires Node 8, Heroku free tier gone; self-hosting is possible but pointless when a Worker does the same job better today. Hosted api.staticman.net cannot be relied on. **Ruled out.** (https://github.com/eduardoboucas/staticman — 113 open issues; docs at staticman.net reference deprecated Heroku free hosting.)
- **Netlify Forms / "forms that commit to git"** — no maintained drop-in; all current solutions are "serverless function + GitHub API", i.e. exactly §5 reimplemented per-site. Decap's existence proves the pattern but not an off-the-shelf artefact for "non-auth'd binary upload into a specific repo path".
- **Issue-forms as intake** — see §3; dead end for automation.
- Practical conclusion: there is no maintained off-the-shelf project that does exactly "£0, unauthenticated, xlsx → commit to named path → PR". Anything existing requires either per-user GitHub auth (Decap) or self-hosting (Staticman). Budget for a small bespoke Worker; it's small.

## 7. Hostile-file handling (applies to every route)

`.xlsx` is a ZIP container of XML; `.xls`/`.xlsm` are OLE2. Both are classic macro/exploit carriers (Follina-class), and XXE/entity attacks target naive XML parsers. A malicious "results.xlsx" from an unknown sender must be treated as hostile regardless of route:

- **Size cap** at the edge (2–5 MB; real files are <200 KB) — DoS protection.
- **Extension allowlist**: `.xlsx` only (reject `.xlsm`, `.xls`, `.xlam`, `.csv.exe` tricks, double extensions). Do **not** trust `Content-Type`; it is client-controlled.
- **Magic bytes**: `PK\x03\x04` (ZIP → xlsx) at minimum; reject `D0 CF 11 E0` (OLE2 / legacy macro-capable `.xls`/`.xlsm`) unless deliberately supported. Ideally verify with a real parser (Python `openpyxl`/`zipfile` in the ingest step already does this implicitly — feeding a non-zip to openpyxl raises, which fails the pipeline safely).
- **Parse defensively**: `zipfile` with bomb limits (total uncompressed size cap, entry-count cap); don't execute or render macros (python never does); beware external links — openpyxl doesn't fetch them by default; keep `defusedxml` posture if any XML is parsed manually.
- **Never auto-merge**: every upload becomes a PR; CI runs the ingest pipeline; a human merges. The existing PR review step *is* the malware gate in practice — nothing reaches `main` unreviewed.
- **Filename**: discard the uploader's filename entirely; generate `{club-id}.xlsx` server-side (prevents path traversal and weird encodings).
- **Token hygiene**: fine-grained PAT, single repo, `contents:write` only, 1-year max expiry, calendar reminder. No PATs in client-side code ever — only in Worker/Actions/Script secrets.
- **Optional hardening**: VirusTotal API (free tier ~4 req/min, 500/day) scan on upload; or ClamAV in CI on the committed file. Probably overkill for a league where a human reviews every PR, but cheap to add later.
- Per **OWASP File Upload Cheat Sheet / ASVS V5**: verify extension *and* content, generated filenames, size limits, store outside webroot (Git is exactly that), never serve user files as active content. Note: committed files go to a public repo — never commit secrets found inside submissions either (CI secret scanning will catch repo-committed secrets; reviewers should glance anyway).

References: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html ; https://cornucopia.owasp.org/taxonomy/asvs-5.0/05-file-handling/02-file-upload-and-content

## 8. The event.xlsx (volunteer-transcribed) flow — treat separately

The event workbook is (a) rare (once per event), (b) large-ish, (c) transcribed by a race-day volunteer from the manual recording sheets, (d) often contains personal data of every runner. **Do not expose an unauthenticated upload endpoint for it.** Recommended: keep it human-mediated — the transcriber hands the file to a named league officer (however they hand it over today), who commits it (or drops it into a private channel) for a maintainer to commit directly to a branch. If automation is wanted later: a private, authenticated path (signed, expiring upload URL from the Worker with a per-event secret, or a dedicated mailbox polled by a workflow — §2) with the same validation as §7. Do not route it through the public form; the blast radius of a wrong-file public upload is league-wide personal data.

## 9. Comparison table

| Route | Setup effort | Running cost | Maintenance | Non-technical UX | Lands on branch automatically? | Main risks | Verdict |
|---|---|---|---|---|---|---|---|
| **Google Forms + Apps Script** | ~1 day | £0 | Medium (Google account dependency, Drive hygiene, token expiry) | Poor–OK (Google sign-in required) | Yes (script commits/branches) | Account lockout; silent trigger failure; sign-in wall | Viable if Google accounts acceptable; weakest UX |
| **Email → IMAP cron workflow** | 0.5–1 day | £0 | Low–Med (secret rotation; 60-day inactivity disable; UID bookkeeping) | **Excellent** (everyone emails) | Yes (workflow commits) | Credential in CI; cron drift/disable; spoofing | Good cheap option; pair with validation + PR gate |
| **Email → Mailgun/Cloudflare → Worker → commit** | 1–2 days + DNS | £0 (Cloudflare/Mailgun free) | Low–Med (DNS, Worker, secret) | **Excellent** | Yes | DNS change; webhook spoofing (mitigate w/ HMAC verify) | **Strong** if DNS manageable |
| **Email → Postmark/SendGrid inbound** | — | ~£15/mo | Low | Excellent | Yes | Cost | Ruled out on price |
| **GitHub issue forms + attachments** | n/a | £0 | n/a | OK | **No — file cannot be fetched programmatically** | Dead end (API limitation) | Rule out |
| **Form backend (Formspree/Formbold/Basin/Forminit) + webhook → Worker** | 1 day | ~£6–20/mo (uploads+webhooks not free) | Low (vendor) | Very good | Yes | Cost creep; vendor lock; payload fetch hop | Only if £6–20/mo is acceptable |
| **Cloudflare Worker upload page (own static page)** | 1–2 days | £0 | Low–Med (you own ~150 lines) | Very good (branded page) | Yes (native push) | Abuse of open endpoint (mitigate: Turnstile + gates) | **Best fit** |
| **Decap CMS** | days | £0 | Heavy (OAuth setup per user) | Poor for non-devs | Yes | Wrong tool (implies git write for captains) | Rule out |
| **Staticman / Netlify-era forms** | — | self-host | Heavy / unmaintained | OK | Yes | Unmaintained software | Rule out |
| **event.xlsx (volunteer-transcribed)** | keep manual | £0 | none | n/a (1 sender) | manual commit | personal data exposure | Keep human-in-the-loop |

## 10. Ranking & recommendation

1. **Cloudflare Worker + static page (GitHub Pages or Pages)** — £0, best UX, plugs into existing workflow untouched. (§5)
2. **Email intake via Cloudflare Email Routing → Worker** (or Mailgun free route) — £0, best UX for the least-technical captains; needs DNS control. (§2b)
3. **Scheduled IMAP GitHub Action** — £0, simplest infra, slightly flakier (cron delays, 60-day disable), great fallback/stopgap. (§2a)
4. **Google Forms + Apps Script** — £0 but Google sign-in wall; pick only if captains are known to have Google accounts. (§1)
5. **Paid form backend + webhook → Worker** (~£6–20/mo) — reasonable if you'd rather outsource form UX and spam handling; only if £0 is not mandatory. (§4)

Ranked behind the primary candidates / ruled out: **issue-form attachments** (technically blocked), **Decap/Staticman** (wrong tool / unmaintained), **Postmark/SendGrid inbound** (not free), **WordPress-hosted upload** (status quo — file still lands outside git, manual step remains).

For **event.xlsx**: keep it out of any public route; email-to-a-person or a private authenticated link only.

All viable options share the same safety properties: file lands on a branch (never `main`), the existing PR gate reviews it, validation per §7, PR review = merge authority.

## 11. What could not be verified

- **Issue-attachment download from workflows**: conflicting community reports (public-repo `user-attachments` links sometimes open anonymously; `body_html` JWT trickery demonstrated for images only; GitHub Support states no API support). No official GitHub statement found that resolves this definitively; plan as "impossible".
- **Forminit (Getform) webhook availability on the free plan** — sources conflict; pricing pages change monthly. If Formspree-class paid route is preferred, confirm current tiers by hand.
- **Google Forms file-upload quota edges** (exact per-form cap change history; behaviour when Drive is nearly full) — not load-bearing for the recommendation.
- **Staticman hosted instance status** — repo and docs inspected (unmaintained indicators), but no formal EOL notice found.
- **Mailgun free "1 inbound route"** phrasing varies by region page; confirm at signup.
- **Scheduled-workflow 60-day inactivity disable**: confirmed in GitHub docs language for public repos; behaviour for private repos is murkier — treat as applying regardless.
- Prices in £/US$ cited from vendor pages Oct–Dec 2026; all change without notice.
- No live end-to-end test of any route was performed (this was a desk study; the existing repo's workflow trigger on push to any branch under `data/**/club-submissions/**` was taken as given from repo documentation, not re-verified against `.github/workflows/`).
