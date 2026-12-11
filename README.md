# Results

## Submission of results

- Team managers/club captains, please see the [league website for details on submitting results](https://westleague.org.uk/results/submission/)
  - Note that this is event/weather/volunteer dependent. Please follow social media/news for cancellation notes.

## Provisional results

### 2026-27

#### Event #1

* [Event #1, Brediland Park, Foxbar, Paisley](https://results.westleague.org.uk/results/provisional/2026-27/1/html/): Saturday, 31st October 2026
  * Processed all team submissions that have been received by: **10pm, 3rd November**
    * U12 Boys results issue fixed.
    * U16 place recording transcription issue fixed.
    * Seniors P80 fixed (43->42)
  * [See list of teams missing](./results/provisional/2026-27/1/missingTeamSubmissions.csv) as of that time
  * Hosted by [Kilbarchan AAC](https://kilbarchanaac.org.uk/)
  * [Attendance: 358](./results/provisional/2026-27/1/meta.json)
  * [Thanks to the volunteers](./results/provisional/2026-27/1/html/volunteers.html)
  * Data variations: [CSV](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/1), [markdown](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/1/markdown/)

#### Event #2

* [Event #2, Calderglen Park, East Kilbride](https://results.westleague.org.uk/results/provisional/2026-27/2/html/): Saturday, 31st October 2026
  * Processed all team submissions that have been received by: **1pm, 11th December**
  * [See list of teams missing](./results/provisional/2026-27/2/missingTeamSubmissions.csv) as of that time
  * Hosted by Calderglen Harriers
  * [Attendance: 358](./results/provisional/2026-27/2/meta.json)
  * [Thanks to the volunteers](./results/provisional/2026-27/2/html/volunteers.html)
  * Data variations: [CSV](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/2), [markdown](https://github.com/rleyton/westleague/tree/main/results/provisional/2026-27/2/markdown/)

#### Event #3 (Future event)

* See the [westleague.org.uk events page](https://westleague.org.uk/events/) (no dedicated page for Event #3 yet)
* Provisionally 13th February 2027, Alexandra Park, Glasgow: Westerlands CCC

### Processing notes

- Results typically processed on the **SUNDAY** following the event
- Until all team submissions received, **team positions/points will change**
- Please direct queries/issues to contact@westleague.org.uk

## Previous seasons

- [See previous seasons results here](./PREVIOUS_SEASONS.md)

# Results explainer

- Filenames are of the form `RACE`.`AGECAT`.`GENDER`.`TYPE`.results.`FILETYPE`
- Where:
  - `RACE` is the race name 'on the day', eg. `U12_Boys`, `U12_Girls`, ..., `U18_Combined`, `U20-Senior-Masters_Combined`
    - Previous seasons (up to 2025-26) used `U11`/`U13`/`U15`/`U17` age groups, eg. `U11_Boys`, `U15_Combined`
  - `AGECAT` is the age category taking part in a race, eg. `U12`, ... `U20`, `SENIOR`, `MASTER`
    - Note that `OVERALL` is a combined for all participants in the Senior race
  - `GENDER` is the gender competition the league currently runs: `male` and `female`
    - Non-binary participants are _currently_ included in the `male` competition results
    - Participants gender is displayed on an individual race result (`M`, `F`, `A`)
  - `TYPE` is the type of results
    - One of `agecat`, `team`, `event` (see below)
  - `FILETYPE` is the file type, eg. `md`, `csv`,`pdf`, `html`
- Result files:
  - `missingTeamSubmissions`: are a report of any clubs missing any names for a race they took part in.
  - `volunteers`: lists the volunteers who made the event happen on the day
  - `agecat.results`: the results for the participants in that age category (mostly relevant for Seniors combined event)
  - `team.results`: the team results and points calculation for that race. See [the league website](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/) for more detail.
- Team standings:
  - For each age category + gender, across all events in the League, show the relative placing of each team.
  - This determines the eventual winners of the league.
  - See [the league website](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/) for more detail.

## Results processing, technical notes

### Introduction

This is a repository for tooling, and public data, for the [West District XC League](https://westleague.org.uk/).

### Running the results process

See [tools/README.md](./tools/README.md) for the steps to process results.

### Publishing results (GitHub Pages)

The results are served from this repository via [GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages) at [results.westleague.org.uk](https://results.westleague.org.uk/):

- Pages is enabled in the repository settings (Settings → Pages), serving the `main` branch root ("deploy from a branch"), with the custom domain set via the `CNAME` file at the repo root. HTTPS is enforced.
- Publishing happens via GitHub's built-in **`pages build and deployment`** workflow (`dynamic/pages/pages-build-deployment`), which runs automatically on every push to `main` — you can see it in the Actions tab. It is managed by GitHub, not defined as a workflow file in this repository (the only workflow file here is `.github/workflows/test.yml`, which runs the test suite and the lint/type gates).
- The site content is whatever is committed to `main`: the built-in workflow runs Jekyll over the repo (`404.html` at the repo root carries Jekyll front matter) and deploys the result.
- The generated results under `results/provisional/**` are therefore committed artefacts: once pushed to `main`, they are live on the site.
- Automating results *generation* in CI is the [`Generate results` workflow](./.github/workflows/results.yml): when submissions (or adjustments) land on a branch, it regenerates the event's results — CSVs, markdown, HTML and PDFs — and the event block above, commits them back to the branch, and opens a PR to `main`; merging that PR publishes via Pages. Seasons/Events it must never touch are excluded in [`ci-control.toml`](./ci-control.toml) (anything unlisted *is* processed — previous seasons are listed). Plan and dry-run evidence: [docs/planning/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md](./docs/planning/completed/DEC2026-CI-AUTOMATED-RESULTS_PLAN.md).

## Reference data

- [West District clubs (CSV)](./data/reference/clubs.csv)

## See also

- [West District League website](https://westleague.org.uk/)
