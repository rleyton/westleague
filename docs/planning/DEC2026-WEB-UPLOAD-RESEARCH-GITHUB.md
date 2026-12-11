# DEC2026 — Web upload page for club submissions: GitHub-side options research

**Date:** 2026-12-11
**Status:** Research complete — input to an architecture decision, not a decision itself
**Scope:** How a public, unauthenticated web page (hosted on GitHub Pages or any static host) could let a non-technical club volunteer upload an `.xlsx` that ends up as a commit on a branch of this repo, triggering the existing `results.yml` workflow (submission path glob: `data/<season>/<event>/club-submissions/**`) and its PR-to-main flow.

Every factual claim carries a source URL. Items I could not verify are flagged explicitly in §11.

---

## 1. Executive summary

- **A purely static page cannot write to this repository.** Any browser-side call to the GitHub API with a write-scoped token exposes that token to every visitor; GitHub's own docs and OWASP guidance treat client-side tokens as public. There is no anonymous write path. (§2, §3)
- **GitHub-native intake without a backend exists but is a poor fit:** issue forms now support file `upload` fields (`.xlsx`, up to 25 MB), but filing an issue requires a GitHub account — a non-starter for volunteer race secretaries. Attachment URLs can be scraped by a workflow, but this path is fragile, undocumented, and still requires the uploader to have an account. (§3)
- **Git-based CMSs (Decap, Sveltia, TinaCMS) do not fit either**: they all require the editor to authenticate to GitHub (OAuth), i.e. a GitHub account per club, plus either a (now niche) OAuth token-exchange service or a hosted auth service. Not anonymous. (§4)
- **The realistic shape is a tiny serverless function** (one Cloudflare Worker, or a Netlify/Vercel/Deno/Lambda equivalent, all free at this volume) that: receives the multipart upload → validates (extension, magic bytes, size, club ID pattern, Turnstile/honeypot) → creates a branch via the GitHub Git Data API using a **GitHub App installation token** → commits the file at `data/{season}/{event}/club-submissions/{club}.xlsx` → opens a PR. The existing `results.yml` fires on the push and opens the results PR; merging stays a human act. (§5, §9)
- **Credential:** a GitHub App (not a PAT) with `Contents: write` + `Pull requests: write` (+ implicit `Metadata: read`), installation scoped to this one repo. Installation tokens expire after 1 hour and are minted per-request. (§6)
- **Uploads up to ~200 MB are possible via the Contents API** (raw media types 1–100 MB) and effectively unlimited via the Git Data API (blob limit 100 MB; practical cap far above our ~200 KB files). GitHub hard-blocks >100 MiB files. (§7)
- For this league (a handful of uploads per event, ~100 KB each), **any of the five serverless free tiers is effectively free forever.** Recommended: one Cloudflare Worker with Workers Static Assets serving the upload page itself, or the same pattern on Netlify if a Netlify account already exists.

---

## 2. GitHub Pages constraints

GitHub Pages is a **static site host only**. Direct quotes/facts from the docs:

- "GitHub Pages is a static site hosting service that takes HTML, CSS, and JavaScript files … and publishes a website." — https://docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages
- No server-side code execution, no server-side sessions, **no secrets store**, no environment variables injected at runtime. Anything the page does, it does in the visitor's browser with the visitor's credentials. There is no way to hold a write token "server-side" because there is no server.
- Usage limits (https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits):
  - Recommended source-repo size ≤ 1 GB; published site ≤ 1 GB; soft bandwidth cap 100 GB/month; deploy timeout 10 min; 10 builds/hour (soft). None of these matter for a small upload page.
  - "GitHub Pages sites shouldn't be used for sensitive transactions like sending passwords or credit card numbers" — an upload form is arguably fine, but this is a reminder Pages is not a transactional backend.
- Pages cannot set custom security headers/CSP beyond what the platform provides; anything dynamic must come from a third party.
- Pages sites are public (our repo is public anyway — see the task context: tracked submissions are already public).

