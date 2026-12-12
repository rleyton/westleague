"""Self-contained HTML rendering for generated results pages.

Every HTML artefact the pipeline emits is produced here — a complete,
standalone document with its own inline CSS. No external assets, no
JavaScript, no timestamps: the output is deterministic for identical input
and safe for wkhtmltopdf (which is conservative about CSS).
"""

from html import escape

import pandas as pd

LEAGUE_NAME = "West District XC League"
LEAGUE_URL = "https://westleague.org.uk/"
RESULTS_URL = "https://results.westleague.org.uk/"

# Literal colours (no CSS variables): wkhtmltopdf's patched Qt WebKit does
# not support var(), and the design must survive PDF rendering unchanged.
_CSS = """\
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
    Helvetica, Arial, sans-serif;
  color: #1c2733;
  background: #eef1f5;
  line-height: 1.45;
}
.container { max-width: 72rem; margin: 0 auto; padding: 0 1rem; }
.site-header { background: #14324f; border-bottom: 4px solid #c9a227; }
.site-header .container { padding: 0.55rem 1rem; }
.brand { color: #ffffff; text-decoration: none; font-weight: 700;
  letter-spacing: 0.02em; }
.brand:hover { text-decoration: underline; }
.tagline { color: #c9a227; font-size: 0.8rem; margin-left: 0.6rem;
  letter-spacing: 0.06em; text-transform: uppercase; }
h1 { color: #14324f; font-size: 1.45rem; margin: 1.1rem 0 0.7rem; }
h2 { color: #14324f; font-size: 1.05rem; margin: 1.4rem 0 0.4rem;
  border-bottom: 2px solid #c9a227; padding-bottom: 0.2rem; }
.lede { color: #5a6a7d; margin: -0.35rem 0 1rem; }
.table-wrap { overflow-x: auto; background: #ffffff;
  border: 1px solid #dbe2ea; border-radius: 6px;
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.08); }
table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
th, td { padding: 0.4rem 0.7rem; text-align: left; overflow-wrap: break-word; }
thead th { background: #14324f; color: #ffffff; font-size: 0.8rem;
  letter-spacing: 0.04em; text-transform: uppercase; white-space: nowrap; }
tbody tr:nth-child(even) { background: #f3f6fa; }
tbody tr { border-bottom: 1px solid #dbe2ea; }
tbody tr:last-child { border-bottom: none; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.link-list { list-style: none; padding: 0; margin: 0.25rem 0 1rem;
  columns: 2; column-gap: 2rem; }
.link-list li { break-inside: avoid; margin: 0.25rem 0;
  background: #ffffff; border: 1px solid #dbe2ea; border-radius: 6px; }
.link-list a { display: block; padding: 0.4rem 0.7rem; text-decoration: none;
  color: #0b5cad; }
.link-list a:hover { text-decoration: underline; background: #f3f6fa; }
a { color: #0b5cad; }
a:focus-visible { outline: 3px solid #c9a227; outline-offset: 2px; }
.back { margin: 1.25rem 0 1.5rem; font-size: 0.9rem; }
.note { color: #5a6a7d; font-size: 0.85rem; margin: 0.6rem 0 0; font-style: italic; }
.site-footer { border-top: 1px solid #dbe2ea; background: #ffffff;
  color: #5a6a7d; font-size: 0.85rem; }
.site-footer .container { padding: 0.8rem 1rem; }
@media print {
  body { background: #ffffff; font-size: 10px; }
  .site-header { background: #ffffff; border-bottom: 2px solid #000000; }
  .brand { color: #000000; }
  .tagline { color: #000000; }
  .container { max-width: none; padding: 0; }
  .table-wrap { border: none; box-shadow: none; overflow: visible; }
  table { font-size: 0.68rem; }
  th, td { padding: 0.15rem 0.3rem; overflow-wrap: anywhere; }
  thead th { white-space: normal; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  .back { display: none; }
  a { color: #000000; text-decoration: none; }
}
.table-wrap.compact table { font-size: 0.7rem; table-layout: fixed; width: 100%; }
.table-wrap.compact thead th { font-size: 0.6rem; padding: 0.25rem 0.2rem; white-space: normal; }
.table-wrap.compact th, .table-wrap.compact td { padding: 0.22rem 0.3rem; overflow-wrap: anywhere; }
@media print {
  .table-wrap.compact table { font-size: 0.62rem; }
}
@media (max-width: 40rem) {
  .link-list { columns: 1; }
}
"""


