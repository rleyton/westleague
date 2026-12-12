"""Fetch club *Submission* workbooks from the league website over rsync/SSH.

Clubs upload their workbook via the "Results Submission" form on
westleague.org.uk (Iptanus File Upload plugin). The files land on the web
server under ``wp-content/uploads/wdl-results/470/`` and the per-upload
metadata (club name, contact email) is stored in the plugin's database
tables. This module pulls the files a club uploaded, matches them to the club
they belong to (the filename is not reliable), stages them into
``data/<season>/<event>/club-submissions/`` named ``<club>.<stem>.xlsx``, and
``git add``s them. It never commits and never pushes.

**Default behaviour: fetch only uploads made since the last successful run**
(tracked in a local ledger). On the first ever run there is no marker, so the
tool refuses to run without an explicit ``--since YYYY-MM-DD`` or ``--all`` —
the historical back catalogue is hundreds of files and is not fetched by
accident.

The club submission form submits a ``Club`` dropdown whose value is
``N - Club Name`` (see tools/clubs-dropdown.py); the declared number is
matched directly. Uploads to the *Timing file submission* page (page id from
``FETCH_SUBMISSIONS_EVENT_PAGE``, default 1376) are the race-day event
workbook, **not** club submissions: they are reported separately and never
staged as club files. Pass ``--stage-event-file`` to stage them as
``club-submissions/event.xlsx`` (never overwriting) instead.

See docs/planning/completed/DEC2026-WEB-UPLOAD_PLAN.md for the design and the server
specifics (host, paths, plugin layout).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import os
import re
import shlex
import subprocess
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]

DEFAULT_HOST = "jones.mythic-beasts.com"
DEFAULT_WP_ROOT = "www/www.westleague.org.uk/wordpress"
DEFAULT_UPLOAD_PATH = "wp-content/uploads/wdl-results/470"
DEFAULT_PHP = "php8.3"
DEFAULT_WPCLI = "/usr/bin/wp"
DEFAULT_TABLE_PREFIX = "wp_west_"
# Page id of the "Timing file submission" uploader (page 1376) — uploads there are
# the race-day event workbook, not club submissions. 0 disables the distinction.
DEFAULT_EVENT_PAGE = 1376

DEFAULT_CLUBS_CSV = REPO_ROOT / "data" / "reference" / "clubs.csv"
# Club aliases live in the "Aliases" column of data/reference/clubs.csv
# (pipe-separated), keyed off the club number.
DEFAULT_LEDGER = REPO_ROOT / ".fetch-submissions-ledger.json"
DEFAULT_STAGING = REPO_ROOT / ".fetch-staging"

LEDGER_VERSION = 1
SUPPORTED_EXTS = {".xlsx"}

# Matching thresholds (see completed/DEC2026-WEB-UPLOAD_PLAN.md, Phase 4).
ACCEPT_SCORE = 0.80
ACCEPT_MARGIN = 0.10
NUMERIC_HINT_SCORE = 0.95

_TOKEN_SPLIT = re.compile(r"[^a-z0-9]+")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_SAFE_STEM = re.compile(r"[^A-Za-z0-9._-]+")
_UPLOADID_SAFE = re.compile(r"^[A-Za-z0-9]+$")
# Submission-form dropdown submits "N - Club Name" (see clubs-dropdown.py)
_DECLARED_CLUB_NUM = re.compile(r"^(\d{1,3})\s*[-–—]\s*(.+)$")

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- data types

@dataclass
class Upload:
    """One row of the plugin's upload log, joined with the userdata."""

    uploadid: str
    uploadtime: int
    filename: str  # basename as stored on the server
    club_name: str
    email: str
    pageid: int = 0  # uploader page id; 1376 = the timing-file (event workbook) uploader


@dataclass
class Match:
    upload: Upload
    club_number: int | None
    club_name: str | None
    score: float
    runner_up: float
    method: str
    verified: bool  # False when matched without userdata (filename only)


@dataclass
class FetchResult:
    staged: list[tuple[Match, Path]] = field(default_factory=list)
    unmatched: list[Match] = field(default_factory=list)
    skipped: list[tuple[Upload, str]] = field(default_factory=list)  # reason


# ------------------------------------------------------------------- config

def _env(env_file: dict[str, str | None]):
    def get(key: str, default: str | None = None) -> str | None:
        if key in os.environ and os.environ[key]:
            return os.environ[key]
        value = env_file.get(key)
        return value if value not in (None, "") else default

    return get


