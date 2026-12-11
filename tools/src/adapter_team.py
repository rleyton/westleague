import pandas as pd
from .utils_config import CLUB_PARSED, DATA_DIR
import glob
import os


def process_clubs(df, clubdf):
    if df is not None and clubdf is not None:
        # the placings "team" column holds the Club Code (committed artefact name)
        if "team" not in df:
            raise Exception("Not a placings dataframe - expecting team (club code) column")
        else:
            df["clubnumber"] = pd.to_numeric(df["team"].str[:-1])

    joined = df.join(other=clubdf, on="clubnumber")
    return joined


def load_club_submissions(race):
    if race is not None:
        submissions = {}
        for clubSubmission in glob.glob(
            DATA_DIR + "/" + CLUB_PARSED + "/*" + race + ".csv"
        ):
            filename = os.path.basename(clubSubmission)
            clubNumber = int(filename.split(".")[0])
            df = pd.read_csv(clubSubmission)
            submissions[clubNumber] = df

        return submissions