def render_page(
    *,
    title: str,
    body: str,
    lede: str | None = None,
    back_href: str | None = "index.html",
    back_label: str = "All results",
    footnote: str | None = None,
) -> str:
    """Render a complete, standalone HTML document."""
    back = (
        f'<p class="back"><a href="{escape(back_href, quote=True)}">'
        f"&larr; {escape(back_label)}</a></p>"
        if back_href
        else ""
    )
    lede_html = f'<p class="lede">{escape(lede)}</p>\n' if lede else ""
    note_html = f'<p class="note">{escape(footnote)}</p>\n' if footnote else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · {LEAGUE_NAME}</title>
<style>
{_CSS}</style>
</head>
<body>
<header class="site-header"><div class="container"><a class="brand" href="{LEAGUE_URL}">{LEAGUE_NAME}</a><span class="tagline">Results</span></div></header>
<main class="container">
<h1>{escape(title)}</h1>
{lede_html}{body}
{note_html}{back}
</main>
<footer class="site-footer"><div class="container">Results are provisional until all team submissions are received &middot; <a href="{LEAGUE_URL}">westleague.org.uk</a> &middot; <a href="{RESULTS_URL}">results.westleague.org.uk</a></div></footer>
</body>
</html>
"""


def _format_cell(value: object, na_value: str) -> str:
    if value is None:
        return na_value
    try:
        if pd.isna(value):  # type: ignore[arg-type]
            return na_value
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def safe_url(url: object) -> str | None:
    """Return the URL if it is http(s), else None (never trust raw markup)."""
    if isinstance(url, str):
        candidate = url.strip()
        if candidate.lower().startswith(("http://", "https://")):
            return candidate
    return None


def render_table(
    df: pd.DataFrame,
    *,
    index: bool = False,
    index_label: str | None = None,
    na_value: str = "",
    link: tuple[str, str] | None = None,
    columns: dict[str, str] | None = None,
) -> str:
    """Render a DataFrame as an accessible, self-contained table.

    ``link=(label_col, url_col)`` renders label cells as external links and
    omits the url column. ``columns`` renames column headers for display
    only (the DataFrame itself is untouched).
    """
    shown = [c for c in df.columns if not (link and c == link[1])]
    columns = columns or {}
    labels = {c: columns.get(str(c), columns.get(c, c)) for c in shown}
    numeric = {
        col: pd.api.types.is_numeric_dtype(df[col]) for col in shown
    }
    compact = (len(shown) + (1 if index else 0)) > 12

    def cell_breaks(text: str) -> str:
        # allow a line break after a colon so "SENIOR:M" wraps cleanly
        return text.replace(":", ":\u200b") if compact else text

    colgroup = ""
    if compact and index:
        # leading row-header column and first data column get fixed widths;
        # the rest share what's left equally
        colgroup = (
            '<colgroup><col style="width:3rem"><col style="width:8rem">'
            + "".join('<col>' for _ in shown[1:])
            + "</colgroup>"
        )
    elif compact:
        colgroup = "<colgroup>" + "".join("<col>" for _ in shown) + "</colgroup>"

    head = [
        '<div class="table-wrap compact"><table>'
        if compact
        else '<div class="table-wrap"><table>',
        colgroup,
        "<thead><tr>",
    ]
    if index:
        head.append(f'<th scope="col">{escape(index_label or "")}</th>')
    for col in shown:
        cls = ' class="num"' if numeric[col] else ""
        head.append(
            f'<th scope="col"{cls}>{cell_breaks(escape(str(labels[col])))}</th>'
        )
    head.append("</tr></thead><tbody>")

    rows = []
    for row_label, row in df.iterrows():
        cells = ["<tr>"]
        if index:
            cells.append(
                f'<th scope="row">{escape(_format_cell(row_label, na_value))}</th>'
            )
        for col in shown:
            cls = ' class="num"' if numeric[col] else ""
            if link and col == link[0]:
                url = safe_url(row[link[1]])
                text = escape(_format_cell(row[col], na_value))
                if url:
                    cells.append(
                        f'<td><a href="{escape(url, quote=True)}" '
                        f'target="_blank" rel="noopener noreferrer">{text}</a></td>'
                    )
                else:
                    cells.append(f"<td>{text}</td>")
                continue
            cells.append(
                f"<td{cls}>{escape(_format_cell(row[col], na_value))}</td>"
            )
        cells.append("</tr>")
        rows.append("".join(cells))

    tail = ["</tbody></table></div>"]
    return "".join(head) + "".join(rows) + "".join(tail)
