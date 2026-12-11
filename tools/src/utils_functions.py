import glob
import os


def fetch_races_from_dir(dir: str | None = None):
    races = None
    if dir is not None:
        races = []
        for race in glob.glob(dir + "/*.meta.csv"):
            filename = os.path.basename(race)
            racename = filename.split(".")[0]
            races.append(racename)
        races = sorted(races)
    return races


def fetch_volunteers_from_dir(dir: str | None = None):
    if dir is not None:
        volunteers = glob.glob(dir + "/volunteers.csv")

        if len(volunteers) > 0:
            return volunteers[0]
    else:
        return None


def fetch_events(dir: str | None = None):
    if dir is not None:
        events = glob.glob(dir + "?")
        return sorted(events)
    else:
        return None


def fetch_results_filenames(dir: str | None = None):
    results = None
    if dir is not None:
        results = []
        for result in sorted(glob.glob(dir + "/*.team.results.csv")):
            filename = os.path.basename(result)
            (racename, agecat, gender) = filename.split(".")[:3]

            results.append(
                {
                    "filename": dir + "/" + filename,
                    "racename": racename,
                    "agecat": agecat,
                    "gender": gender,
                }
            )
    return results