def load_config(args: argparse.Namespace, env_file: dict[str, str | None] | None = None) -> dict:
    """Resolve config: CLI flag > process env > .env file > built-in default."""
    if env_file is None:
        env_file = dotenv_values(REPO_ROOT / ".env")
    get = _env(env_file)

    host = args.host or get("FETCH_SUBMISSIONS_HOST", DEFAULT_HOST)
    wp_root = args.wp_root or get("FETCH_SUBMISSIONS_WP_ROOT", DEFAULT_WP_ROOT)
    remote_dir = args.remote_dir or get(
        "FETCH_SUBMISSIONS_REMOTE", f"{wp_root.rstrip('/')}/{DEFAULT_UPLOAD_PATH}"
    )
    _event_page_arg = getattr(args, "event_page", None)
    event_page = int(_event_page_arg if _event_page_arg is not None
                     else get("FETCH_SUBMISSIONS_EVENT_PAGE", str(DEFAULT_EVENT_PAGE)) or str(DEFAULT_EVENT_PAGE))
    event_remote = getattr(args, "event_remote", None) or get(
        "FETCH_SUBMISSIONS_EVENT_REMOTE",
        f"{wp_root.rstrip('/')}/wp-content/uploads/wdl-results/{event_page}",
    )
    season = args.season or get("PROCESS_YEAR") or get("PROCESS_SEASON")
    event = args.event or get("PROCESS_EVENT")
    if not season or not event:
        raise SystemExit(
            "Season/event not set: pass --season/--event or set PROCESS_YEAR/PROCESS_EVENT in .env"
        )
    return {
        "host": host,
        "wp_root": wp_root,
        "remote_dir": remote_dir,
        "php": args.php or get("FETCH_SUBMISSIONS_PHP", DEFAULT_PHP),
        "wpcli": args.wpcli or get("FETCH_SUBMISSIONS_WPCLI", DEFAULT_WPCLI),
        "table_prefix": args.table_prefix or get("FETCH_SUBMISSIONS_TABLE_PREFIX", DEFAULT_TABLE_PREFIX),
        "season": season,
        "event": str(event),
        "ledger": Path(args.ledger or get("FETCH_SUBMISSIONS_LEDGER", str(DEFAULT_LEDGER))),
        "staging": Path(args.staging_dir or get("FETCH_SUBMISSIONS_STAGING", str(DEFAULT_STAGING))),
        "clubs_csv": Path(get("FETCH_SUBMISSIONS_CLUBS_CSV", str(DEFAULT_CLUBS_CSV))),
        "event_page": event_page,
        "event_remote": event_remote,
        "stage_event_file": bool(getattr(args, "stage_event_file", False)),

        "target_root": Path(getattr(args, "target_root", None) or REPO_ROOT),
        "dry_run": args.dry_run,
        "no_add": args.no_add,
        "use_userdata": not args.no_userdata,
    }


# ------------------------------------------------------------------ ledger

def load_ledger(path: Path) -> dict:
    if not path.exists():
        return {"version": LEDGER_VERSION, "last_uploadtime": None, "processed": {}, "pending": [], "skipped": {}}
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("version", LEDGER_VERSION)
    data.setdefault("last_uploadtime", None)
    data.setdefault("processed", {})
    data.setdefault("pending", [])
    data.setdefault("skipped", {})
    return data


def save_ledger(path: Path, ledger: dict) -> None:
    path.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# ------------------------------------------------------------- subprocess

def _run(argv: list[str], **kwargs) -> subprocess.CompletedProcess:
    log.debug("exec: %s", " ".join(argv))
    return subprocess.run(argv, capture_output=True, text=True, check=False, **kwargs)


