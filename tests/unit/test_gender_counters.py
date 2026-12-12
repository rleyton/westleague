"""Counters for non-binary finishers must survive the whole pipeline.

Covers the path: raw finisher row -> attendance counts -> male competition
selection, using the mixed senior race (the combined U20/Senior/Masters
race), which is where the league has actually seen a non-binary finisher.
(The 2026-27 integration fixture contains no non-binary finisher, so the
end-to-end path is pinned here at unit level.)
"""

import pandas as pd

from tools.src.adapter_gender import attendance_by_gender
from tools.src.adapter_points import extract_filtered_results

# one race: U20-Senior-Masters_Combined, Senior finishers incl. a
# non-binary-coded finisher
RACE = pd.DataFrame(
    {
        "position": [1, 2, 3, 4],
        "clubnumber": [1, 2, 1, 1],
        "AgeCat": ["SENIOR", "SENIOR", "SENIOR", "SENIOR"],
        "gender": ["M", "A", "F", "M"],
    }
)
RACE_NAME = "U20-Senior-Masters_Combined"


def test_attendance_counts_all_finishers():
    counts = attendance_by_gender({RACE_NAME: RACE})
    assert counts == {"M": 2, "F": 1, "A": 1}
    assert sum(counts.values()) == len(RACE)


def test_male_competition_includes_nonbinary_finishers():
    male = extract_filtered_results(results=RACE, ageCat="SENIOR", gender="M")
    assert sorted(male["clubnumber"]) == [1, 1, 2]
    # positions renumbered within the M competition including the A finisher
    assert list(male["position"]) == [1, 2, 3]
    assert list(male["finishPosition"]) == [1, 2, 4]


def test_female_competition_excludes_nonbinary_finishers():
    female = extract_filtered_results(results=RACE, ageCat="SENIOR", gender="F")
    assert list(female["gender"]) == ["F"]


def test_attendance_always_carries_all_keys():
    counts = attendance_by_gender({RACE_NAME: RACE[RACE["gender"] != "A"]})
    assert counts["A"] == 0
    assert set(counts) >= {"M", "F", "A"}
