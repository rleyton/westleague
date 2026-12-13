# Repository settings on GitHub

Operational record of changes made to this repository's GitHub settings —
what changed, when, and why — so the configuration is reviewable in git and
does not live only in someone's memory or GitHub's UI. Updated whenever the
settings change; each entry links back to the PR that documents it.

Scope: repository-level settings (branch/ruleset protection, collaborators,
ruleset bypasses). Not covered: workflow files (see `.github/workflows/`),
Pages, or account-level settings.

## 2026-12-13 — `main` protected: reviewed, green PRs; volunteers limited to `data/**`

Context: the league wants volunteers to help process events by opening PRs
from the browser, while `main` stays owner-gated. Before this change,
`main`'s classic branch protection was close to a no-op: PRs were required
but **zero approvals** were needed, **force-pushes were allowed**, no status
checks were required, and administrators were exempt.

### What changed

1. **Deleted the legacy classic branch protection** on `main` (state:
   0 required approvals, force-pushes allowed, admins exempt, no required
   checks; deletions already blocked). It was superseded and is not
   recoverable as such — the replacements below are strictly stronger
   except as noted under "Known gaps".
2. **Created and then updated a repository ruleset** (branch target,
   `refs/heads/main`, `active`), id **29414759**, name
   `Protect main: approved, green PRs; volunteers limited to data/ via CODEOWNERS; owner bypass`:
   - `deletion` — `main` cannot be deleted.
   - `non_fast_forward` — force-pushes rejected.
   - `pull_request` — PRs must get **1 approving review** from a **code
     owner of a changed path**; stale approvals dismissed on new pushes;
     allowed merge methods: merge, squash, rebase. No direct pushes to
     `main` are possible for anyone without bypass.
   - `required_status_checks` — `test (3.14)` and `test-quality` must pass on
     an up-to-date branch (`strict`: branches must be current with `main`).
     Note the `test` job runs a matrix with a single entry (3.14), so the
     check context is `test (3.14)`, not `test` — the ruleset must name the
     check exactly as it appears on the commit, or the PR waits forever on
     a check that never reports. If the workflow's matrix changes, update
     this ruleset in the same commit.
   - **No `update` rule.** See below for why.
   - **Bypass actor:** the repository owner (`rleyton`, actor id 1183186),
     `always`. The owner can push to and force-push `main` and merge without
     review — this is deliberate and matches the owner-exemption agreed at
     the time. Nobody else, including volunteers and automation, can do any
     of these.
3. **`.github/CODEOWNERS` added** (in PR [#95](https://github.com/rleyton/westleague/pull/95)):
   - `*  @rleyton` — the maintainer owns everything by default.
   - `/data/  @rleyton` — with a commented template for adding volunteer
     reviewers (`@rleyton @volunteer …`). Volunteers listed there may
     approve and merge **data-only** PRs; everything else still requires the
     maintainer.
4. **Documentation** updated in the same PR: `docs/DEVELOPMENT.md`
   ("How `main` is protected"), `AGENTS.md`, `docs/USING-AI-TOOLING.md`,
   `docs/PROCESSING-FROM-BROWSER.md`, `docs/PROCESSING-A-NEW-EVENT.md`,
   `CHANGELOG.md`.

### Deliberate design choices, and why

- **Approval-based, not path-based, blocking for non-data paths.** The
  intended design was a hard "volunteers can never touch anything outside
  `data/**`" rule. GitHub only offers path restrictions on **push rulesets**,
  which are available **only for GitHub Team/Enterprise organisations** on
  private or internal repositories — not for a public personal repository
  like this one (the API rejects `file_path_restriction` on a branch ruleset
  with HTTP 422, and push rulesets are unavailable). The working substitute:
  require a code owner's approval, with the owner as code owner of
  everything except `data/**`. A volunteer can *attempt* a branch containing
  code changes, but it cannot reach `main` without the owner's approval.
  This is approval-based enforcement, not a technical block — see "Known
  gaps".
- **The `update` rule was removed** after first creating the ruleset with it
  (owner-only pushes/merges). With `pull_request` + code-owner review and
  required checks, all changes still arrive via reviewed, green PRs; removing
  `update` lets a listed volunteer *merge* a data-only PR without the owner
  present, which was the requested behaviour (option B). Direct pushes remain
  impossible for everyone except the owner because of the `pull_request`
  rule.
- **Owner is the only bypass actor.** No apps, bots or shared accounts hold
  bypass. The results automation (`results.yml`) needs none — it pushes to
  `results-automated/*` branches, never to `main`.
- **`data/adjustments/` is treated as ordinary `data/**`** for now. If/when
  volunteers exist, consider a dedicated owner line for
  `data/adjustments/**` (they rewrite published numbers) with the maintainer
  as sole approver.

### Current effective state (2026-12-13)

| Rule | Effect | Who can act |
| --- | --- | --- |
| PR required (via ruleset) | no direct pushes to `main` | owner (bypass) |
| 1 approving review, code owner | unapproved PRs cannot merge | author + a code owner of the changed paths |
| Stale reviews dismissed | new pushes re-request review | — |
| `test (3.14)`, `test-quality` required, strict | red PRs cannot merge; branch must be current with `main` | CI |
| Deletion / force-push blocked | `main` cannot be deleted or rewritten | owner (bypass) |
| `CODEOWNERS` | review routing: owner owns all; `data/**` shares once volunteers are added | — |

Inspect with:

```bash
gh api repos/rleyton/westleague/rulesets                # list
gh api repos/rleyton/westleague/rulesets/29414759       # full ruleset
gh api repos/rleyton/westleague/branches/main/protection # → 404 (by design: replaced by the ruleset)
```

### Known gaps / limitations

- No technical path restriction for non-`data/**` content (impossible on this
  plan; would require a private repo + GitHub Team, or an org). Approval
  gating is the mitigation.
- Forks can open PRs; nothing stops that (public repo). They still cannot
  merge without this repository's approvals.
- Required-approving is per branch, not per path: "different numbers of
  approvals per area" is not possible; the split is expressed through
  `CODEOWNERS` membership instead.
- Rules apply to everyone except the owner — if you want a second
  maintainer with merge rights, add them to CODEOWNERS and grant Write;
  do **not** give everyone bypass.

### Onboarding / offboarding a volunteer

1. They create a GitHub account and tell you their handle.
2. Settings → Collaborators → add with **Write**.
3. Add them to the `/data/` line in `.github/CODEOWNERS`.
4. They follow `docs/PROCESSING-FROM-BROWSER.md`.
5. Offboard in reverse (remove collaborator; remove from CODEOWNERS).

### Same-day amendment — required-check contexts corrected

First ruleset revision required the `test` context, but the `test` job runs
as a matrix (a single `3.14` entry), so GitHub reports the check as
`test (3.14)`. Pull requests therefore showed a permanently pending
"Expected — Waiting for status to be reported". The ruleset now requires
`test (3.14)` and `test-quality`. Lesson recorded above: required-check
contexts must match the reported check name exactly, including any matrix
suffix.