def fetch_uploads(cfg: dict, marker: int | None, pending_ids: list[str], since: int | None,
                  use_userdata: bool = True) -> list[Upload]:
    """Query the plugin log over SSH; return uploads to consider.

    Selection: uploadtime > marker (or >= since if given) plus any pending
    (previously unmatched) upload ids, so nothing unresolved is ever lost.
    """
    prefix = cfg["table_prefix"]
    clauses = []
    if since is not None:
        clauses.append(f"l.uploadtime >= {int(since)}")
    elif marker is not None:
        clauses.append(f"l.uploadtime > {int(marker)}")
    pending_safe = [u for u in pending_ids if _UPLOADID_SAFE.match(u)]
    if pending_safe:
        ids = ",".join(f"'{u}'" for u in pending_safe)
        clauses.append(f"l.uploadid IN ({ids})")
    where = f"WHERE l.action='upload' AND ({' OR '.join(clauses)})" if clauses else "WHERE l.action='upload'"
    # NOTE: avoid SQL string functions named like write statements —
    # wp-cli suppresses result rows for anything containing e.g. REPLACE().
    # Sanitising happens in Python instead (see _parse_rows).
    if use_userdata:
        select = (
            f"l.uploadid, l.uploadtime, SUBSTRING_INDEX(l.filepath,'/',-1), "
            f"IFNULL(MAX(IF(LOWER(u.property) LIKE 'club%',u.propvalue,NULL)),''), "
            f"IFNULL(MAX(IF(LOWER(u.property) LIKE '%email%',u.propvalue,NULL)),''), "
            f"l.pageid "
            f"FROM {prefix}wfu_log l LEFT JOIN {prefix}wfu_userdata u ON u.uploadid = l.uploadid "
        )
    else:
        select = (
            f"l.uploadid, l.uploadtime, SUBSTRING_INDEX(l.filepath,'/',-1), "
            f"'', '', l.pageid "
            f"FROM {prefix}wfu_log l "
        )
    sql = f"SELECT {select}{where} GROUP BY l.uploadid, l.filepath ORDER BY l.uploadtime ASC"
    remote_argv = [cfg["php"], cfg["wpcli"], f"--path={cfg['wp_root']}",
                   "db", "query", sql, "--skip-column-names"]
    proc = _run(["ssh", "-o", "BatchMode=yes", cfg["host"],
                 " ".join(shlex.quote(a) for a in remote_argv)])
    if proc.returncode != 0:
        raise RuntimeError(f"wp-cli query failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")
    uploads: list[Upload] = []
    for line in proc.stdout.splitlines():
        parsed = _parse_row(line)
        if parsed is None:
            if line.strip() and not line.startswith("Success:"):
                log.warning("skipping unparseable wp-cli line: %r", line)
            continue
        uploadid, ts, filename, club_name, email, pageid = parsed
        try:
            upload = Upload(uploadid=uploadid, uploadtime=int(float(ts)),
                            filename=filename.strip(), club_name=club_name.strip(),
                            email=email.strip(), pageid=pageid)
        except ValueError:
            log.warning("skipping row with bad uploadtime: %r", line)
            continue
        if any(ch in upload.filename for ch in "\n\r/\\"):
            log.warning("skipping suspicious filename from server: %r", upload.filename)
            continue
        uploads.append(upload)
    return uploads


def _parse_row(line: str):
    """Split a TSV wp-cli line tolerating tabs/newlines inside userdata.

    Layout: uploadid \\t uploadtime \\t filename \\t club_name \\t email [\\t pageid] —
    a tab inside club_name/email shows up as extra fields, so the email is
    taken second-to-last and the club name as the middle, greedy. A trailing
    all-digit field is the pageid; without one the row is treated as legacy
    (pageid 0).
    """
    if not line.strip():
        return None
    parts = line.split("\t")
    if len(parts) >= 6 and parts[-1].strip().isdigit():
        pageid = int(parts[-1].strip())
        parts = parts[:-1]
    else:
        pageid = 0
    if len(parts) < 5:
        return None
    uploadid, ts = parts[0], parts[1]
    filename = parts[2]
    email = parts[-1]
    club_name = "\t".join(parts[3:-1])
    return uploadid.strip(), ts.strip(), filename, club_name, email, pageid


def rsync_pull(cfg: dict, uploads: list[Upload], remote: str | None = None) -> list[Path]:
    """Pull the given filenames into the staging dir; returns staged paths."""
    remote_dir = (remote or cfg["remote_dir"]).rstrip("/")
    cfg["staging"].mkdir(parents=True, exist_ok=True)
    list_file = cfg["staging"] / ".files-from.txt"
    list_file.write_text("\n".join(u.filename for u in uploads) + "\n", encoding="utf-8")
    remote_path = f"{cfg['host']}:{remote_dir}/"
    proc = _run([
        "rsync", "-az", "--ignore-missing-args",
        "-e", "ssh -o BatchMode=yes",
        f"--files-from={list_file}", remote_path, str(cfg["staging"]) + "/",
    ])
    if proc.returncode != 0:
        raise RuntimeError(f"rsync failed (exit {proc.returncode}): {proc.stderr.strip()}")
    staged = [cfg["staging"] / u.filename for u in uploads if (cfg["staging"] / u.filename).exists()]
    missing = [u.filename for u in uploads if not (cfg["staging"] / u.filename).exists()]
    for name in missing:
        log.warning("remote file vanished or unreadable: %s", name)
    return staged


