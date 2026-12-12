# Results explained

How the league's published results are put together, and how to read the
files on [results.westleague.org.uk](https://results.westleague.org.uk/).
To process an event yourself, see
[PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md); for the points
system in full, see [the league website](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/).

## From submissions to published results

```text
event.xlsx                    club submissions (one spreadsheet per club,
(transcribed on race day      runners in finish order, uploaded via the
from the manual sheets)       league website)
        │                             │
        ▼                             ▼
  timing, places,              club names matched
  metadata, volunteers         to timing data
        └────────────┬────────────────┘
                     ▼
        merge + adjustments + points
                     │
                     ▼
   per-event results (CSV/markdown/HTML/PDF)
                     │  aggregated across the season
                     ▼
              league standings
```

Everything is published from this repository via
[GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages);
the processing pipeline is described in the
[developer guide](DEVELOPMENT.md).

## What "provisional" means

Results are **provisional until all club submissions are received**. Team
positions and points change as late submissions arrive; individual results
are stable once the event is processed. Results are typically processed on
the Sunday following the event. Direct queries to
contact@westleague.org.uk.

## Result filenames

Filenames are of the form `RACE`.`AGECAT`.`GENDER`.`TYPE`.results.`FILETYPE`:

- `RACE` is the race name "on the day", eg. `U12_Boys`, `U12_Girls`, …,
  `U18_Combined`, `U20-Senior-Masters_Combined`
  - Previous seasons (up to 2025-26) used `U11`/`U13`/`U15`/`U17` age
    groups, eg. `U11_Boys`, `U15_Combined`
- `AGECAT` is the age category taking part in a race, eg. `U12`, … `U20`,
  `SENIOR`, `MASTER`
  - Note that `OVERALL` is a combined for all participants in the Senior race
- `GENDER` is the gender competition the league currently runs: `male` and
  `female`
  - Non-binary participants are _currently_ included in the `male`
    competition results
  - A participant's gender is displayed on an individual race result
    (`M`, `F`, `A`); pages listing a non-binary finisher carry a footnote
    saying so
  - `meta.json` → `attendance.gender` counts `M`, `F` and `A` separately
    (the counts sum to `attendance.total`); older events predate the `A`
    count and only carry `M` and `F`
- `TYPE` is the type of results — one of `agecat`, `team`, `event` (see
  below)
- `FILETYPE` is the file type, eg. `md`, `csv`, `pdf`, `html`

## Result files

- `missingTeamSubmissions`: a report of any clubs missing any names for a
  race they took part in.
- `volunteers`: lists the volunteers who made the event happen on the day.
- `agecat.results`: the results for the participants in that age category
  (mostly relevant for the Seniors combined event).
- `team.results`: the team results and points calculation for that race.
  See [the league website](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/)
  for more detail.

## Team standings

For each age category and gender, across all events in the league, the
standings show the relative placing of each club. Each club's counters are
its top N scorers in the race (typically 3, but 4 for SENIOR/OVERALL); the
lowest total wins, and each missing counter carries a penalty. The season
standings aggregate these race points and determine the eventual league
winners. See
[the league website](https://westleague.org.uk/what-do-i-need-to-know/results-and-points-system/)
for the full scoring rules.

- [Current season standings](../results/provisional/2026-27/teamStandings/markdown/index.md)
  (GitHub-rendered; the styled pages live at
  [results.westleague.org.uk](https://results.westleague.org.uk/results/provisional/2026-27/teamStandings/html/))

## Corrections

Corrections — timing transcription errors, gender misclassifications, place
changes — are handled by the league as manual adjustments applied at
processing time. If something looks wrong, email
contact@westleague.org.uk; league admins process events following
[PROCESSING-A-NEW-EVENT.md](PROCESSING-A-NEW-EVENT.md).
