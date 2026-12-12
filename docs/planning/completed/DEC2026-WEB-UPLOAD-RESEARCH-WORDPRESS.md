# DEC2026-WEB-UPLOAD-RESEARCH-WORDPRESS — Research: Getting club submissions from westleague.org.uk into GitHub

**Date:** 2026-12-11
**Status:** Research complete; decision pending
**Scope:** WordPress side only — how a club's uploaded spreadsheet on westleague.org.uk could get into this repo, triggering the existing `.github/workflows/results.yml` automation.

**Sources:** every claim carries a URL. Anything I could not verify is listed in §12 ("Could not verify").

---

## 1. Executive summary

- **No off-the-shelf WordPress plugin commits uploaded files to a GitHub repo.** The closest (`posts-to-github-md`) pushes Markdown text derived from posts, not arbitrary binary uploads (§4).
- **Iptanus File Upload** (formerly "WordPress File Upload", slug `wp-file-upload`) — the plugin already installed on the site — is actively maintained (v5.3.4, December 2026), exposes the exact hooks needed (`wfu_after_upload`, `wfu_before_file_check`), restricts extensions/MIME by configuration, and sends email notifications. It does **not** talk to GitHub natively; it can push to SFTP (free) or Google Drive/Dropbox/OneDrive/S3 (paid) (§2).
- **Contact Form 7 + CF7 to Webhook** can `POST` uploads to any HTTPS endpoint — either as a link to the stored copy or base64-inline in JSON — but a webhook alone cannot commit to GitHub; it needs an intermediary (Zapier/Make/n8n or a small custom endpoint) that speaks the GitHub REST API (§3).
- **Recommended route:** a **small custom must-use/utility plugin** (or a code-snippet) hooked into `wfu_after_upload` that validates the file and commits it to `data/<season>/<event>/club-submissions/<club>.xlsx` on a deterministic branch via the GitHub REST API (Contents API for single files, or Git Data API), then opens/updates a PR. The existing `results.yml` workflow then fires on the push and opens its own results PR (§5, §6-A). A **pull-based alternative** (scheduled GitHub Action fetching uploads from WP via an authenticated REST endpoint or SFTP) keeps all GitHub credentials off WordPress and is the strongest security posture, at the cost of a polling delay (§6-D).
- **Authentication:** GitHub App installation token (preferred; 1-hour tokens, repo-scoped, auto-rotating) or a fine-grained PAT scoped to this one repository with `contents: write` + `pull-requests: write`, stored in `wp-config.php` constants — never in the database, never in JS (§5.3).
- **Estimated effort:** custom-plugin route ≈ 2–4 days including tests and host checks; webhook-via-Zapier/Make ≈ 0.5–1 day plus a monthly subscription and weaker guarantees (§8).

**Bottom line:** keep the current form plugin; add a thin validation + GitHub-commit shim as a small custom plugin; keep `results.yml` untouched. If the site owner prefers zero GitHub credentials on WordPress, invert it — pull from GitHub Actions on a schedule instead of pushing from WP.

---

## 2. The installed plugin: Iptanus File Upload (formerly "WordPress File Upload")

### 2.1 Identity, status, maintenance

| Item | Value |
|---|---|
| Slug | `wp-file-upload` (renamed from `wordpress-file-upload` in 5.0.0; the old slug redirects) |
| Name | "Iptanus File Upload" (was "WordPress File Upload" until v5.0.0) |
| Author | nickboss (Iptanus, Greece) |
| Current version | **5.3.4** — released with a security fix; page last modified 2026-12-02 |
| Installs | 10,000+ active |
| Ratings | 4.5/5 across 117 reviews |
| Maintenance | Very active; a steady stream of security fixes through 2024–2026 (mime/extension checks in 4.24.x, SQL-injection and XSS fixes in 5.x, security headers, cache-poisoning fixes) |
| Requirements | WordPress with JS enabled; PHP not stated explicitly (requires a reasonably modern WP/PHP; 5.x supports WP 7.x) |

Sources: <https://wordpress.org/plugins/wp-file-upload/>, <https://www.iptanus.com/filters-and-actions-of-iptanus-file-upload-plugin/>

Security track record matters here: it had multiple reported vulnerabilities (path traversal, unauthenticated file deletion via `wfu_file_downloader.php` in ≤4.24.11, SQLi in ≤5.1.8, HTML-content upload bypasses in 5.2.x, CSRF/XSS issues fixed in 5.1.x–5.3.4). All were patched promptly and the plugin now performs content-based file scanning (textual uploads scanned for PHP/JS tags, HTML-byte sniffing, MIME validation via `finfo`). Conclusion: actively maintained, not abandonware — but it **must be kept updated**, and the site owner should confirm the installed version is ≥5.3.4 (or at least ≥5.2.x with the upload-sanitisation fixes).

### 2.2 Capabilities relevant to this project