# ------------------------------------------------------------------ matching

def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = _CAMEL_BOUNDARY.sub(" ", text)
    text = _TOKEN_SPLIT.sub(" ", text.lower())
    return " ".join(text.split())


def tokens(text: str) -> list[str]:
    return normalise(text).split()


def load_clubs(csv_path: Path) -> list[tuple[int, str]]:
    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    clubs = [(int(r["Number"]), (r["Club name"] or "").strip()) for r in rows]
    return [c for c in clubs if c[1]]


def load_aliases(csv_path: Path) -> dict[str, int]:
    """Aliases from the `Aliases` column of clubs.csv (pipe-separated).

    Returns {normalised alias: club number}. Problems in the column
    (garbage entries, cross-club clashes, aliases colliding with another
    club's canonical name) are logged as warnings and the offending alias is
    skipped — never silently mis-matched.
    """
    aliases: dict[str, int] = {}
    if not csv_path.exists():
        log.warning("clubs file %s not found; alias matching disabled", csv_path)
        return aliases
    problems = 0
    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))

    canonical: dict[str, int] = {}
    for row in rows:
        number = (row.get("Number") or "").strip()
        name = normalise(row.get("Club name") or "")
        if number.isdigit() and name:
            canonical[name] = int(number)

    for line, row in enumerate(rows, start=2):  # line 1 is the header
        raw = (row.get("Aliases") or "").strip()
        if not raw:
            continue
        num = (row.get("Number") or "").strip()
        if not num.isdigit():
            log.warning("%s:%d: aliases for non-numeric club %r ignored: %r — fix the Number column",
                        csv_path, line, num, raw)
            problems += 1
            continue
        club = int(num)
        for part in raw.split("|"):
            raw_alias = part.strip()
            alias = normalise(part)
            if not raw_alias:
                # empty segment (trailing/doubled pipe, or empty cell) — the
                # normal state for clubs without aliases; not an error
                log.debug("%s:%d: skipping empty alias segment for club %d", csv_path, line, club)
                continue
            if not alias:
                log.warning("%s:%d: alias %r for club %d normalises to nothing — skipped",
                            csv_path, line, raw_alias, club)
                problems += 1
                continue
            if len(alias) < 3:
                log.warning("%s:%d: alias %r for club %d is very short and may over-match — kept, but review",
                            csv_path, line, raw_alias, club)
                problems += 1
            owner = canonical.get(alias)
            if owner is not None and owner != club:
                log.warning("%s:%d: alias %r collides with the canonical name of club %d — "
                            "not used for club %d; fix the Aliases column",
                            csv_path, line, raw_alias, owner, club)
                problems += 1
                continue
            existing = aliases.get(alias)
            if existing is not None and existing != club:
                log.warning("%s:%d: alias %r already maps to club %d — not also mapping to club %d; "
                            "fix the Aliases column", csv_path, line, raw_alias, existing, club)
                problems += 1
                continue
            aliases[alias] = club
    if problems:
        log.warning("%s: %d alias problem(s) — fix the Aliases column; "
                    "affected uploads may fall back to manual matching", csv_path, problems)
    return aliases





def _tok_match(a: str, b: str) -> bool:
    return a == b or (len(a) >= 4 and len(b) >= 4 and (a.startswith(b) or b.startswith(a)))


def _coverage(needles: list[str], haystack: list[str]) -> float:
    needles = list(dict.fromkeys(needles))
    if not needles:
        return 0.0
    hay = list(dict.fromkeys(haystack))
    hits = sum(1 for t in needles if any(_tok_match(t, h) for h in hay))
    return hits / len(needles)


