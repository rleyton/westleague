from dotenv import dotenv_values

BASE_RESULTS = "results/provisional"
BASE_DATA_DIR = "data"
BASE_ADJUSTMENTS = f"{BASE_DATA_DIR}/adjustments"
DEFAULT_START_YEAR = 2022
DEFAULT_EVENT = 2


config = dotenv_values(".env")

# hard-coded for now
year = config["PROCESS_YEAR"]
event = config["PROCESS_EVENT"]
DATA_DIR = f"{BASE_DATA_DIR}/{year}/{event}"
CLUB_SUBMISSIONS = "club-submissions"
CLUB_PARSED = "club-parsed"
RESULTS_DIR = f"{BASE_RESULTS}/{year}/{event}"
TEAMS = "data/reference/clubs.csv"
GENDERS = "data/reference/genders.csv"
ADJUSTMENTS_DIR = f"data/adjustments/{year}/{event}"
YEAR_RESULTS = f"{BASE_RESULTS}/{year}/"
YEAR_RESULTS_OUTPUT = f"{YEAR_RESULTS}/teamStandings"

# Event workbook (.xlsx) for ingestion; optional EVENT_WORKBOOK override in
# .env, otherwise derived from the event data directory. The workbook lives
# with the club submissions (owner decision, 2026-12-10).
EVENT_WORKBOOK = config.get("EVENT_WORKBOOK") or f"{DATA_DIR}/{CLUB_SUBMISSIONS}/event.xlsx"

# PDF generation needs a wkhtmltopdf-compatible executable (locally via
# PDFKiln; absent in CI). Set GENERATE_PDF=false in .env to skip PDF
# outputs entirely; anything else (including unset) means "generate".
GENERATE_PDF = (config.get("GENERATE_PDF") or "true").strip().lower() not in (
    "false",
    "0",
    "no",
)

# The PDF footer carries an "updated: <timestamp>" stamp, which makes
# regenerated PDFs differ byte-wise on every run. Set
# PDF_FOOTER_TIMESTAMP=false in .env to drop the stamp (the footer becomes
# just the site link) so regeneration is byte-identical; anything else
# (including unset) keeps the stamp.
PDF_FOOTER_TIMESTAMP = (config.get("PDF_FOOTER_TIMESTAMP") or "true").strip().lower() not in (
    "false",
    "0",
    "no",
)