**File acceptance and restrictions**
- Restrict by **extension** and by **MIME type** (whitelist), plus file-size limits — settable per uploader instance via shortcode attributes / dashboard. Extension check is case-insensitive; MIME validated via `fileinfo` with a `WFU_MIMETYPE_VAL_EXCEPTIONS` escape hatch.
  - Source: <https://wordpress.org/plugins/wp-file-upload/> (FAQ "What are the filters to restrict uploaded content?", changelog 4.24.9–4.24.11)
- **Rename files** — uploader supports a fixed/dynamic filename; more usefully, the `wfu_before_file_upload` filter receives `$file_path` and returns the (possibly rewritten) path, with the caveat that no further filename validity checks are applied afterwards (you must sanitise yourself). `wfu_before_file_check` can also rewrite `file_path` earlier, alongside `user_data`.
  - Source: <https://www.iptanus.com/filters-and-actions-of-iptanus-file-upload-plugin/>
- **Destination path** — `uploadpath` shortcode attribute sets the destination folder (default `wp-content/uploads/…`); free version cannot write outside `wp-content` (a deliberate 4.24.8 restriction).
- **Filenames** — default behaviour mangles dots to dashes in some contexts (`WFU_SANITIZE_FILENAME_DOTS`); dots matter for us (`<club>.xlsx`), so filename rewriting must be done in `wfu_before_file_upload`, not left to the sanitiser.

**Hooks exposed (all filters, PHP-callable from a small companion plugin)**

| Hook | When | Use for us |
|---|---|---|
| `wfu_before_upload` | Before upload starts; can cancel with `error_message` | Global checks (rate limit, maintenance window) |
| `wfu_before_file_check` | Before the plugin's own checks; receives `file_path`, `user_data`, size; can set `error_message` | Parse/validate the xlsx (finfo, size, club-number allowlist), rename to `<club>.xlsx` |
| `wfu_before_file_upload` | Right before write; receives `$file_path, $file_unique_id` | Final rename/path rewrite |
| `wfu_before_file_check` / `wfu_after_file_loaded` | After bytes land on disk; `wfu_after_file_loaded` gets `file_path` + `file_unique_id` and can reject | Deep inspection of the actual stored file (zip/OOXML structure) |
| `wfu_before_email_notification` | Before admin notification mail | Rewrite recipient/subject; add commit link to the notification |
| `wfu_after_file_upload` | After each file completes; receives `upload_result` (`success`/`warning`/`error`), `error_message` | **Commit-to-GitHub trigger point** (per file) |
| `wfu_after_upload` | After whole submission; receives `files[]` with `filepath`, `original_filename`, `user_data`, `upload_result` | **Best single trigger point** — one commit per submission |

Source: <https://www.iptanus.com/filters-and-actions-of-iptanus-file-upload-plugin/> (full signatures; "Hook code in the Dashboard" is a **Pro** feature, but a free-companion-plugin or the Code Snippets plugin works for the free version — stated by the author on the same page's comment thread, 2016-04-10: "The free version supports wfu_after_upload filter… you can use a third party plugin called Code Snippets…").

**Notifications:** built-in admin email on upload (with attachment optional). **No webhook/HTTP callback feature in the free version.** No FTP→GitHub bridge exists (GitHub does not accept uploads over FTP).

**Remote destinations (free):** FTP/SFTP (`ftpinfo` attribute). **Pro:** Google Drive, Dropbox, OneDrive, Amazon S3, plus captcha, quarantine-on-mismatch, unlimited size, bulk upload. None of these target GitHub, so the Pro upgrade does not buy us the GitHub push.
  - Source: <https://wordpress.org/plugins/wp-file-upload/> (description + FAQ + pricing mentions); <https://www.iptanus.com/pricing/>

**Security features relevant here:** extension + MIME + content sniffing, HTML/JS content rejection, quarantine (Pro), consent fields (GDPR), CSRF protection, per-IP logging, honeypot-ish protections. Uploads land in `wp-content/uploads/…` by default.

### 2.3 Verdict on this path