def score_against_club(club_name: str, club_number: int, up: Upload, stem_tokens: list[str]) -> float:
    norm_club = normalise(club_name)
    club_tokens = norm_club.split()
    ud_tokens = tokens(up.club_name) if up.club_name.strip() else []
    best = 0.0

    # signal 1: the form's "Club name" free-text field
    if up.club_name.strip():
        best = max(best, SequenceMatcher(None, normalise(up.club_name), norm_club).ratio())

    # signal 2: filename tokens vs club tokens (prefix-aware), and the stem as a string
    if stem_tokens and club_tokens:
        tok = _coverage(club_tokens, stem_tokens)
        seq = SequenceMatcher(None, norm_club, " ".join(stem_tokens)).ratio()
        best = max(best, 0.7 * tok + 0.3 * seq)

    # signal 3: coverage floors — every club token covered by the query
    # (handles "Larkhall YMCA" ⊆ "Larkhall YMCA Harriers"), or the userdata
    # fully covered by club tokens (handles "Garscube" ⊂ "Garscube Harriers")
    query_tokens = list(dict.fromkeys(ud_tokens + stem_tokens))
    if club_tokens and query_tokens:
        if _coverage(club_tokens, query_tokens) == 1.0:
            best = max(best, 0.88)
        elif ud_tokens and _coverage(ud_tokens, club_tokens) == 1.0 and any(len(t) >= 4 for t in ud_tokens):
            best = max(best, 0.82)

    # signal 4: email local-part/domain hints
    if up.email and "@" in up.email:
        local, _, domain = up.email.partition("@")
        mail_tokens = tokens(local.replace(".", " ") + " " + domain.split(".")[0])
        if mail_tokens:
            if any(t in club_tokens for t in mail_tokens if len(t) >= 5):
                best = max(best, 0.75)

    return best


def match_club(up: Upload, clubs: list[tuple[int, str]], aliases: dict[str, int]) -> Match:
    club_numbers = {number for number, _ in clubs}
    # strongest signal: the form's dropdown declares the club number outright
    declared = _DECLARED_CLUB_NUM.match((up.club_name or "").strip())
    if declared and int(declared.group(1)) in club_numbers:
        number = int(declared.group(1))
        name = dict(clubs)[number]
        return Match(up, number, name, 0.99, 0.0, "dropdown", True)
    # else the rest is fuzzy as before; strip the "Other - " prefix if present
    rest = declared.group(2).strip() if declared else up.club_name
    up = Upload(up.uploadid, up.uploadtime, up.filename, rest, up.email, up.pageid)

    stem = re.sub(r"\.(xlsx|xls|ods)$", "", up.filename, flags=re.IGNORECASE)
    numeric = re.match(r"^(\d{1,3})[\s._-]", up.filename)
    stem_tokens = tokens(re.sub(r"[_.\-]+", " ", stem))

    # alias table wins outright (normalised equality against known aliases)
    for hay in {normalise(up.club_name), normalise(" ".join(stem_tokens))}:
        if hay in aliases:
            num = aliases[hay]
            name = next((n for i, n in clubs if i == num), str(num))
            return Match(up, num, name, 1.0, 0.0, "alias", bool(up.club_name.strip()))

    scores: list[tuple[float, int, str]] = []
    for number, name in clubs:
        s = score_against_club(name, number, up, stem_tokens)
        scores.append((s, number, name))
    scores.sort(key=lambda item: item[0], reverse=True)

    if numeric:  # filename starts with a club number: strong prior
        hint = int(numeric.group(1))
        if any(number == hint for _, number, _ in scores):
            scores = [(max(s, NUMERIC_HINT_SCORE) if number == hint else s, number, name) for s, number, name in scores]
            scores.sort(key=lambda item: item[0], reverse=True)

    best_score, best_number, best_name = scores[0]
    runner_up = scores[1][0] if len(scores) > 1 else 0.0
    if best_score >= ACCEPT_SCORE and (best_score - runner_up >= ACCEPT_MARGIN or best_score >= 0.95):
        return Match(up, best_number, best_name, best_score, runner_up,
                     "numeric" if numeric and int(numeric.group(1)) == best_number else "scored",
                     bool(up.club_name.strip()))
    return Match(up, None, None, best_score, runner_up, "unmatched", bool(up.club_name.strip()))


# ---------------------------------------------------------------- staging

def sanitise_stem(stem: str) -> str:
    stem = _CAMEL_BOUNDARY.sub("-", stem)
    stem = _SAFE_STEM.sub("-", stem)
    stem = re.sub(r"-{2,}", "-", stem).strip("-.")
    return stem or "submission"


def event_target_path(target_dir: Path, filename: str) -> Path:
    """Timing-file uploads stage as event.xlsx (never overwriting)."""
    ext = Path(filename).suffix.lower() or ".xlsx"
    candidate = target_dir / f"event{ext}"
    counter = 2
    while candidate.exists():
        candidate = target_dir / f"event-{counter}{ext}"
        counter += 1
    return candidate


def target_path(staging_target_dir: Path, match: Match) -> Path:
    assert match.club_number is not None
    ext = Path(match.upload.filename).suffix.lower() or ".xlsx"
    stem = sanitise_stem(Path(match.upload.filename).stem)
    candidate = staging_target_dir / f"{match.club_number}.{stem}{ext}"
    counter = 2
    while candidate.exists():
        candidate = staging_target_dir / f"{match.club_number}.{stem}-{counter}{ext}"
        counter += 1
    return candidate


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


