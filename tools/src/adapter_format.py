import logging
import pathlib

import pandas as pd

from .adapter_html import render_page, render_table, safe_url
from .adapter_index import page_title
from .utils_config import RESULTS_DIR
from .utils_consts import MARKDOWN_DIR, HTML_DIR


def check_dirs_exist(dir: str):
    pathlib.Path(dir + MARKDOWN_DIR).mkdir(parents=True, exist_ok=True)
    pathlib.Path(dir + HTML_DIR).mkdir(parents=True, exist_ok=True)


def _markdown_cell_escape(text: str) -> str:
    for char in ("\\", "[", "]"):
        text = text.replace(char, "\\" + char)
    return text


def dataframe_to_markdown(
    df: pd.DataFrame,
    *,
    index: bool = False,
    index_label: str | None = None,
    na_value: str = "",
    link: tuple[str, str] | None = None,
    columns: dict[str, str] | None = None,
) -> str:
    """Render ``df`` as GitHub-flavoured markdown.

    ``link=(label_col, url_col)`` renders the label column as a markdown
    link to the url column (dropping the url column), mirroring what the
    HTML renderer does. ``columns`` renames headers for display.
    """
    out = df if columns is None else df.rename(
        columns={c: columns.get(str(c), columns.get(c, c)) for c in df.columns}
    )
    if link:
        label_col, url_col = link
        out = out.copy()
        urls = out[url_col]
        names = out[label_col]

        def cell(name, url):
            safe = safe_url(url)
            text = _markdown_cell_escape(str(name))
            return f"[{text}](<{safe}>)" if safe else text

        out[label_col] = [cell(n, u) for n, u in zip(names, urls)]
        out = out.drop(columns=[url_col])
    if na_value is not None:
        out = out.astype(object).where(pd.notna(out), na_value)
        # Render integral floats without the trailing ".0"
        out = out.map(
            lambda v: int(v) if isinstance(v, float) and v.is_integer() else v
        )
    if index and index_label is not None:
        out = out.rename_axis(index=index_label)
    md = out.to_markdown(index=index)
    assert md is not None  # only None when a buffer is passed, which we never do
    return md


def _autolink(df: pd.DataFrame) -> tuple[str, str] | None:
    """Club pages carry a Club name + Website column pair: link the name."""
    if {"Club name", "Website"} <= set(df.columns):
        return ("Club name", "Website")
    return None


def export_results(
    results: pd.DataFrame,
    results_dir: str = RESULTS_DIR,
    base_file_name: str | None = None,
    suffix: str | None = None,
    index: bool = False,
    description: str | None = None,
    back_label: str = "All results",
    columns: dict[str, str] | None = None,
):
    check_dirs_exist(dir=results_dir)
    assert base_file_name is not None and suffix is not None
    stem = base_file_name + suffix
    files = {
        "csv": results_dir + "/" + stem + ".csv",
        "markdown": results_dir + MARKDOWN_DIR + "/" + stem + ".md",
        "html": results_dir + HTML_DIR + "/" + stem + ".html",
    }
    link = _autolink(results)
    footnote = (
        "A = non-binary (competes in the male competition)."
        if "gender" in results.columns and (results["gender"] == "A").any()
        else None
    )
    results.to_csv(files["csv"], index=index)
    md = dataframe_to_markdown(
        results, index=index, link=link, columns=columns
    )
    if footnote:
        md += f"\n\n*{footnote}*"
    pathlib.Path(files["markdown"]).write_text(md, encoding="utf-8")
    title = page_title(stem + ".html")
    html = render_page(
        title=title,
        lede=description,
        body=render_table(results, index=index, link=link, columns=columns),
        back_label=back_label,
        footnote=footnote,
    )
    pathlib.Path(files["html"]).write_text(html, encoding="utf-8")

    logging.debug(
        "wrote %s, %s, %s", files["csv"], files["markdown"], files["html"]
    )

    return files


def get_html(data):
    return data["html"].split("/")[-1:][0]
