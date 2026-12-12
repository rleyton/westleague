# West District XC League

The domain language of the West District XC League: how a season of events and races is structured, who competes, and how results are scored into club standings.

The league's organisation is inspired by the [Scottish East District Cross Country League](http://www.salxcrr.uk/Archive/East%20District%20League/ED%20League%20Home.html), with variations — notably, the East District calls fixtures "meetings", says "team" and "age group", and runs more races gender-separated. Where the vocabularies differ, this glossary records the West District term.

## Language

**Competition**:
Any contest in which competitors take a **Position** — a **Race**, a **Gender Competition**, or a **Points Competition**. Meaningful only when qualified; the bare word alone is ambiguous across the three.

### League structure

**Season**:
One year of the league (e.g. 2026-27), comprising a numbered sequence of **Events**.
_Avoid_: year, league year

**Event**:
A single league fixture held on a specific date, numbered within a **Season** (Event #1, Event #2…). Each **Event** hosts one or more **Races**.
_Avoid_: meeting, round

**Race**:
A single race run within an **Event**, named on the day by its age group and gender format (e.g. U12 Boys, U16 Combined, U20-Senior-Masters Combined).

### Competitors

**Runner**:
A person who competes in a **Race** on behalf of a **Club**. Every **Runner** has an **Age Category** and runs in a **Gender Competition**.
_Avoid_: athlete, competitor, participant

**Club**:
The registered organisation that fields **Runners** in the league, and the unit that scores points.
_Avoid_: team

**Club Code**:
The composite identifier in **Submissions** and placings data: a **Club**'s number plus a single gender-letter suffix, so the club and the **Gender Competition** are read from one value.
_Avoid_: team (the old code name for this column)

**Age Category**:
The age grouping a **Runner** competes in (U12, U14, U16, U18, U20, SENIOR, MASTER). OVERALL is a special combined category within the Senior race.
_Avoid_: age group, agegroup

**Gender Competition**:
The male or female competition the league runs; non-binary **Runners** compete in the male competition, are shown as `A` in results (with an explanatory footnote on pages where they appear), and are counted separately in the attendance breakdown (`attendance.gender` in `meta.json`).
_Avoid_: gender category

### Scoring

**Points Competition**:
The **Competition** among **Clubs** within one **Age Category** and **Gender Competition**, scored from its members' finishing **Positions**; run per **Event** and summed across the **Season** into **Standings**.

**Counter**:
One of the top N finishing **Positions** that count towards a **Club**'s score in each **Gender Competition** and **Age Category**. N is 3 by default, and 4 for SENIOR and OVERALL.
_Avoid_: scoring position, counting position

**Penalty**:
Points added to a **Club**'s score for each **Counter** it is missing. Not a fixed value: calculated per race, as the number of participants in that **Points Competition** plus ten — a missing counter costs ten more than the last finisher's **Position**.
_Avoid_: deduction, handicap

### Results

**Position**:
A competitor's place in a **Competition** — a **Runner**'s Position in a **Race** (or, for combined races, in their **Gender Competition** within it), a **Club**'s Position in a **Points Competition**.
_Avoid_: place, placing, places, rank

**Standings**:
The season-long table of **Club** **Positions** in each **Points Competition**, aggregated across the **Season**'s **Events**; the lower a **Club**'s total points, the higher its table **Position**.
_Avoid_: league table

**Submission**:
A **Club**'s list of its **Runners** in finishing order, submitted after an **Event**. An **Event**'s results remain **Provisional** until every **Club**'s **Submission** has been received.
_Avoid_: entry, return

**Adjustment**:
A manual correction to a **Runner**'s time or finishing **Position**, made after the event and applied when results are processed.
_Avoid_: correction, fix

**Provisional**:
The status of an **Event**'s results while they are not yet final; results become final only once every **Club**'s **Submission** has been received.
_Avoid_: draft, unofficial, preliminary