The installed plugin can serve as the **ingestion layer unchanged**. Everything else (GitHub commit, validation beyond the plugin's checks, idempotency, error reporting) belongs in a small companion plugin hooked to `wfu_after_upload` / `wfu_before_file_check`. Nothing about wp-file-upload needs replacing.

---

## 3. Contact Form 7 route

### 3.1 CF7 core capabilities

- `[file your-file filetypes:xlsx|xls limit:5mb]` with explicit `filetypes:` and `limit:` (defaults are `audio/*|video/*|image/*` and 1 MB — must be overridden).
- Files are moved to a temp dir (`wp-content/uploads/wpcf7_uploads` or `WPCF7_UPLOADS_TMP_DIR`), attached to the notification email, then **deleted** — CF7 is mail-oriented, not storage-oriented.
- `wpcf7_before_send_mail` / `wpcf7_before_send_mail`-style hooks allow custom server-side handling (CF7 developer docs). Anything attached to the email can equally be POSTed elsewhere by custom code.
- Email attachment limit: 25 MB total (mail path only, not relevant to webhooks).
- Source: <https://contactform7.com/file-uploading-and-attachment/>

### 3.2 CF7 → webhook plugins

**CF7 to Webhook (`cf7-to-zapier`)** by Mário Valney — v5.3.1, last updated ~2 weeks before 2026-12-11, 30,000+ installs, tested with CF7 6.2.6, actively maintained:
- Sends the submission as JSON to any URL; **custom headers allowed** (can carry an `Authorization:` token); **custom body templates**; multiple webhooks per form; SSRF protection since 5.0.1 (`wp_safe_remote_request` blocks loopback/private IPs — so the target must be public HTTPS).
- **File handling (documented):** "The plugin copies each file before Contact Form 7 deletes it and sends its link" — i.e. stores under `wp-content/uploads/cf7-to-webhook-uploads/<form-id>/<date>_<random>/` and passes a **public URL**; or with **"Send content"** checked, sends `{filename, content: <base64>}` inline ("The body grows by about a third… the destination has to decode it").
- "Add to Library" option stores files as private attachments (useful intermediate state).
- Sources: <https://wordpress.org/plugins/cf7-to-zapier/> and <https://cf7-to-webhook.valney.dev/docs/how-to/send-files>

**Limitations to note:**
- A webhook URL cannot itself commit to GitHub. Someone must receive it: Zapier/Make/n8n (then their GitHub integration creates/updates the file — both support "create or update file" actions), or a custom endpoint we build (Cloudflare Worker, tiny PHP app, etc.).
- Binary-in-JSON (base64) inflates size ~33%; a 2 MB spreadsheet ≈ 2.7 MB body — fine for Zapier/Make on paid tiers, often rejected on free tiers; many webhook receivers cap bodies at 1–6 MB.
- Error handling: on webhook failure the plugin can email the admin, but there is no retry queue; a transient failure loses the submission unless "Add to Library" is enabled as a fallback store.
- "Link" mode requires the uploaded file to stay publicly reachable (or at least reachable by the automation tool) — that publishes submissions at a guessable URL if left enabled; must be paired with immediate fetch+delete or private hosting.
- Other CF7 webhook add-ons (`wods-webhook-for-contact-form-7`, "Webhooks for Contact Form 7" — 70+ installs, `wpcf7_before_send_mail`-like send, Bearer token support; `CF7 Apps` 300k+ installs with a webhook module) offer the same shape: JSON POST, no native GitHub commit.
- **CF7 Google Sheets** style plugins (e.g. CF7 to Google Sheets) target Sheets/Drive, not GitHub — not applicable.
- `wpcf7` also has `wpcf7_form_response_output` etc., but none of this avoids the need for an intermediary.

**Verdict:** CF7 + webhook works but adds a third-party intermediary and a subscription/ops burden, and weakens validation guarantees. It is the fastest route if the site owner wants *zero* custom PHP, accepting a monthly SaaS cost and a second data hop. The existing site uses wp-file-upload, not CF7, for the submission page — switching form plugins is unnecessary extra risk.

---

## 4. Existing WordPress plugins that commit files to GitHub

Searches of the wordpress.org plugin directory ("github upload", "github push", "github commit", "git updater", "url:github") plus known-name checks:

| Plugin | Slug | What it does | Commits uploads to a repo? |
|---|---|---|---|
| **Posts to GitHub** | `posts-to-github-md` | Exports *posts* (Markdown + front matter) to a repo via the GitHub REST API (Contents API single-file mode; Git Data API for bulk). v1.5.16, 2026-10-25, <10 installs, requires a PAT, repo+branch configurable. | **No** — text posts only, not arbitrary binary uploads; also unproven, tiny user base |
| Git Updater (afragen) | not in directory (GitHub/git-updater.com) | Updates *installed WP plugins/themes from* GitHub/GitLab/Bitbucket/Gitea | **No** — read/update direction is reversed; this is the "GitHub Updater" people usually mean |
| GitHub Updater (old name of above) | — | Same | No |
| Deployer for Git | `deployer-for-git` | Installs/updates plugins & themes from a Git host, one click | **No** |
| SSH SFTP Updater Support | `ssh-sftp-updater-support` | SFTP updates for WP core/plugins | **No** |
| WP Webhooks (Cozmoslabs) | `wp-webhooks` | Outbound webhooks/automation (20k installs); has file/media actions but targets generic HTTP endpoints, not the Git Data API | **No** — could be a glue piece, not a GitHub client |
| CF7 to Webhook | `cf7-to-zapier` | See §3 | **No** (needs intermediary) |
| Notification (K. Mikita) | `notification` | Rich notifications incl. webhook triggers | **No** |

Sources: <https://wordpress.org/plugins/posts-to-github-md/>, <https://wordpress.org/plugins/deployer-for-git/>, <https://wordpress.org/plugins/ssh-sftp-updater-support/>, <https://wordpress.org/plugins/wp-webhooks/>, <https://git-updater.com/> and <https://github.com/afragen/git-updater>, <https://wordpress.org/plugins/notification/>; directory searches: <https://wordpress.org/plugins/search/github%20commit/>, <https://wordpress.org/plugins/search/github%20push/>.

**Conclusion:** there is no maintained, fit-for-purpose "push uploaded files to a GitHub repo" plugin. The two nearest candidates (Posts to GitHub — wrong payload type; a generic webhook plugin — needs a translator) both confirm the shape of the solution: a thin custom layer speaking `api.github.com` from PHP. Git Updater/GitHub Updater must **not** be installed for this purpose; it solves plugin updates, not uploads.

---

## 5. Custom plugin (or mu-plugin): design and feasibility

Reference pattern (all steps are plain WordPress + GitHub REST):

1. **Trigger.** `add_filter('wfu_after_upload', 'wdl_push_to_github', 10, 2);` — receives `files[]` with `filepath`, `original_filename`, `user_data` (club name/email fields), `upload_result`. Alternative hook points: `wfu_after_file_upload` (per file) or, if we move to CF7, `wpcf7_before_send_mail`.
2. **Validate** (see §7): extension `.xlsx` only; `finfo` MIME ∈ `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (OOXML = zip) or generic `application/zip` fallback; real-path under the upload dir; size cap (e.g. 5 MB); filename regex `^[0-9]{1,4}[.][A-Za-z0-9._-]{0,60}\.xlsx$` after mapping club name → club number via the league's club list (already maintained in `data/reference/clubs.csv`).
3. **Rename** deterministically: `data/<season>/<event>/club-submissions/<club_number>.submission.xlsx` — wait: repo convention is `<club number>.<anything>.xlsx`, so write `<club_number>.xlsx` (allow the pipeline's `<club>.{rest}.xlsx` glob — `make`/ingest accepts any suffix).
4. **Commit via GitHub REST API** (two viable routes):

   **Route A — Contents API (simplest, single file):**
   - `GET /repos/{owner}/{repo}/contents/{path}?ref=<branch>` → existing `sha` (or 404 = new file)
   - `PUT /repos/{owner}/{repo}/contents/{path}` with `{message, content: base64, sha?, branch}`
   - Pros: 2 API calls; human-readable; atomic per file.
   - Cons: one file per commit; 409 on concurrent updates (retry once); not suitable for multi-file atomic commits.
   - Docs: <https://docs.github.com/en/rest/repos/contents#create-or-update-file-contents>

   **Route B — Git Data API (blob → tree → commit → ref):**
   - `POST /repos/.../git/blobs` (base64) → `POST .../git/trees` (base_tree = branch tip) → `POST .../git/commits` → `PATCH /repos/.../git/refs/heads/<branch>`
   - Pros: atomic multi-file commits; standard for "generated commit" tooling; required if we ever commit the season metadata alongside.
   - Cons: ~4–5 calls; must handle ref update races (422/409 → re-fetch and retry).
   - Docs: <https://docs.github.com/en/rest/git/blobs>, <https://docs.github.com/en/rest/git/trees>, <https://docs.github.com/en/rest/git/commits>, <https://docs.github.com/en/rest/git/refs>

5. **Branch + PR strategy (idempotent):** use a single deterministic branch per event, e.g. `submissions/2026-27/event-4`. On each upload:
   - ensure branch exists (GET ref; else create from `main` via `POST /git/refs`);
   - commit the file onto it;
   - `POST /repos/{owner}/{repo}/pulls` with `head=submissions/2026-27/event-4`, `base=main`, `title="Submissions: 2026-27 event 4"` — if a PR already exists for that head, GitHub returns 422 "A pull request already exists"; treat as success (or look it up with `GET /pulls?head=owner:branch&state=open` and update the body).
   - Each new commit re-triggers `results.yml` on that branch (it already handles any branch push touching `club-submissions/**`), which regenerates results and keeps its own PR open. The existing workflow requires no changes.
   - Alternative: direct-to-main commits — rejected; the repo convention is PRs to `main`, and ingestion should stay reviewable.
6. **Auth — preferred: GitHub App.**
   - Register a GitHub App (Settings → Developer settings) with **Repository permissions: Contents: Read & Write, Pull requests: Read & Write**, nothing else. Install it on `rleyton/westleague` only.
   - Store `APP_ID`, `INSTALLATION_ID`, and the PEM private key in `wp-config.php` (or better, env vars consumed by it). WordPress leads read via `define('WDL_GH_APP_ID', …)` etc.
   - Per request: build a JWT (RS256, iss=APP_ID, exp ≤ 10 min) with `openssl_sign()` (openssl extension is effectively universal on WP hosts; verify with host), `POST /app/installations/{id}/access_tokens` → installation token valid **1 hour**, scoped to that repo. Cache it in a transient for 55 minutes to avoid re-minting on every submission.
   - If JWT minting is undesirable, the same App can be used with… no — PATs are the fallback:
   - **Fallback: fine-grained PAT** — repository `rleyton/westleague` only, permissions Contents R/W + Pull requests R/W, expiry ≤ 12 months, calendar a rotation reminder. Stored the same way (wp-config constant). Simpler (no JWT), but is a personal credential on the server and must be manually rotated. Classic PATs (`repo` scope) should be avoided — far too broad.
   - Sources: <https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation>, <https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app>, <https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app>, <https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens>, <https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens>
7. **Secrets storage.** `wp-config.php` constants (outside repo, not world-readable, survive DB leaks) are the best available option on stock WordPress — there is no first-class secret manager. Options in ascending order of sophistication: (a) `wp-config.php` defines; (b) environment variables injected by the host (`getenv()`); (c) an external secrets manager fetched at runtime (overkill at this scale). **Never** in `wp_options`, never in post meta, never enqueued to JS, never in error output. Note wp-config.php is readable by PHP but not served by the web server on sane hosts; confirm the host serves it as PHP (standard) and that `define('WP_DEBUG', false)` with `WP_DEBUG_DISPLAY=false` and `WP_DEBUG_LOG` to a path outside webroot (or at least outside uploads).
8. **PHP HTTP layer:** use `wp_remote_post()`/`wp_remote_request()` with `timeout` 15–30s, `sslverify => true`, explicit `headers` (`Authorization`, `Accept: application/vnd.github+json`, `X-GitHub-Api-Version: 2026-03-10`), `body` JSON. `WP_Error` on WP_Http failure → log + admin email + friendly visitor message ("submission received, will appear after review" — do NOT claim success if the commit failed; better: store file locally and flag for retry). `WP_HTTP_BLOCK_EXTERNAL` must not be `true`, or `api.github.com` must be in `WP_ACCESSIBLE_HOSTS`. Source: <https://developer.wordpress.org/plugins/http-api/>, <https://developer.wordpress.org/reference/functions/wp_remote_post/>, <https://developer.wordpress.org/reference/classes/wp_http/block_request/>
9. **Error handling & observability:** on any GitHub API non-2xx: log status + body (redact `Authorization`), `wp_mail()` to the league admin with club/file/error, leave a transient flag so the admin dashboard notice shows "1 submission pending retry"; a WP-Cron retry (`wp_schedule_single_event`) can retry the commit with backoff. Never echo API responses to the browser.
10. **Rate limiting / abuse:** plugin-level honeypot (already in wp-file-upload) + an IP transient throttle (e.g. 5 uploads / 10 min / IP) in our hook; optionally Cloudflare Turnstile/reCAPTCHA (Pro feature or snippet). GitHub-side costs: ~6 API calls per submission — trivial vs 5,000 req/h App limit.
11. **Testing:** PHPUnit with `pre_http_request` filter to stub `api.github.com` (WP HTTP API is filterable — clean seam for unit tests, no network); integration test on a staging site against a throwaway repo; verify idempotency by double-submitting.

**Nonce/capability note:** the hook runs inside the plugin's upload request; our code must not perform any extra privileged action based on unsanitised input. All input (`user_data`, filenames) is treated as hostile: `sanitize_file_name()`, allowlist regex, `wp_check_filetype_and_ext()` (images only, so use `finfo` for xlsx), `realpath()` containment check.

**Estimated size:** ~350–500 lines incl. settings page (store season/event template or a "current event" option), tests, readme. An experienced WP dev: 2–4 days end-to-end including host verification; a maintainer comfortable with WP but not GitHub's API: add ~1 day.

---

## 6. Architecture options compared

### A. Push: WP → GitHub directly (custom plugin, §5)
- ✅ Immediate (seconds); no extra infrastructure; visitor gets instant feedback; works behind NAT; no inbound access needed.
- ❌ GitHub credentials live on the WordPress host; custom code to maintain; PHP host must reach api.github.com.

### B. Push: WP → webhook intermediary (Zapier/Make/n8n/Cloudflare Worker) → GitHub
- **Zapier/Make:** 0.5–1 day setup; £15–30/month; built-in GitHub "create/update file" actions; but file must transit their infra (base64), free tiers cap body size and tasks/month; multi-file/multi-step error handling is fiddly; vendor lock-in; still needs the CF7/wp-file-upload → webhook glue.
- **Cloudflare Worker (DIY):** ~0.5–1 day; free tier ample (100k req/day); worker holds the GitHub App key (wrangler secret); WP side is just an HTTP POST from our tiny plugin (or CF7-to-Webhook pointed at the worker). Strongest version of "WP knows nothing secret"; two systems to deploy instead of one.
- ✅ Keeps GitHub token out of WordPress entirely; any failure isolated to the worker; easy to log/alert.
- ❌ Extra moving part; worker must be maintained; debugging crosses two stacks.

### C. Pull: GitHub Action polls WordPress on a schedule (cron or `workflow_dispatch`)
- WP exposes either (i) a tiny authenticated REST endpoint (custom plugin, ~80 lines: lists new uploads since last sync, serves bytes to the runner over HTTPS with a bearer token / HMAC), or (ii) plain SFTP/SCP access for the runner if the host provides SSH (many shared hosts do), or (iii) the existing `wp-content/uploads/...` over Basic-Auth'd rsync (ugly; not recommended).
- GitHub holds a read-only credential *for WP* (or an SSH key with a forced-command), never a write token on WP; a WP compromise yields nothing towards GitHub write access.
- Latency = poll interval (e.g. 10 min cron) — fine for this use case.
- Reuses existing CI machinery: the Action just commits fetched files onto `submissions/...` branch → existing `results.yml` takes over.
- ❌ Slightly more moving parts than A; needs WP-side endpoint either way (so the "no custom code" hope is illusory unless SFTP is available); outbound-from-GitHub must reach the host (usually fine; host firewalls can block Actions IP ranges — check).

### D. Status quo+: manual download/commit (today's process)
- Zero build; ~10 minutes of volunteer time per event; error-prone filename/club mismatches; but **zero new attack surface**. Worth stating as the baseline to beat.

**Comparison matrix**

| | A: WP push plugin | B1: Zapier/Make | B2: CF Worker | C: Pull (Action/cron) | D: Manual |
|---|---|---|---|---|---|
| New code | ~400 lines PHP | none (config) | ~100 lines JS + tiny WP sender | ~80 lines PHP + YAML | none |
| New infra | none | SaaS subscription | Cloudflare (free) | none (GitHub-hosted) | none |
| Secrets on WP | GitHub App key/PAT | none (webhook URL w/ secret) | shared webhook secret | none (inbound token only) | n/a |
| Failure modes | WP→GitHub API outage; token expiry | SaaS outage; plan limits; silent drops | worker bugs | WP unreachable from runner; SFTP drift | human error |
| Latency | seconds | seconds–minutes | seconds | poll interval | days |
| Ongoing cost | £0 | £15–30/mo | £0 | £0 (Actions minutes) | volunteer time |
| Fits existing repo conventions | Yes (branch + PR + existing workflow) | Yes (same API calls) | Yes | Yes (extra commit step) | Yes |

**Recommendation: A (custom plugin) as primary; C as the fallback if the host forbids outbound HTTPS from PHP or the owner is uncomfortable with secrets on the box; D as the documented manual fallback either way.** B only if the owner insists on zero custom PHP and accepts the SaaS cost and base64 juggling.

---

## 7. Security and privacy notes

**Upload abuse (public, unauthenticated form):**
- Allowlist `.xlsx` **only** (clubs submit spreadsheets; reject `.xlsm`/`.xlsb` — macro-capable). Check real bytes: `PK\x03\x04` zip signature + `[Content_Types].xml` containing the spreadsheetml main type; reject otherwise. (`finfo` reports `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` or `application/zip`.) `wp_check_filetype_and_ext()` only reliably validates images, so for OOXML do the zip sniff manually (`ZipArchive`, guarded by `class_exists`).
- **Never** trust the client filename for the repo path. Strip directories (`basename()`), whitelist `^[a-z0-9._-]+$`, map club name → club number via the reference list, and *generate* the stored name.
- Path traversal: enforce `realpath($dir)` prefix check; the repo path segments (`data/<season>/<event>/club-submissions/`) come from server config (a settings field with a regex whitelist `^[0-9]{4}-[0-9]{2}$` and `^[0-9]+$`), never from the form.
- **No PHP execution from uploads:** uploads stay under `wp-content/uploads/` (WP's default `.htaccess` in core does not disable PHP; the 4.24.8 change blocks writing outside wp-content, but uploads are still executable on Apache unless the host disables PHP in uploads — **verify with host**; on Nginx, `location ~ \.php$` under uploads must 403 — most managed hosts do this). Our stored filename `.xlsx` already avoids being interpreted as PHP even if MIME checks fail.
- Rate-limit per IP (transient), honeypot (built into wp-file-upload), and consider Cloudflare Turnstile (free) if spam appears.
- Zip-bomb/size: cap decompressed size (`ZipArchive::statIndex` sum) as well as raw size.

**Token safety:**
- GitHub App private key in `wp-config.php` (or env), never in git, never in `wp_options`, never echoed. `WP_DEBUG` off; `WP_DEBUG_LOG` to a non-public path if enabled.
- Installation tokens expire in 1h and are scoped to one repo — a leak is bad but bounded (vs a classic PAT's full-account access). Rotate the App key annually; installation tokens need no rotation (auto).
- Log lines must never include the `Authorization` header; when logging WP_Error responses, redact `headers['Authorization']`.

**Privacy (GDPR-ish, UK GDPR):**
- The repo is public-by-default on GitHub Pages-adjacent setups (this repo publishes results publicly; runners' **names are already public**). Submission *files* may also carry contact emails/phone numbers of club volunteers in hidden columns — committing those into a public repo would leak personal data. **Mitigations:** (i) instruct clubs (form help text) that the file is committed to a public repository and must contain results only, no personal contact details beyond runner names; (ii) option: run a sanitiser in the plugin that strips extra sheets/columns matching `email|phone|address` headers before commit; (iii) if in doubt, make the submissions land in a **private** staging repo and have the pipeline copy *derived, non-personal artefacts* (results) to the public one — but that breaks the current "commit path = data/..." design, so prefer (i)+(ii).
- Privacy notice on the form: what is collected (club, file, contact email for support), where it goes (GitHub, public repo), retention (source files retained for the season; contact emails not retained in the repo), lawful basis (legitimate interests / consent via the form).
- Right of erasure: deletions = removing the file from the repo (git history rewrites needed for full erasure — document this limitation honestly on the privacy notice).
- Keep a record of which submission was committed (upload id ↔ commit SHA) in a private log for audit.

**WordPress-specific:**
- Capabilities: the commit code runs in the uploader's unauthenticated request context — never call `current_user_can()`-protected admin functions expecting privilege; everything must be safe pre-auth. Conversely, admin pages (settings) must gate on `manage_options` + nonce.
- Nonces/CSRF: our settings form uses standard WP nonces; the upload path relies on the plugin's own nonce handling (it sends one) — we do not mint our own.
- Escape everything on output (`esc_html`, etc.) if we render admin UI.
- Keep the companion plugin tiny and audited; every additional plugin is attack surface. Pin/autoload it deliberately; the site currently carries no abandoned plugins (verified via the two researched — both maintained).

---

## 8. Effort and cost estimate

| Option | Build | Test | Ongoing/yr | Notes |
|---|---|---|---|---|
| A. Custom plugin (recommended) | 1.5–3 d | 0.5–1 d (staging + double-submit + failure injection) | ~0.5 d (version bumps, WP core updates) | One codebase; no fees; secrets on WP |
| B1. CF7 + Zapier/Make | 0.5 d | 0.5 d | subscription £15–30/mo + 1 h/yr | base64 limits; SaaS dependency; still need CF7 migration from wp-file-upload |
| B2. WP → Cloudflare Worker → GitHub | 1–2 d | 0.5 d | ~1 h/yr | two deploy targets; cleanest secret separation short of pull model |
| C. Pull via scheduled Action + REST endpoint on WP | 1–2 d | 0.5 d | ~1 h/yr | no GitHub secrets on WP; 10-min latency; needs token on WP for *read* direction |
| D. Manual (status quo) | 0 | 0 | ~3–5 h/season of volunteer time | error-prone; no audit trail |

Hidden costs to budget for all coded options: deciding the branch/PR naming, README/agreement with the league on the "public repo" question (§7), and updating the plugin when WordPress/WP changes hook behaviour (rare but real — the plugin ecosystem churns).

**Cheapest robust path:** A, with D as documented fallback. If the owner balks at any code on WP, B2 is the next best.

---

## 9. Concrete next steps (for the decision-maker)

1. Confirm with the host (in writing): PHP version ≥ 8.1; `curl`, `openssl`, `zip` extensions; outbound HTTPS to `api.github.com:443` allowed; `WP_HTTP_BLOCK_EXTERNAL` not set; `max_upload_size` ≥ 10 MB; PHP execution disabled in `uploads/`; who can read `wp-config.php`.
2. Decide repo visibility policy for submission files (see §7) — **this is the only truly awkward question**; everything else is engineering.
3. Decide push (A) vs pull (C). Push matches the existing mental model and is instant; pull keeps WP credential-free.
4. If push: register the GitHub App (Contents + Pull requests, this repo only), store key in `wp-config.php`, build the companion plugin per §5, test on a staging clone against a scratch repo, then point at `rleyton/westleague`.
5. Keep wp-file-upload as-is (upgrade to ≥5.3.4), enforce `.xlsx` + size limit in its settings, and add the JS-disabled fallback message already native to it.
6. Add a privacy notice line to the submission page; add the club-number → filename mapping help text.
7. Update `results.yml` only if branch naming changes from `submissions/<season>/<event>` — otherwise untouched.

---

## 10. What success looks like

A club uploads `7.giffnock.xlsx` on the submission page; ≤60 s later a branch `submissions/2026-27/event-2` carries `data/2026-27/2/club-submissions/7.xlsx`; `results.yml` fires; a results PR opens/updates automatically; the admin gets one email ("submission received from Giffnock, commit <sha>"); failures produce a visible admin alert and an email with the error — never silent loss.

---

## 11. Sources

**WordPress File Upload / Iptanus**
- Plugin page: https://wordpress.org/plugins/wp-file-upload/
- Filters/actions reference: https://www.iptanus.com/filters-and-actions-of-iptanus-file-upload-plugin/
- Knowledge base: https://www.iptanus.com/knowledge-base/ ; Security: https://www.iptanus.com/file-upload-security/ ; Pro pricing: https://www.iptanus.com/pricing/

**Contact Form 7**
- File uploads: https://contactform7.com/file-uploading-and-attachment/
- CF7 to Webhook: https://wordpress.org/plugins/cf7-to-zapier/ and docs https://cf7-to-webhook.valney.dev/docs/how-to/send-files and https://cf7-to-webhook.valney.dev/docs/how-to/headers-and-authentication
- Webhooks for CF7 (mini alts): https://wordpress.org/plugins/wods-webhook-for-contact-form-7/ , https://wordpress.org/plugins/wp-webhooks/ , https://wordpress.org/plugins/cf7-google-sheets/ (n/a for GitHub)
- Other CF7 bridges: https://wordpress.org/plugins/contact-form-7-honeypot/ (CF7 Apps), https://wordpress.org/plugins/notification/

**Other WordPress plugins checked**
- Posts to GitHub: https://wordpress.org/plugins/posts-to-github-md/
- Deployer for Git: https://wordpress.org/plugins/deployer-for-git/
- Git Updater (not in wp.org directory): https://github.com/afragen/git-updater , https://git-updater.com/
- SSH SFTP Updater Support: https://wordpress.org/plugins/ssh-sftp-updater-support/
- Plugin searches: https://wordpress.org/plugins/search/github%20commit/ , /github%20push/, /github%20upload/, /webhook/, /git-updater/

**WordPress developer docs**
- HTTP API / wp_remote_post: https://developer.wordpress.org/plugins/http-api/ , https://developer.wordpress.org/reference/functions/wp_remote_post/
- wp_check_filetype_and_ext: https://developer.wordpress.org/reference/functions/wp_check_filetype_and_ext/
- WP_HTTP_BLOCK_EXTERNAL / WP_ACCESSIBLE_HOSTS: https://developer.wordpress.org/reference/classes/wp_http/block_request/ ; discuss: https://deliciousbrains.com/wp-migrate-db-pro/doc/wp_http_block_external/
- General requirements: https://wordpress.org/about/requirements/

**GitHub**
- Contents API (create/update file): https://docs.github.com/en/rest/repos/contents
- Git Data API: https://docs.github.com/en/rest/git/blobs , /rest/git/trees , /rest/git/commits , /rest/git/refs
- Pull requests API: https://docs.github.com/en/rest/pulls/pulls
- GitHub Apps auth: https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/authenticating-as-a-github-app-installation and https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app ; apps API: https://docs.github.com/en/rest/apps/apps#create-an-installation-access-token-for-an-app
- Fine-grained PATs: https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens and permissions reference: https://docs.github.com/en/rest/authentication/permissions-required-for-fine-grained-personal-access-tokens

**Repo context**: `github.com/rleyton/westleague` (local checkout); workflow `.github/workflows/results.yml` (push to any branch touching `data/*/*/club-submissions/**` → regenerate → PR to main); submissions convention `data/<season>/<event>/club-submissions/<club>.<freetext>.xlsx` (observed: `27.{name}.xlsx` style mixed with numeric prefixes).

---

## 12. Could NOT verify

1. **The live site's actual configuration** — ~~plugin versions installed today~~ **confirmed by the owner 2026-12-11: Iptanus File Upload v5.3.4**. Still to confirm with the host/site admin: PHP version, whether outbound HTTPS to `api.github.com` works from the host, `WP_HTTP_BLOCK_EXTERNAL` status, `uploads/` PHP-execution posture. All must be confirmed with the host/site admin (§9 step 1).
2. **Repo visibility** — `rleyton/westleague` appears to be public (Pages publishes from it); if so, submission files (and anything in them) become public on commit — flagged in §7 but not independently confirmed against GitHub.
3. ~~**Exact installed version of wp-file-upload on the site**~~ — **confirmed 2026-12-11 by the owner: v5.3.4** (current release, includes the upload-sanitisation fixes).
4. **Contents-API size ceiling for PUT** — docs only state GET-side limits (1 MB full / 100 MB raw); club spreadsheets observed are ≪1 MB so this is theoretical, but verify against GitHub's current docs when implementing.
5. **CF7-to-Webhook practical base64 body limit on their side** — documented only as "body grows by a third"; no hard number published; free-tier Zapier/Make ceilings would govern end-to-end.
6. **Behaviour of `wfu_after_upload` when upload fails** — hook receives `upload_result=error`; our handler must branch on it (tested only via reading the filter docs, not by execution).
7. **Whether the host allows outbound port 443 to arbitrary hosts** (some managed hosts allowlist only specific APIs) — explicitly on the §9 checklist.
8. **GitHub App installation flow on a personal (non-org) repo** — supported (install on your own account's repo), but the exact settings UI path should be walked through once during implementation.
9. **GDPR sign-off** — the privacy-notice wording in §7 is a sketch for the club volunteer liaison, not legal advice.

---

## 13. Suggested decision

Build **Option A** (custom companion plugin to wp-file-upload), with branch-per-event and the results workflow untouched; document **Option D** (manual commit) as the permanent fallback; revisit **Option C** (pull model) only if the host refuses outbound HTTPS or the owner rejects any secret on the web server. Do **not** buy a SaaS automation plan for this; do **not** switch form plugins; do **not** install Git Updater.
