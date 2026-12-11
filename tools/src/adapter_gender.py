# df["team"] holds the Club Code (club number + gender letter) — the committed
# artefact column name stays until the artefact-rename decision


def gender_process(df, genderdf):
    if df is not None and genderdf is not None:
        if "team" not in df:
            raise Exception("Not a placings dataframe - expecting team (club code) column")
        else:
            df["gender"] = df["team"].str[-1:]

    return df
