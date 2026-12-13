# Processing an event from your browser

This page is for volunteers who want to process an event's results but have
no development setup. No git, no Python, no terminal. Everything happens in
a browser on [github.com](https://github.com).

This page assumes you can use a browser and can save files to a computer or
phone. It assumes you have **not** already got a GitHub account. Step 0
covers creating one. It also assumes you already have the club workbooks
(see [Before you start](#before-you-start)). If anything below is
unclear or fails, stop and ask the maintainer. A pull request left alone
hurts nobody.

## Before you start

0. **A GitHub account.** If you don't have one, [create a GitHub account](https://github.com/signup).
   It is free. You only need an email address. Pick a username. It is
   public. Check your email when GitHub sends the link. Enable two-factor
   authentication if GitHub asks. GitHub asks anyone who contributes to a
   public repository, sooner or later. Tell the maintainer your username so
   they can [add you to the repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/access-permissions-and-repository-security/managing-access-to-your-repository)
   with **Write** access. Nothing in this guide works without that. If you
   would rather not create an account at all, say so. The maintainer can do
   every step here for you, given the workbooks.
1. **Workbook files in hand.** Clubs submit their spreadsheets through the
   league's website form. Moving the files from the server to your laptop is
   a server-side job. The maintainer does it with `make fetch`, or downloads
   them by hand. If you do not have the files yet, ask the maintainer to
   send them. If you have WordPress admin access, you can download them
   yourself: sign in to `wp-admin` and open the results uploader's
   **Uploaded Files** page. Without that access you cannot reach the files,
   so ask the maintainer.
2. **The event workbook** (`event.xlsx`). It holds the official times and
   places. It reaches you one of three ways: the same way as the club
   workbooks, the password-protected timing-file page, or an email
   attachment from the transcriber. All three are normal routes. Use
   whichever you get. Keep the file in the same folder as the club files.
3. **Season and event number.** This documentation uses 2026-27 event 2
   (Calderglen Park) as the example. The season folder is `2026-27`.
   The event number is the second path segment: `data/2026-27/2/`.
4. **Club numbers.** The pipeline tells clubs apart by the number at the
   start of each file name. The full list is
   [data/reference/clubs.csv](../data/reference/clubs.csv). GitHub renders
   CSVs as tables. Rename every file to `<club-number>.<anything>.xlsx`
   before uploading (for example `3.brr.xlsx`). Clubs upload whatever they
   like, so expect to rename every file yourself.
5. **What you don't need:** git, Python, a terminal, `.env` files, or any
   software beyond a browser.

> **How we checked this.** We dry-ran the automated half of this guide
> against the live repository on 13 December 2026. We pushed a throwaway
> branch from the command line. It triggered the real `Generate results`
> workflow, which regenerated event 1's outputs. It passed the determinism
> gate, ran the test suite, and opened a pull request (PR #94, closed
> without merging). The browser steps follow GitHub's documented upload
> flow. Button labels may drift over time. The order of operations
> will not.

## The shape of the job

```text
clubs emailed/uploaded their workbooks
        │  (the maintainer collects these)
        ▼
you upload them to a new branch on GitHub      ← every step on this page
        │
        ▼
CI regenerates the results and opens a PR      ← automatic
        │
        ▼
you check the results and chase missing clubs  ← checklist below
        │
        ▼
the maintainer reviews and merges              ← publishes the results
```

## 1. Create the branch with the files on it

1. Open <https://github.com/rleyton/westleague> and sign in.
2. Go to the folder `data/<season>/<event>/club-submissions/` for your event
   (e.g. `data/2026-27/2/club-submissions/`). On GitHub, click through:
   **Code → `data` → `2026-27` → `2` → `club-submissions`**.
   - If the folder does not exist yet (a new event), create a placeholder
     file there first. Click **Add file → Create new file**. Name the file
     `README.md` and paste one line such as "Placeholder so the folder
     exists". Commit it to `main`. The results pipeline ignores
     non-spreadsheet files, so the placeholder is harmless. The maintainer
     can delete it later. If you would rather not commit to `main`, ask the
     maintainer to create the folder first.
3. Click **Add file → Upload files**.
4. Drag every workbook (`event.xlsx` and the club files) into the upload
   area. Up to 100 files, 25 MB per file. Wait for every file to finish.
5. At the bottom, **do not** choose "Commit directly to the `main` branch".
   Choose **"Create a new branch for this commit and start a pull request"**.
   Name the branch after the event, e.g. `event/2026-27-event-2-initial`
   (see the [branch naming rules](PROCESSING-A-NEW-EVENT.md#branch-naming)).
6. Click **Propose changes** / **Create pull request**. You land on a pull
   request form:
   - Set the title to something like
     `Submissions: 2026-27 event 2 — Calderglen Park`.
   - Leave the description short. Give the event name and date, where the
     workbooks came from, and anything odd you noticed.
   - Click **Create pull request**.
   - If you close that form without submitting: **that is fine.** The files
     are on the branch either way. The automated workflow opens the PR for
     you within a few minutes. Never open a second PR for the same branch.
     If you are unsure, look at the pull-requests list first.

Branch naming recap: `event/<season>-event-<n>-initial` for the first
upload. Use `event/<season>-event-<n>-update` after the PR has merged
(then `-update-2`, `-update-3`, …). Documentation-only changes use
`docs/<slug>`.

## 2. Let the automation run

Within a minute or two the **Generate results** workflow starts. Watch the
**Actions** tab, or the CI status on your PR. The workflow:

1. reads the new and changed files,
2. regenerates every result artefact (CSV, markdown, HTML, PDF) and the
   README event block,
3. commits the results onto your branch, then
4. opens the pull request, or updates the one already open for the branch.

A typical run takes a few minutes. When it finishes:

- **If you opened the PR in step 1**, the workflow comments on it with the
  attendance figure, per-race CSV links and the missing-clubs count.
- **If you did not**, the workflow opens the PR itself.
- **The branch will contain one or more automated commits** with the README
  "Processed … received by" stamp and regenerated PDFs. This is normal.
  Never revert them.

The PR body always includes links to the race CSVs, which GitHub renders as
tables. It also links `missingTeamSubmissions.csv` (clubs we are still
waiting for), and it shows the attendance figure. That comment is the record
of what ran. The automation never merges the PR.

## 3. Review the results like a volunteer

Open every race link in the PR. For each one, check that:

- the clubs you know were there appear, with plausible times and positions
- the **attendance** figure in the PR body matches the race-day headcount
- `missingTeamSubmissions.csv` is not silently bigger than expected. Every
  extra row is a club to chase.

You are not checking for style. You are the second pair of eyes. Anything
odd: leave a comment on the PR (or message the maintainer). Do **not** edit
any file by hand to nudge the numbers. The pipeline regenerates the files
from source data.

## 4. Chase the missing clubs

For each club in `missingTeamSubmissions.csv`, contact them. The maintainer
usually holds the contact details. Ask for them. Do not go hunting through
email yourself. Agree a deadline. When the workbook arrives:

1. Rename it `<club-number>.<anything>.xlsx`.
2. Go to the event folder.
3. Click **Add file → Upload files** and drop the file in.
4. This time choose **"Commit directly to the
   `event/<season>-event-<n>-initial` branch"** in the commit box. Not a new
   branch, and not `main`.
5. CI re-runs automatically. The PR updates. The missing list shrinks.

Repeat until every club is in, or formally excused. Say so in the PR.

## 5. Fixing something after the fact

- **Late club workbook** (event PR still open): upload to the same
  `-initial` branch as above.
- **Late club workbook** (event PR already merged): cut a new branch and
  PR. Use `event/<season>-event-<n>-update` with the new file only. The
  workflow does the rest. The next round of fixes uses `-update-2`, and so
  on.
- **Wrong time or place in an already-processed result** (a data fix, not a
  not a missing club): that is an *Adjustment*, not a new workbook. Adjustments
  live in `data/adjustments/<season>/<event>/` as CSV files. See
  [data/adjustments/README.md](../data/adjustments/README.md) for the format.
  Add the file on the same branch strategy as above, then contact the
  maintainer. Adjustments are the maintainer's call, because they rewrite
  official numbers.
- **Club sent a replacement workbook**: upload it. If the filename differs
  from the old one, ask the maintainer to delete the stale file. Two files
  from one club will confuse the merger.

## 6. Handing over

When the PR shows every club in (or accounted for), tell the maintainer in
the league's usual channel (email or WhatsApp). They review and merge the
PR. Merging publishes the results at
[results.westleague.org.uk](https://results.westleague.org.uk/) within a
minute or two. By default, leave the merge to the maintainer. If the
maintainer adds you to the `data/` line in `CODEOWNERS` as a volunteer
reviewer, GitHub lets you merge a data-only PR. The approval must come from
the maintainer or another listed volunteer, and CI must be green. Agree who
merges before merging.

## Traps

- **Never commit files to `main`.** GitHub offers the option. Do not use it.
- **Never upload personal data beyond the workbook** (no email addresses,
  phone numbers, or notes about athletes). Workbooks stay club-number and
  name.
- **`.xlsx` only.** The pipeline skips `.ods`, `.numbers` and macro-enabled
  files. Ask the club to export `.xlsx`.
- **Do not "fix" `results/…` or generated CSV or HTML by hand.** The
  pipeline generates these files. Your edit is overwritten on the next run
  and pollutes the history. Fix the source instead (workbook or adjustments).
- **Do not invent details about an event that has not happened.** CI
  generates fictional results just as happily.
- **One branch, one PR.** If a PR already exists for your branch, never open
  a second one. Comment on the existing PR instead.
- **If CI goes red** (a red ✗ on the run), do not retry repeatedly. Copy the
  run URL and send it to the maintainer. The usual cause is a corrupt or
  misnamed workbook.

## If you'd rather not do this yourself

That is fine. The maintainer can do everything above. The browser route
exists so the work is not a bottleneck, not to pressure volunteers.

## Related reading

- [Processing an event](PROCESSING-A-NEW-EVENT.md) — the maintainer's
  end-to-end guide (what happens to your upload, step by step)
- [Results explained](RESULTS-EXPLAINED.md) — what the published pages and
  points mean
- [AGENTS.md](../AGENTS.md) and [DEVELOPMENT.md](DEVELOPMENT.md) — for
  anyone working on the code itself