# -------------------------------------------------------------------- main

def _parse_since(value: str) -> int:
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S"):
        try:
            return int(datetime.strptime(value, fmt).timestamp())
        except ValueError:
            continue
    raise argparse.ArgumentTypeError(f"--since must be YYYY-MM-DD[THH:MM:SS], got {value!r}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("--season", help="Season, e.g. 2026-27 (default: PROCESS_YEAR from .env)")
    p.add_argument("--event", help="Event number (default: PROCESS_EVENT from .env)")
    p.add_argument("--since", type=_parse_since, metavar="YYYY-MM-DD",
                   help="Only uploads at/after this date (overrides the ledger marker)")
    p.add_argument("--all", action="store_true",
                   help="Fetch every upload on record (ignores the since-last-run marker)")
    p.add_argument("--dry-run", action="store_true",
                   help="Query and match only: no files copied, nothing staged, nothing added to git")
    p.add_argument("--no-add", action="store_true", help="Do not git add the staged files")
    p.add_argument("--no-userdata", action="store_true",
                   help="Skip the database query; match on filenames only (matches flagged unverified)")
    p.add_argument("--map", dest="mappings", action="append", default=[],
                   metavar="FILE_OR_ID=CLUB", help="Force a file onto a club number (repeatable); CLUB is the club number")
    p.add_argument("--host", help=f"SSH host (default: {DEFAULT_HOST} or FETCH_SUBMISSIONS_HOST)")
    p.add_argument("--wp-root", help="WordPress root relative to the home dir")
    p.add_argument("--remote-dir", help="Remote uploads dir (full path overrides --wp-root)")
    p.add_argument("--php", help=f"PHP binary for wp-cli (default: {DEFAULT_PHP})")
    p.add_argument("--wpcli", help=f"wp-cli path on the server (default: {DEFAULT_WPCLI})")
    p.add_argument("--table-prefix", help=f"WP table prefix (default: {DEFAULT_TABLE_PREFIX})")
    p.add_argument("--ledger", help=f"Ledger path (default: {DEFAULT_LEDGER})")
    p.add_argument("--staging-dir", help=f"Staging dir (default: {DEFAULT_STAGING})")
    p.add_argument("--target-root", help=argparse.SUPPRESS)  # used by tests
    p.add_argument("--event-page", type=int, default=None,
                   help=f"uploader page id for the timing-file (event workbook) uploader; "
                        f"uploads from it are reported separately, 0 disables (default: {DEFAULT_EVENT_PAGE})")
    p.add_argument("--stage-event-file", action="store_true",
                   help="stage timing-file upload(s) as data/<season>/<event>/club-submissions/event.xlsx "
                        "(never overwrites; suffixes -2, -3, ... on collision)")
    p.add_argument("--event-remote",
                   help="remote dir for the timing-file uploader "
                        "(default: <wp-root>/wp-content/uploads/wdl-results/<event-page>)")
    return p.parse_args(argv)


def _parse_mappings(items: list[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for item in items:
        if "=" not in item:
            raise SystemExit(f"--map expects FILE_OR_ID=CLUB, got {item!r}")
        key, _, value = item.partition("=")
        key = key.strip()
        if not value.strip().isdigit():
            raise SystemExit(f"--map club must be a number: {item!r}")
        mapping[key] = int(value.strip())
    return mapping


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    cfg = load_config(args)
    clubs = load_clubs(cfg["clubs_csv"])
    aliases = load_aliases(cfg["clubs_csv"])
    club_numbers = {n for n, _ in clubs}
    club_by_number = dict(clubs)
    mappings = _parse_mappings(args.mappings)
    for key, num in mappings.items():
        if num not in club_numbers:
            raise SystemExit(f"--map {key}={num}: club {num} is not in {cfg['clubs_csv']}")

    ledger = load_ledger(cfg["ledger"])
    marker = ledger.get("last_uploadtime")

    # --- the default is *only uploads since the last run* -------------------
    if args.all:
        since_arg, marker = None, None
    elif args.since is not None:
        since_arg, marker = args.since, None
    else:
        since_arg = None
        marker = ledger.get("last_uploadtime")
        if marker is None:
            raise SystemExit(
                "No previous run recorded in the ledger and no --since given; "
                "refusing to download the entire upload history. "
                "Pass --since YYYY-MM-DD (e.g. the date of the last event you "
                "processed) or --all to fetch everything."
            )

    uploads = fetch_uploads(cfg, marker, ledger.get("pending", []), since_arg,
                            use_userdata=cfg["use_userdata"])
    # drop uploads already processed (staged previously)
    already = ledger.get("processed", {})
    fresh = [u for u in uploads if u.uploadid not in already]
    log.info("%d upload(s) since last run (%d new, %d already processed)",
             len(uploads), len(fresh), len(uploads) - len(fresh))
    if not fresh:
        print("Nothing new to fetch.")
        return 0

    event_page = cfg["event_page"]
    club_uploads = [u for u in fresh if not (event_page and u.pageid == event_page)]
    event_uploads = [u for u in fresh if event_page and u.pageid == event_page]
    if event_uploads:
        log.info("%d timing-file upload(s) from the event uploader (page %d) — not club submissions",
                 len(event_uploads), event_page)

    if args.dry_run:
        for u in club_uploads:
            print(f"  would fetch: {u.filename}  uploadid={u.uploadid}  club-hint={u.club_name!r}")
        for u in event_uploads:
            verb = ("would stage as event.xlsx" if cfg["stage_event_file"]
                    else "timing-file upload — NOT staged (pass --stage-event-file)")
            print(f"  {u.filename}  uploadid={u.uploadid}  [{verb}]")
        _print_plan(args, cfg, club_uploads, clubs, aliases, mappings)
        return 0

    # --- fetch -------------------------------------------------------------
    fetchable = [u for u in club_uploads if Path(u.filename).suffix.lower() in SUPPORTED_EXTS]
    unsupported = [u for u in club_uploads if Path(u.filename).suffix.lower() not in SUPPORTED_EXTS]
    for u in unsupported:
        log.warning("skipping unsupported file type: %s (club hint %r)", u.filename, u.club_name)
    staged_files = rsync_pull(cfg, fetchable) if fetchable else []
    staged_by_name = {p.name: p for p in staged_files}

    # --- event (timing-file) uploads ---------------------------------------
    target_dir = cfg["target_root"] / "data" / cfg["season"] / cfg["event"] / "club-submissions"
    target_dir.mkdir(parents=True, exist_ok=True)
    event_staged: list[tuple[Upload, Path]] = []
    if event_uploads and cfg["stage_event_file"]:
        event_staged_files = rsync_pull(cfg, event_uploads, remote=cfg["event_remote"])
        by_name = {p.name: p for p in event_staged_files}
        for u in event_uploads:
            src = by_name.get(u.filename)
            if src is None:
                log.warning("timing-file remote file vanished or unreadable: %s", u.filename)
                continue
            dest = event_target_path(target_dir, u.filename)
            _move_into_place(src, dest)
            event_staged.append((u, dest))

    # --- match + stage ------------------------------------------------------
    result = FetchResult()
    for u in club_uploads:
        if u in unsupported:
            result.skipped.append((u, "unsupported file type"))
            continue
        src = staged_by_name.get(u.filename)
        if src is None:
            result.skipped.append((u, "missing on server (deleted?)"))
            continue
        match = match_club(u, clubs, aliases)
        manual = mappings.get(u.filename) if u.filename in mappings else mappings.get(u.uploadid)
        if manual is not None:
            match = Match(u, manual, club_by_number.get(manual), 1.0, 0.0, "manual --map", True)
        if match.club_number is None:
            result.unmatched.append(match)
            continue
        dest = target_path(target_dir, match)
        _move_into_place(src, dest)
        result.staged.append((match, dest))

    # --- git add ------------------------------------------------------------
    add_paths = [p for _, p in result.staged] + [p for _, p in event_staged]
    if add_paths and not cfg["no_add"]:
        rel = [str(p.relative_to(cfg["target_root"])) for p in add_paths]
        proc = _run(["git", "-C", str(cfg["target_root"]), "add", "--"] + rel)
        if proc.returncode != 0:
            log.error("git add failed: %s", proc.stderr.strip())
            return 1

    # --- ledger update ------------------------------------------------------
    for u, dest in event_staged:
        ledger["processed"][u.uploadid] = {
            "filename": u.filename,
            "staged_as": str(dest.relative_to(cfg["target_root"])),
            "uploadtime": u.uploadtime,
            "sha256": sha256_file(dest),
            "at": datetime.now().isoformat(timespec="seconds"),
            "kind": "event-file",
        }
    for match, dest in result.staged:
        ledger["processed"][match.upload.uploadid] = {
            "filename": match.upload.filename,
            "staged_as": str(dest.relative_to(cfg["target_root"])),
            "uploadtime": match.upload.uploadtime,
            "sha256": sha256_file(dest),
            "at": datetime.now().isoformat(timespec="seconds"),
        }
    # terminal skips are recorded so they are not re-fetched every run
    for u, reason in result.skipped:
        ledger["skipped"][u.uploadid] = {
            "filename": u.filename,
            "reason": reason,
            "uploadtime": u.uploadtime,
            "at": datetime.now().isoformat(timespec="seconds"),
        }
    # advance the marker only past uploads that reached a terminal state this
    # run (staged or deliberately skipped); unmatched and unstaged event uploads
    # stay pending and are re-included next run regardless of the marker
    unmatched_ids = {m.upload.uploadid for m in result.unmatched}
    unstaged_event_ids = {u.uploadid for u in event_uploads} - {u.uploadid for u, _ in event_staged}
    terminal_times = [u.uploadtime for u in fresh
                      if u.uploadid not in unmatched_ids and u.uploadid not in unstaged_event_ids]
    new_marker = ledger.get("last_uploadtime") or 0
    for t in terminal_times:
        new_marker = max(new_marker, t)
    ledger["last_uploadtime"] = new_marker or None
    staged_ids = {m.upload.uploadid for m, _ in result.staged} | {u.uploadid for u, _ in event_staged}
    ledger["pending"] = sorted((set(ledger.get("pending", [])) | unmatched_ids | unstaged_event_ids) - staged_ids)
    save_ledger(cfg["ledger"], ledger)

    # --- report ---------------------------------------------------------------
    _report(result, target_dir, cfg["target_root"], event_uploads=event_uploads, event_staged=event_staged)
    return 0 if not result.unmatched else 2


def _move_into_place(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    os.replace(src, dest)


def _print_plan(args, cfg, uploads, clubs, aliases, mappings) -> None:
    """Dry-run: report what would happen without touching the network or disk."""
    for u in uploads:
        if Path(u.filename).suffix.lower() not in SUPPORTED_EXTS:
            print(f"  skip (unsupported type): {u.filename}")
            continue
        m = match_club(u, clubs, aliases)
        key = u.filename if u.filename in mappings else (u.uploadid if u.uploadid in mappings else None)
        if key:
            num = mappings[key]
            m = Match(u, num, next((n for n2, n in clubs if n2 == num), None), 1.0, 0.0, "manual --map", True)
        if m.club_number is None:
            print(f"  UNMATCHED: {u.filename}  (club hint {u.club_name!r}, best score {m.score:.2f})")
        else:
            dest = cfg["target_root"] / "data" / cfg["season"] / cfg["event"] / "club-submissions" / f"{m.club_number}.{sanitise_stem(Path(u.filename).stem)}{Path(u.filename).suffix.lower()}"
            print(f"  would stage {u.filename} -> {dest.relative_to(cfg["target_root"])}  (club {m.club_number} {m.club_name}, score {m.score:.2f})")


def _report(result: FetchResult, target_dir: Path, target_root: Path,
            event_uploads: list[Upload] | None = None,
            event_staged: list[tuple[Upload, Path]] | None = None) -> None:
    for u, dest in event_staged or []:
        print(f"  ✓ timing file {u.filename} -> {dest.relative_to(target_root)}")
    for u in event_uploads or []:
        if all(u.uploadid != s.uploadid for s, _ in (event_staged or [])):
            print(f"  timing-file upload not staged: {u.filename}  uploadid={u.uploadid}  "
                  f"(re-run with --stage-event-file, or collect from the server manually)")
    for match, dest in result.staged:
        print(f"  ✓ {match.upload.filename} -> {dest.relative_to(target_root)}  "
              f"(club {match.club_number} {match.club_name}, score {match.score:.2f}{'' if match.verified else ', filename-only'})")
    for u, reason in result.skipped:
        print(f"  - skipped {u.filename}: {reason}")
    if result.unmatched:
        print("\nUNMATCHED (resolve with --map FILE_OR_ID=CLUB, or rename by hand):")
        for m in result.unmatched:
            print(f"  ! {m.upload.filename}  club hint {m.upload.club_name!r} "
                  f"email {m.upload.email or '—'} best={m.score:.2f} runner-up={m.runner_up:.2f}  uploadid={m.upload.uploadid}")
    print(f"\nstaged: {len(result.staged)}  unmatched: {len(result.unmatched)}  skipped: {len(result.skipped)}")
    print(f"reviewed manually? git -C {target_root} status {target_dir}")