**Conclusion:** the upload page can live on Pages (or in this repo's Pages site, or on Cloudflare Pages/Netlify), but the *write* must happen elsewhere.

## 3. Can a static page call the GitHub API directly? No.

- All state-changing GitHub API endpoints require authentication. Unauthenticated requests are limited to **public read-only data at 60 requests/hour** and cannot create branches, commits, PRs or contents: https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api ("You can make unauthenticated requests if you are only fetching public data"; 60/hr primary limit).
- Creating/updating a file: `PUT /repos/{owner}/{repo}/contents/{path}` requires `contents:write` — a token must be presented (https://docs.github.com/en/rest/repos/contents). Any token embedded in the page's JavaScript is visible to every visitor (view-source), is effectively world-public, and can be used to write to (or delete from) the repo, push branches, etc. GitHub's own guidance treats client-side secrets as compromised ("Never include your app's client secret in client-side code or in code that runs on a user device." — rate-limits doc, above; and "Treat your access tokens like passwords" — https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token).
- A GitHub App's *installation token* is likewise a bearer credential; minting it requires the App's private key — that cannot live in browser code.
- **Conclusion: no safe way. A backend (of some kind) is mandatory for a no-login public upload path.** The only zero-backend designs are the GitHub-native intake flows below, and all of them require the uploader to have a GitHub account.

### 3.1 GitHub Issue Forms with an `upload` field (the closest thing to "built-in")

Issue forms now support a dedicated `upload` field type:

> "Contributors can drag and drop files or click to browse and select files directly within the form." Supported types include **`.xlsx` (Documents, 25 MB)**, plus `.csv`/`.json`/`.txt` (25 MB), images 10 MB, videos 100 MB. `accept` validation can restrict to `.xlsx`.
> Source: https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-githubs-form-schema (see `upload` section) — the whole form schema is in public preview, subject to change.

How it could be wired: an issue-form template with an `upload` field → a workflow on `issues: [opened]` matching the template extracts the `github.com/user-attachments/assets/<uuid>` URL from the issue body, `curl -L`s it, validates, and commits it to `data/<season>/<event>/club-submissions/<club>.xlsx` on a branch, then opens a PR.

Why it **fails the brief**:
- **Filing the issue requires a (free) GitHub account.** Explicitly ruled out ("anything requiring GitHub accounts is a non-starter"). Volunteers would need accounts, and issues would come from individual volunteers' accounts — attribution and account-management overhead per club.
- Attachments in issue bodies have **no documented API**. `gh` has no download command (cli/cli#9046, open since May 2024, closed by maintainers as blocked-on-platform: https://github.com/cli/cli/issues/9046). Maintainers state attachments "are supported by GitHub … so people will do so", and a community member reports a working pattern of grepping the body for `user-attachments` URLs and curling them — workable but unsupported (see that thread, comment by `vim-usds`, 2024-09-29: "Here's a workflow file that is able to grab an XLS attachment from the body of an issue").
- URL stability/auth is murky: `user-attachments` links for **public** repos resolve for anonymous fetchers (redirect chain ends at `private-user-images.githubusercontent.com` URLs carrying short-lived signed JWTs — see e.g. https://pixelvault.dev/blog/private-user-images-githubusercontent-broken/ and the tokens visible in https://github.com/cli/cli/issues/9046#issuecomment-5593031238). For **this repo (public)**, a workflow with `GITHUB_TOKEN` can generally fetch them, but this is undocumented and could change without notice. Files in **private** repos' issues are not fetchable with normal tokens (https://github.com/orgs/community/discussions/162417).
- No validation at the door: junk files land in an issue first; moderation burden; issue spam is a real problem (anyone with a GitHub account can file).

**Verdict: technically workable, practically unusable for this league** (account requirement + fragility). Worth knowing about; not recommended.

### 3.2 Discussions, Gists, repository_dispatch, workflow_dispatch

- **Discussions**: creating one requires a GitHub account; attachments behave like issue attachments. Same problem, worse moderation tooling.
- **Gists**: require an account to create; no anonymous/unauthenticated creation. Not viable.
- **`repository_dispatch`** (https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event): requires an authenticated token with `repo` scope — there is no anonymous dispatch. It is a fine *internal* trigger (our backend could use it instead of pushing a branch), but it cannot be called from the browser.
- **`workflow_dispatch`**: requires a token with appropriate permissions (and the workflow on the default branch). Not anonymous; not a browser-callable intake.
- **Organisation-level features** (org issue templates, moderation, required workflows): none of these remove the GitHub-account requirement for the submitter.

### 3.3 GitHub Apps as "anonymous intake"? No.

A GitHub App is installed by an account owner; its installation token lives server-side. It removes the "personal PAT" problem (see §6) but is not a public endpoint by itself — it still needs something (our backend) to hold the private key and field the HTTP request.

## 4. Git-based CMS / static-site admin options

All of these are designed around **authenticated, GitHub-account-holding editors**. None allows anonymous public upload. Summary:

| Tool | How it authenticates | Anonymous public upload? | Fit for "xlsx → fixed repo path + PR" | Maintenance status (Dec 2026) |
|---|---|---|---|---|
| **Decap CMS** (ex-Netlify CMS) | GitHub/GitLab/Bitbucket OAuth via an **external OAuth client** (community-maintained, e.g. `netlify-cms-github-oauth-provider` variants — none officially hosted free; Netlify's own was discontinued) or Git Gateway (Netlify Identity) | **No** — every editor needs a GitHub account (or Netlify Identity) | Poor: it's a *content editor UI*, not a single-file upload button; config is YAML-driven forms → produces commits directly on a branch, and has an editorial workflow (PR mode), so the PR part is plausible — but auth is the blocker | Active-ish; "Decap Turbo" hosted tier launched; repo ~19.5k stars. Source: https://decapcms.org/docs/intro/, https://decapcms.org/docs/external-oauth-clients/ |
| **Sveltia CMS** | Same model as Decap (GitHub OAuth via `sveltia-cms-auth` worker or third-party clients) | **No** | Same as Decap; modern rewrite, single maintainer, v5.x | Active but young/solo-maintainer (beta label dropped 2026; see https://sveltia.app / https://github.com/sveltia/sveltia-cms) |
| **TinaCMS** | Tina Cloud (hosted auth, free tier: 2 users) or self-hosted backend | **No** | Overkill; general-purpose CMS | Active; https://tina.io |
| **Staticman** | Repo-scoped encrypted deploy key + Heroku/self-host; writes via the GitHub API | **No** (but it *is* anonymous-friendly for comment-style forms — closest of the four) | Conceptually close: receives a form POST and commits files to GitHub. But: effectively unmaintained (repo archived/stagnant, `staticman.net` domain compromised/redirecting to spam per open issues), Node, awkward to run free, file-type handling designed for comments/JSON not binary xlsx | **Effectively unmaintained / unsafe to adopt** — https://github.com/eduardoboucas/staticman |
| **Netlify Forms** | None needed (form POST to Netlify) | **Yes** (submissions by anyone) | Stores submissions in Netlify (email + dashboard); free tier **100 submissions/month, 10 MB upload cap** (paid from ~$10/mo for uploads). Files are **not committed to GitHub** — a human or a bridge (Zapier/Make/Zapier→GitHub, or the Netlify API) must fetch them and open the PR. Straightforward, but adds a paid/external dependency and a manual or fragile bridge step | Active; https://www.netlify.com/pricing, https://answers.netlify.com/t/file-upload-limits-on-forms/136798 |
| **Formspree** | None | **Yes** | Free tier: 50 submissions/mo, **no file uploads on free**; paid ($10/mo) adds uploads (1 GB, 25 MB/file, max 5 files). Delivers by email/webhook — you still need a bridge (webhook → your tiny function) to land the file in GitHub | Active; https://formspree.io/plans |
| **FormSubmit / Static Forms / Getform** | None | **Yes** | Similar; uploads/size limits vary; same "still need a bridge" limitation | Niche; check each before relying on it |

**Net effect:** no off-the-shelf CMS/form product commits an uploaded `.xlsx` straight into a GitHub branch for an *anonymous* user. Every route either (a) requires the uploader to log in with GitHub (defeats the requirement), or (b) parks the file on the vendor and needs a second hop into the repo anyway — at which point the "second hop" *is* your backend, and it might as well do the upload directly (§5).

## 5. Minimal serverless backend paired with a static front end

Any of these can receive a multipart POST, validate it, and call the GitHub Git Data API. All support outbound HTTPS to `api.github.com` (no egress restrictions that matter here). Differences that matter:

| Platform | Free tier (Dec 2026) | Request body limit | Cold start / notes |
|---|---|---|---|
| **Cloudflare Workers / Pages Functions** | 100,000 req/day; 10 ms CPU/req (paid: 30 s default); 128 MB RAM | 100 MB (Free/Pro plan inbound); 50 subrequests/req | ~0 ms cold starts; generous; native `FormData`/`File` parsing; Turnstile integration native |
| **Netlify Functions** | 125,000 invocations/mo; 100 GB-hrs? (compute included), 10 s timeout (synchronous), 1024 MB | **6 MB** payload (buffered functions) — enough for ~200 KB xlsx, tight for event.xlsx | Easy deploy; GitHub OAuth env vars in UI; but file-size ceiling is the tightest |
| **Vercel Functions (Hobby)** | 1,000,000 invocations/mo; 4 GB-hr? (active CPU billing); Hobby = **non-commercial use only** | **4.5 MB** default (20 MiB opt-in beta, Node runtime, Pro only for big ones); 300 s max duration | Great DX; Hobby terms = non-commercial; commercial league site arguably violates |
| **Deno Deploy** | 1,000,000 req/mo, 1 GB KV, 20 GiB egress, "Today (Dec 2026) it's being sunset — announced shutdown April 2027; existing apps keep running until then." Avoid for new builds | High (no practical body cap documented; streaming) | Avoid — announced sunset (https://deno.com/deploy/pricing/, https://docs.deno.com/deploy/) |
| **AWS Lambda** (+ Function URL or API Gateway) | 1M requests/mo + 400,000 GB-s/mo, always free | 6 MB (synchronous invoke via API GW/Lambda URL; 64 KB for direct? — Function URLs stream, 6 MB cap for buffered payloads) | Most ops overhead (IAM, packaging) for zero benefit at this scale |

Sources: Cloudflare limits — https://developers.cloudflare.com/workers/platform/limits/ ; Pages Functions — https://developers.cloudflare.com/pages/functions/ ; Netlify — https://docs.netlify.com/build/functions/overview/ and https://answers.netlify.com/… (6 MB; 125k/mo, 125k from the June 2025 Free-plan announcement); Vercel — https://vercel.com/docs/functions/limitations and https://vercel.com/docs/plans/hobby ; Deno — https://deno.com/deploy/pricing/ ; Lambda — https://aws.amazon.com/lambda/pricing/.

**Pick: Cloudflare Workers (or Pages Functions if the upload page is also served by Cloudflare).** Reasons: only platform whose free tier has *no* practical constraint for this use case (200 KB file, a few uploads per week), first-class multipart via `request.formData()`, built-in Turnstile verification and `workers-rate-limit` binding, no cold starts that matter, and $0 forever at this volume. If the league already lives on Netlify, Netlify Functions are equally workable (mind the 6 MB body cap).

### The GitHub-side sequence (same on every platform)

1. Validate: file present; extension `.xlsx`; MIME `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` (plus magic bytes `50 4B 03 04` — xlsx is a ZIP); size ≤ configurable cap (e.g. 1 MB; event.xlsx is larger — allow 25 MB for that path); club ID matches `^\d{1,4}\.` and is one of the known club numbers from `data/reference/clubs.csv`; filename normalised to `<clubnumber>.<anything>.xlsx`.
2. Mint a GitHub App **installation access token** (JWT signed with the App's private key → `POST /app/installations/{id}/access_tokens`). Lifetime 1 hour; mint per request or cache ~50 min.
3. `GET /repos/{owner}/{repo}/git/ref/heads/main` → base SHA.
4. `POST /repos/{owner}/{repo}/git/refs` → create `upload/<event>-<club>-<ts>` branch.
5. Put the file: either `PUT /contents/{path}` (fine for ≤ 1 MB with base64; simple, one call creates the commit) or the Git Data route (blob → tree → commit → updated ref) for anything bigger or multi-file. For ~200 KB xlsx, `PUT` is perfectly fine and atomic.
6. `POST /repos/{owner}/{repo}/pulls` → open PR (title `Submission: club 123 – event 2 (2026-27)`, body notes uploader metadata). Requesting review from a league maintainer.
7. **The existing `results.yml` does the rest**: the push to the branch (step 4/5) matches `paths: data/*/*/club-submissions/**`, so it regenerates results and commits them back to the branch; the PR is updated by the workflow. Human reviews and merges; Pages publishes. No new CI needed.
8. (Optional hardening) Also call `POST /repos/{owner}/{repo}/dispatches` (`repository_dispatch`) — unnecessary here because the push trigger is sufficient.

## 6. GitHub App vs fine-grained PAT vs classic PAT

| | GitHub App installation token | Fine-grained PAT | Classic PAT |
|---|---|---|---|
| Owner | The App (org/user) | A personal user account | A personal user account |
| Scope | Selected repos, selected permissions | Selected repos, selected permissions, expiry (or never) | Scopes (broad `repo`); all repos the user can reach |
| Lifetime | **1 hour**, minted on demand; revoke by uninstalling the App | Configurable; GitHub may require periodic renewal; orgs can cap lifetime | Configurable; unused PATs auto-revoked after 1 year (https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token) |
| If leaked | Attacker bounded by App permissions on one repo, and only until token expiry (≤1 h) or App uninstall | Attacker acts as the user for that token's scope+repos until revoked/expiry | Worst case: full `repo` on all the user's repos |
| Audit/attribution | Commits/PRs authored by the App (`app/<name>`) | Commits by the user | Commits by the user |
| Maintenance | Zero rotation (keypair only) | Manual rotation | Manual rotation; discouraged |
| Branch protection note | App can be given bypass or not; prefer **no** bypass — PR must be mergeable normally | n/a | n/a |

**Recommendation: a GitHub App** named e.g. `west-league-submission-bot`, installed on this repo only, permissions: **`Contents: Read & Write`** (to create branch + commit), **`Pull requests: Read & Write`** (to open the PR), `Metadata: Read` (implicit). Nothing else. `workflows: write` is **not** needed (we don't touch `.github/**`). Store the App ID + private key as Worker secrets (`wrangler secret put`). Installation token rate limit: 5,000 req/h (plus scaling) — irrelevant here. Sources: https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/about-authentication-with-a-github-app ; https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-an-installation-access-token-for-a-github-app ; permissions ref https://docs.github.com/en/rest/authentication/permissions-required-for-github-apps .

If a PAT must be used (e.g. quickest spike): fine-grained PAT, single repo, `Contents: write` + `Pull requests: write`, 90-day expiry, calendar reminder to rotate; never classic. A fine-grained PAT **owned by a bot account** is strictly worse than the App (human account dependency, expiry toil, standing credential).

## 7. File size limits (the ones that matter)

| Limit | Value | Source |
|---|---|---|
| Git blob via Contents API (`PUT /contents`) | Practically limited by base64 body; docs: **"1 MB or smaller"** for full read support; **1–100 MB** works with raw/object media types on read. For writes, keep `PUT /contents` to ≲ 1 MB. For bigger files use Git Data API (`POST /git/blobs`) — blob cap **100 MB** | https://docs.github.com/en/rest/repos/contents ; https://docs.github.com/en/rest/git/blobs |
| Browser upload (GitHub web UI) | 25 MiB per file | https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository |
| Git push hard block | **> 100 MiB** blocked outright | https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github |
| Warning threshold | 50 MiB (git warns) | same |
| Pages site / repo recommendation | ≤ 1 GB site; ≤ 1 GB recommended repo size | pages-limits |
| Issue-form `.xlsx` upload | 25 MB | form-schema doc |
| Our actual files | club `.xlsx` typically < 200 KB; `event.xlsx` larger but « 25 MB | repo observation |

**Conclusion:** size is a non-issue; cap the upload endpoint at, say, 5 MB (configurable) — far above reality, far below every ceiling.

## 8. Security for a public, unauthenticated upload endpoint

Layered, cheap controls, in order of value:

1. **Turnstile (Cloudflare, free, no page view CAPTCHA)** — server-verify the token in the Worker. https://developers.cloudflare.com/turnstile/ ("Turnstile is a CAPTCHA alternative … can be embedded into any website"; free per Cloudflare pricing pages). hCaptcha is the equivalent if not on Cloudflare.
2. **Honeypot field** — hidden input; humans never fill it; drop silently if filled. Zero cost, catches dumb bots.
3. **Rate limiting** — per-IP: a handful of submissions per hour is generous (a club uploads once or twice). Cloudflare Workers has native **Rate Limiting** bindings (free tier) or use Workers KV/Durable Objects; or Cloudflare WAF rate-limit rules.
4. **Strict validation server-side** (never trust the browser): extension whitelist `.xlsx`, magic bytes `50 4B 03 04`, size cap, filename regex `^[0-9]{1,4}[._-][A-Za-z0-9._-]+\.xlsx$`, club number checked against `data/reference/clubs.csv` allow-list (served as a Worker KV snapshot or fetched from the repo once and cached), season/event from a server-side allow-list rather than trusting the form.
5. **Content safety**: `.xlsx` is a ZIP of XML — it cannot execute on GitHub Pages (served as download, never rendered by the site), and the CI pipeline only feeds it into the results processor under human PR review. Optional belt-and-braces: ClamAV scan (self-hosted or via e.g. `clamdscan` in the Worker is not possible — do it as a CI step on the branch, or VirusTotal API: free public tier 500 requests/day, 4/min — https://docs.virustotal.com/reference/public-vs-premium-api — but for 5 files a week this is overkill; extension + magic-byte + human PR review is proportionate).
6. **Scope containment**: App has **no** `workflows` permission → a crafted upload cannot alter CI. PRs require a human merge. `results.yml` paths-trigger only fires on the submission path.
7. **Privacy**: submissions are public anyway (repo is public); tell clubs that. Don't log file contents; log metadata (club id, size, timestamp, IP hash) only.
8. **Auth for the destructive/secondary action** stays with humans: nobody merges the upload PR automatically.

Realistic abuse scenarios and answers: spam uploads → Turnstile + rate limit + reject-invalid club numbers; oversized/zip-bomb → size cap + no server-side unzipping; malicious filename path traversal → strict filename regex (never use the client filename verbatim for the path; construct `{club}-{ts}.xlsx`); credential theft → no credentials in the browser, ever; repo vandalism → App scoped to one repo, contents+PR only, human merge required.

## 9. Reference architecture

### Option A — recommended: single Cloudflare Worker ("headless"/minimal)

```
club volunteer's browser
  │  https://westleague.org.uk/upload  (static page on GitHub Pages / CF Pages / westleague.org.uk)
  │  multipart POST (turnstile token + season/event + club dropdown + file)
  ▼
Cloudflare Worker  (one file, ~200 lines, at e.g. upload.westleague.org.uk or *.workers.dev)
  │  1. verify Turnstile token
  │  2. validate: size ≤ cap, magic bytes, club id in allow-list, event in allow-list
  │  3. JWT(App ID, private key) → installation token (cached ~50 min)
  │  4. GET ref heads/main → POST /git/refs  (branch upload/2026-27-e2-c123-<ts>)
  │  5. PUT /contents/data/2026-27/2/club-submissions/123.<orig>.xlsx  (branch)
  │  6. POST /pulls  → PR opened (title: "Submission: club 123 – event 2")
  ▼
GitHub repo (branch push)
  └─ existing .github/workflows/results.yml fires (paths filter) → regenerates results,
     commits back to branch, updates the same PR
  ▼
Maintainer reviews PR diff (results + data) → merge → Pages publishes updated site
```

Components to build/configure: 1 Worker (~$0), 1 GitHub App (free), Turnstile site key pair (free), the static page (small addition to the existing Pages site or a standalone one). Secrets: App private key + Turnstile secret in Worker env. OAuth/user accounts: none.

Failure modes and handling: GitHub API down → return "try later, your file was not received" (optionally email/queue via Email Workers); duplicate upload → PR either updates branch (same club+event → push to existing branch, PR auto-updates) or creates a second PR (human picks); invalid file → 422 with a human-readable message.

### Option B — GitHub issue form (zero infrastructure, fallback)
If the club ever creates GitHub accounts: an issue form with `upload:` field (`.xlsx`, required), label `submission`, a workflow on `issues: opened` that: extracts `user-attachments` URL from the body, downloads it (unauthenticated fetch works for public repos, undocumented), validates, commits to a branch, opens PR. No servers, no secrets beyond `GITHUB_TOKEN`. Costs: volunteer GitHub accounts; reliance on undocumented attachment behaviour; attachment files count against the uploader's account, not the repo; no Turnstile (GitHub's own abuse controls apply — rate limits for new accounts). Keep as a documented fallback, not the primary.

### Option C — hosted form backend (Formspree/Netlify Forms)
Fastest to stand up if Turnstile+Worker is too much: point a Netlify/Formspree form at e-mail/dashboard, and have a scheduled GitHub Action (or a "fetch new submissions" button in `workflow_dispatch`) pull new submissions via the vendor API and open PRs. Vendor lock-in + a moving part that holds club data outside GitHub; 50–100 submissions/mo cap on free tiers. Only sensible if someone strongly prefers zero new code — **not recommended**; the Worker is less machinery than the bridge.

### Option D — Decap/Sveltia CMS
Requires per-club GitHub accounts + OAuth app hosting (Decap) or a Tina/Netlify identity service. Rejected (see §4).

## 10. Existing open-source projects to fork?

There is **no mature, purpose-built OSS project** for "static page → serverless → commit arbitrary file to a repo branch → open PR". What exists:

- **Decap/Sveltia CMS** — the pattern (browser → OAuth → GitHub API → commit) but wrong UX and auth model for anonymous uploads. Their OAuth client implementations (e.g. `netlify-cms-oauth-provider`, `decap-cms-github-backend`, many listed at https://decapcms.org/docs/external-oauth-clients/) are useful references for the JWT→installation-token exchange and the commit-creation calls.
- **Formspree/Netlify Forms + Zapier/Make** — hosted, not forkable.
- **GitHub's own `gh` CLI / actions** — the results workflow already shows the repo's preferred automation style; the Worker is ~the same logic in JS.
- Assorted blog-post snippets ("upload to GitHub from a static form via Cloudflare Worker") exist but nothing packaged, licensed clearly, and maintained; rolling ~200 lines is lower-risk than adopting an unmaintained snippet.
- Closest adjacent art: Staticman (dead), `github-file-upload` gists (unvetted), Netlify "snippets" (vendor docs, good reference for multipart handling).

**Net: build the small Worker; borrow the auth/commit sequence from Decap's backend implementations as reference.**

## 11. Couldn't fully verify / open questions

- Whether `user-attachments` URLs remain anonymously fetchable long-term (they are today for public repos, via short-lived signed redirect targets; undocumented, could change). Option B relies on this.
- Netlify free-tier exact current numbers (125k invocations/mo, 100 GB bandwidth, ~10 MB upload cap per the June 2025 "Free plan" announcement and community answers) — confirm at signup; Netlify has revised plans twice recently.
- Deno Deploy free tier — moot; sunset announced April 2027.
- Turnstile's free-tier terms ("free, always" per Cloudflare marketing) — fine at this volume.
- Whether Pages (this repo's Pages site) is the right host for the upload page vs. westleague.org.uk — editorial decision, both work; westleague.org.uk (WordPress) can iframe or link to it, or the page can live on `upload.westleague.org.uk` (CNAME to the Worker/Pages).
- The `.github/workflows/results.yml` push trigger covers `data/<s>/<e>/club-submissions/**` — confirmed in repo; the Worker's branch push will trigger it. (Verified in-repo, not via docs.)
- Exact current free-tier numbers change frequently; figures here are as of Dec 2026 and all comfortably exceed this league's needs (≈10–60 uploads/season).

## Sources (primary, all retrieved Dec 2026)

- GitHub Pages: what-is · limits — docs.github.com/en/pages/getting-started-with-github-pages/what-is-github-pages ; …/github-pages-limits
- Contents API (1–100 MB media types; >100 MB unsupported): docs.github.com/en/rest/repos/contents
- Git Data / blobs (100 MB): docs.github.com/en/rest/git/blobs
- Large files (50 MiB warn, 100 MiB block): docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github
- Issue forms `upload` field (.xlsx 25 MB): docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-githubs-form-schema ; attachments unsupported by API: github.com/cli/cli#9046 ; anonymous fetch workarounds: github.com/cli/cli/issues/9046 (comments), pixelvault.dev/blog/private-user-images-githubusercontent-broken, orgs/community/discussions/162417
- repository_dispatch auth: docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event ; rate limits (unauth 60/h; GITHUB_TOKEN 1k/h; per-App installation scaling): docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api
- GitHub Apps auth + 1-h installation tokens: docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/about-authentication-with-a-github-app ; …/generating-an-installation-access-token-for-a-github-app ; permissions: docs.github.com/en/apps/creating-github-apps/registering-a-github-app/choosing-permissions-for-a-github-app ; fine-grained PATs (expiry, 50-token cap, public-repo limits): docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token
- Cloudflare Workers limits (100k req/day free, 10 ms CPU, 100 MB inbound on Free): developers.cloudflare.com/workers/platform/limits/ ; Pages Functions: developers.cloudflare.com/pages/functions/ ; Turnstile: developers.cloudflare.com/turnstile/ (+ pricing page)
- Vercel Hobby (4.5 MB body, non-commercial): vercel.com/docs/functions/limitations ; vercel.com/docs/plans/hobby
- Netlify Functions (6 MB payload; 125k/mo free): docs.netlify.com/build/functions/overview/ ; answers.netlify.com (free-form submission counts)
- Deno Deploy limits + sunset Apr 2027: deno.com/deploy/pricing/ ; docs.deno.com/deploy/pricing_and_limits/
- AWS Lambda free tier (1M req, 400k GB-s): aws.amazon.com/lambda/pricing/
- Decap CMS: decapcms.org/docs/intro/ , /docs/external-oauth-clients/ ; Sveltia: github.com/sveltia/sveltia-cms ; TinaCMS: tina.io ; Staticman: github.com/eduardoboucas/staticman (unmaintained)
- Formspree plans (free: 50/mo, no file uploads): formspree.io/plans ; Netlify Forms (100 submissions/mo, ~10 MB uploads): answers.netlify.com/t/file-upload-limits-on-forms/136798
- VirusTotal public API (500/day, 4/min): docs.virustotal.com/reference/public-vs-premium-api
