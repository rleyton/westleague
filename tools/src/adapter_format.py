import logging
import pathlib

import pandas as pd

from .adapter_html import render_page, render_table
from .adapter_index import page_title
from .utils_config import RESULTS_DIR
from .utils_consts import MARKDOWN_DIR, HTML_DIR


def check_dirs_exist(dir: str):
    pathlib.Path(dir + MARKDOWN_DIR).mkdir(parents=True, exist_ok=True)
    pathlib.Path(dir + HTML_DIR).mkdir(parents=True, exist_ok=True)


def export_results(
    results: pd.DataFrame,
    results_dir: str = RESULTS_DIR,
    base_file_name: str | None = None,
    suffix: str | None = None,
    index: bool = False,
):
    check_dirs_exist(dir=results_dir)
    assert base_file_name is not None and suffix is not None
    stem = base_file_name + suffix
    files = {
        "csv": results_dir + "/" + stem + ".csv",
        "markdown": results_dir + MARKDOWN_DIR + "/" + stem + ".md",
        "html": results_dir + HTML_DIR + "/" + stem + ".html",
    }
    results.to_csv(files["csv"], index=index)
    results.to_markdown(files["markdown"], index=index)
    title = page_title(stem + ".html")
    html = render_page(
        title=title,
        body=render_table(results, index=index),
    )
    pathlib.Path(files["html"]).write_text(html, encoding="utf-8")

    logging.debug(
        "wrote %s, %s, %s", files["csv"], files["markdown"], files["html"]
    )

    return files


def get_html(data):
    return data["html"].split("/")[-1:][0]
