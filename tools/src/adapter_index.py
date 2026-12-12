"""Builders for the two index pages (event results, league standings).

Both indexes are emitted twice from the same section model: once as HTML
(human browsing on results.westleague.org.uk) and once as markdown (so the
page renders on github.com, like the per-page ``markdown/`` files and the
CSV view). Filenames are stable; link text is human-friendly.
"""

import re
from dataclasses import dataclass, field
from html import escape

from .adapter_html import render_page

# Canonical running order for competitions in the standings index.
COMPETITION_ORDER = ["U12", "U14", "U16", "U18", "U20", "SENIOR", "MASTER", "OVERALL"]

_GENDER_WORD = {"male": "Male", "female": "Female", "M": "Male", "F": "Female"}

_RACE_EVENT = re.compile(r"^(?P<race>.+)\.event\.results$")
_AGE_TEAM = re.compile(
    r"^(?P<race>.+)\.(?P<comp>[A-Za-z0-9]+)\.(?P<gender>male|female)"
    r"\.(?P<kind>agecat|team)\.results$"
)
_STANDING = re.compile(r"^(?P<comp>[A-Za-z0-9]+)_(?P<gender>M|F)\.team\.standings$")
_EXTRA_LABELS = {
    "missingTeamSubmissions": "Teams yet to submit",
    "volunteers": "Volunteers",
    "club_position_summary": "Club position summary",
    "by_club": "Participation by club",
    "by_gender": "Participation by gender",
    "by_competition": "Participation by competition",
    "by_competition_gender": "Participation by competition and gender",
}


def _pretty_race(race: str) -> str:
    return race.replace("_", " ")


def _stem(filename: str) -> str:
    return filename[: -len(".html")] if filename.endswith(".html") else filename


def _md_name(filename: str) -> str:
    return _stem(filename) + ".md"


@dataclass
class IndexSection:
    heading: str
    links: list[tuple[str, str]] = field(default_factory=list)  # (filename, label)

    def add(self, filename: str, label: str) -> None:
        self.links.append((filename, label))


def page_title(filename: str) -> str:
    """Human-readable title for a generated page, from its filename."""
    stem = _stem(filename)
    if stem in _EXTRA_LABELS:
        return _EXTRA_LABELS[stem]
    match = _RACE_EVENT.match(stem)
    if match:
        return f"{_pretty_race(match['race'])} — event results"
    match = _AGE_TEAM.match(stem)
    if match:
        kind = "age category" if match["kind"] == "agecat" else "team results"
        return (
            f"{_pretty_race(match['race'])} — "
            f"{match['comp']} {_GENDER_WORD[match['gender']]} {kind}"
        )
    match = _STANDING.match(stem)
    if match:
        return f"{match['comp']} {_GENDER_WORD[match['gender']]} — league standings"
    return stem.replace("_", " ")


def build_event_sections(entries: list[dict]) -> list[IndexSection]:
    """Group event-index entries (dicts with a ``results`` filename) by race."""
    sections: dict[str, IndexSection] = {}
    other: list[tuple[str, str]] = []

    def section_for(name: str) -> IndexSection:
        if name not in sections:
            sections[name] = IndexSection(_pretty_race(name))
        return sections[name]

    for entry in entries:
        filename = entry["results"]
        stem = _stem(filename)
        if _RACE_EVENT.match(stem) or _AGE_TEAM.match(stem):
            match = _RACE_EVENT.match(stem) or _AGE_TEAM.match(stem)
            assert match is not None
            if _RACE_EVENT.match(stem):
                label = "All results"
            else:
                kind = "age category" if match["kind"] == "agecat" else "team results"
                label = (
                    f"{match['comp']} {_GENDER_WORD[match['gender']]} — {kind}"
                )
            section_for(match["race"]).add(filename, label)
        else:
            other.append((filename, _EXTRA_LABELS.get(stem, stem)))

    ordered = list(sections.values())
    if other:
        ordered.append(IndexSection("Other", other))
    return ordered


def build_standings_sections(
    entries: list[dict], summary_files: list[str]
) -> list[IndexSection]:
    """Group standings entries by competition (racing order) plus a
    Summaries section for the club summary and breakout pages."""
    by_comp: dict[str, IndexSection] = {}
    for entry in entries:
        filename = entry["results"]
        match = _STANDING.match(_stem(filename))
        if not match:
            continue
        comp = match["comp"]
        label = f"{_GENDER_WORD[match['gender']]} standings"
        by_comp.setdefault(comp, IndexSection(comp)).add(filename, label)

    ordered = [by_comp[c] for c in COMPETITION_ORDER if c in by_comp]
    ordered.extend(by_comp[c] for c in sorted(by_comp) if c not in COMPETITION_ORDER)

    if summary_files:
        section = IndexSection("Summaries")
        for filename in summary_files:
            section.add(filename, _EXTRA_LABELS.get(_stem(filename), _stem(filename)))
        ordered.append(section)
    return ordered


def _site_url(kind: str, season: str, event: str | None) -> str:
    base = "https://results.westleague.org.uk/results/provisional"
    if kind == "event":
        return f"{base}/{season}/{event}/html/"
    return f"{base}/{season}/teamStandings/html/"


def render_index_html(
    *,
    title: str,
    lede: str,
    sections: list[IndexSection],
) -> str:
    parts = [f'<p class="lede">{escape(lede)}</p>']
    for section in sections:
        parts.append(f"<h2>{escape(section.heading)}</h2>")
        parts.append('<ul class="link-list">')
        for filename, label in section.links:
            href = escape(filename, quote=True)
            parts.append(
                f'<li><a href="{href}">{escape(label)}</a></li>'
            )
        parts.append("</ul>")
    return render_page(
        title=title,
        body="\n".join(parts),
        back_href=None,
    )


def render_index_markdown(
    *,
    title: str,
    lede: str,
    sections: list[IndexSection],
    site_url: str,
) -> str:
    lines = [f"# {title}", "", lede, ""]
    for section in sections:
        lines.append(f"## {section.heading}")
        lines.append("")
        for filename, label in section.links:
            lines.append(f"- [{label}]({_md_name(filename)})")
        lines.append("")
    lines.append(
        f"Rendered pages (GitHub Pages): [{site_url}]({site_url})"
    )
    lines.append("")
    return "\n".join(lines)
