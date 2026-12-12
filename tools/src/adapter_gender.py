from .utils_consts import NONBINARY

# df["team"] holds the Club Code (club number + gender letter) — the committed
# artefact column name stays until the artefact-rename decision

KNOWN_GENDERS = ("M", "F", NONBINARY)


def attendance_by_gender(results_by_race):
    """Raw finisher counts per gender code across all races.

    Always returns M, F and A keys (zero when absent) so the schema in
    meta.json is stable whether or not a non-binary finisher has taken
    part yet. Other codes collapse to "unknown". Counts sum to the total
    number of finishers.
    """
    counts: dict[str, int] = {"M": 0, "F": 0, "A": 0}
    for race_results in results_by_race.values():
        if race_results is None or "gender" not in race_results:
            continue
        for code, count in race_results["gender"].value_counts().items():
            key = str(code).strip().upper()
            if key not in KNOWN_GENDERS:
                key = "unknown"
            counts[key] = counts.get(key, 0) + int(count)
    return counts


def gender_process(df, genderdf):
    if df is not None and genderdf is not None:
        if "team" not in df:
            raise Exception("Not a placings dataframe - expecting team (club code) column")
        else:
            df["gender"] = df["team"].str[-1:]

    return df
