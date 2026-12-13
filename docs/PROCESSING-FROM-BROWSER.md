# Processing an event from your browser

A no-install walkthrough for volunteers who want to help process an event's
results but don't have — or don't want — a development setup (no git, no
Python, no terminal). Everything happens on [github.com](https://github.com)
in your usual browser.

This page assumes you can use a browser and can save files to a computer or
phone. It assumes you have **not** already got a GitHub account — step 0
covers creating one — and walks through everything else from there. It also
assumes the club workbooks for the event have reached you somehow (see
[Before you start](#before-you-start)). If anything below is unclear or
fails, stop and ask the maintainer — a pull request left alone hurts nobody.

## Before you start

0. **A GitHub account.** If you don't have one, [create a GitHub account](https://github.com/signup)
   — it's free, takes a few minutes, and you only need an email address.
   Pick a username; it's public. Verify your email when GitHub sends the
   link, and enable two-factor authentication if GitHub asks (it will ask
   sooner or later for anyone contributing to a public repository). Then tell
   the maintainer your username so they can [add you to the repository](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/access-permissions-and-repository-security/managing-access-to-your-repository)
   with **Write** access. Nothing in this guide works without that — and
   nothing here gives you any rights you didn't explicitly ask for. (If you'd
   rather not create an account at all, say so: the maintainer can do every
   step in this guide for you, given the workbooks.)
1. **Workbook files in hand.** Clubs submit their spreadsheets through the
   league's website form; getting them from the server to your laptop is a
   server-side job (`make fetch`, or the maintainer downloading them for
   you). If you don't already have them, ask the maintainer to send them —
   you cannot pull them from the website yourself with only browser access.
2. **The event workbook** (`event.xlsx`, the official times and places) also
   reaches you this way — or via the password-protected timing-file page.
   Keep it in the same folder.
3. **Season and event number.** This documentation uses 2026-27 event 2
   (Calderglen Park) as the example. The season folder is `2026-27`; the
   event number is the second path segment: `data/2026-27/2/`.
4. **Club numbers.** The pipeline tells clubs apart by the number at the
   start of each file name. The full list is
   [data/reference/clubs.csv](../data/reference/clubs.csv) — GitHub renders
   CSVs as tables. Rename every file to `<club-number>.<anything>.xlsx`
   (e.g. `3.brr.xlsx`) before uploading; clubs upload whatever they like,
   so renaming is expected.
5. **What you don't need:** git, Python, a terminal, `.env` files, or any
   software beyond a browser.

> **How this was verified.** The automated half of this guide (the push →
> regeneration → PR flow) was dry-run against the live repository on
> 13 December 2026: a throwaway branch pushed from the command line triggered
> the real `Generate results` workflow, which regenerated event 1's outputs,
> passed the determinism gate, ran the test suite, and opened a pull request
> automatically (PR #94, closed without merging). The browser steps follow
> GitHub's documented upload flow. Labels on GitHub's buttons may drift over
> time; the order of operations will not.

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
   - If the folder doesn't exist yet (new event), create a placeholder file
     there first — click **Add file → Create new file**, name the file
     `README.md`, paste one line such as "Placeholder so the folder exists",
     and commit it directly to `main`. Non-spreadsheet files are ignored by
     the results pipeline, so the placeholder is harmless (the maintainer can
     delete it later). If you'd rather not create a commit to `main`, ask the
     maintainer to create the folder first.
3. Click **Add file → Upload files**.
4. Drag every workbook (`event.xlsx` and the club files) into the upload
   area — up to 100 files, 25 MB each — and wait for every file to finish.
5. At the bottom, **do not** choose "Commit directly to the `main` branch".
   Choose **"Create a new branch for this commit and start a pull request"**
   and name the branch after the event, e.g. `event/2026-27-event-2-initial`
   (see the [branch naming rules](PROCESSING-A-NEW-EVENT.md#branch-naming)).
6. Click **Propose changes** / **Create pull request**. You land on a pull
   request form:
   - Set the title to something like
     `Submissions: 2026-27 event 2 — Calderglen Park`.
   - Leave the description short: event name/date, where the workbooks came
     from, anything odd you noticed.
   - Click **Create pull request**.
   - If you close that form without submitting: **that's fine.** The files
     are on the branch either way, and the automated workflow opens the PR
     for you within a few minutes. Never open a second PR for the same
     branch — check the pull-requests list first if unsure.

Branch naming recap: `event/<season>-event-<n>-initial` for the first upload,
`event/<season>-event-<n>-update` after the PR has merged (then `-update-2`,
`-update-3`, …). Documentation-only changes use `docs/<slug>`.

## 2. Let the automation run

Within a minute or two the **Generate results** workflow starts (see the
**Actions** tab, or the checks box on your PR). It:

1. reads the new/changed files,
2. regenerates every result artefact (CSV, markdown, HTML, PDF) and the
   README event block,
3. commits the results onto your branch, and
4. opens or updates the pull request.

Typical runtime is a few minutes. When it finishes:

- **If you opened the PR in step 1**, the workflow comments on it with the
  attendance figure, per-race CSV links and the missing-clubs count.
- **If you didn't**, the workflow opens the PR itself.
- **The branch will contain one or more new automated commits** — the README
  "Processed … received by" stamp and regenerated PDFs. This is expected;
  never revert them.

The PR body always includes: links to the race CSVs (GitHub renders them as
tables), a link to `missingTeamSubmissions.csv` (clubs we are still waiting
for), and the attendance figure. That comment/body is the verification
record for the run — the automation does not merge on its own.

## 3. Review the results like a volunteer

Open every race link in the PR. For each one, sanity-check that:

- the clubs you know were there actually appear, with plausible times and
  positions;
- **attendance** in the PR body matches the race-day headcount;
- `missingTeamSubmissions.csv` is not silently bigger than expected — every
  row is a club to chase.

You are not checking for style; you are the second pair of eyes. Anything
odd → leave a comment on the PR (or message the maintainer). Do **not** hand-edit
any file to nudge the numbers — the files are regenerated from source data.

## 4. Chase the missing clubs

For each club in `missingTeamSubmissions.csv`: contact them (the maintainer
usually holds the contact details — ask for them, don't hunt through
email yourself), agree a deadline, and when the workbook arrives:

1. Rename it `<club-number>.<anything>.xlsx`.
2. Go to the event folder, **Add file → Upload files**, drop it in.
3. This time choose **"Commit directly to the `event/<season>-event-<n>-initial`
   branch"** in the commit box — not a new branch, not `main`.
4. CI re-runs automatically; the PR updates; the missing list shrinks.

Repeat until every club is in (or formally excused — say so in the PR).

## 5. Correcting something after the fact

- **Late club workbook** (event PR still open): upload to the same
  `-initial` branch as above.
- **Late club workbook** (event PR already merged): start a new branch and
  PR — `event/<season>-event-<n>-update` — with the new file only; the
  workflow handles the rest. Next round of fixes: `-update-2`, and so on.
- **Wrong time/place in an already-processed result** (a data fix, not a
  missing club): that is an *Adjustment*, not a new workbook. Adjustments
  live in `data/adjustments/<season>/<event>/` as CSV files — see
  [data/adjustments/README.md](../data/adjustments/README.md) for the format.
  Add the file on the same branch strategy as above and ping the maintainer;
  adjustments are the maintainer's call, because they rewrite "official"
  numbers.
- **Club sent a replacement workbook**: upload it; if the filename differs
  from the old one, ask the maintainer to delete the stale file — two files
  from the same club will confuse the merger.

## 6. Handing over

When the PR shows every club in (or accounted for), tell the maintainer
in the league's usual channel (email/WhatsApp/whatever). **They** review and
merge; merging publishes the results to
[results.westleague.org.uk](https://results.westleague.org.uk/) within a
minute or two. Merging publishes the results to
[results.westleague.org.uk](https://results.westleague.org.uk/). By default,
leave the merge click to the maintainer. If you've been added to the
`data/` line in `CODEOWNERS` as a volunteer reviewer, GitHub will let you
merge a data-only PR once the maintainer (or another listed volunteer) has
approved it and CI is green — agree beforehand who merges.

## Traps

- **Never commit files to `main` directly** — GitHub will offer it; don't.
- **Never upload personal data beyond the workbook** (no email addresses,
  phone numbers, notes about athletes). Workbooks stay club-number + name.
- **`.xlsx` only.** `.ods`, `.numbers` or macro-enabled files are skipped by
  the pipeline; ask the club to export `.xlsx`.
- **Don't "fix" `results/…` or generated CSV/HTML by hand.** They are
  generated artefacts; your edit would be overwritten on the next run and
  pollutes history. Fix the source (workbook / adjustments) instead.
- **Don't invent details** about an event that hasn't happened — CI will
  happily generate fictional results for anything committed to a branch.
- One branch, one PR: if a PR already exists for your branch, never open a
  second — comment on it instead.
- If CI goes red (a red ✗ on the run), don't retry repeatedly; copy the run
  URL to the maintainer. The usual cause is a corrupt or misnamed workbook.

## If you'd rather not do this yourself

Totally fine — the maintainer can do everything above. The browser route
exists so the work isn't a bottleneck, not to press-gang volunteers into it.

## Related reading

- [Processing an event](PROCESSING-A-NEW-EVENT.md) — the maintainer's
  end-to-end guide (what happens to your upload, step by step)
- [Results explained](RESULTS-EXPLAINED.md) — what the published pages and
  points mean
- [AGENTS.md](../AGENTS.md) and [DEVELOPMENT.md](DEVELOPMENT.md) — for
  anyone working on the code itself
