from .utils_config import TEAMS
import pandas as pd


def load_clubs():
    # drop the fetch tool's alias column so it does not leak into published
    # results (kept out on read rather than in the writers, since they join it)
    return pd.read_csv(TEAMS, index_col="Number").drop(columns=["Aliases"], errors="ignore")
