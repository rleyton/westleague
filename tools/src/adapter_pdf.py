import datetime
import logging
import pdfkit
import tempfile
from pypdf import PdfWriter, PdfReader
from .utils_config import RESULTS_DIR, PDF_FOOTER_TIMESTAMP
from .utils_consts import PDF_DIR, GENDER_COMPETITION_MAP


def get_options(header):
    footer = "latest at: results.westleague.org.uk"
    if PDF_FOOTER_TIMESTAMP:
        dt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        footer = f"updated: {dt}, {footer}"
    return {
        "page-size": "A4",
        "margin-top": "0.9in",
        "margin-right": "0.9in",
        "margin-bottom": "0.9in",
        "margin-left": "0.9in",
        "encoding": "UTF-8",
        # Render with print CSS so tables shrink to page width instead of
        # clipping at the simulated screen width.
        "print-media-type": True,
        "header-center": f"{header}",
        "footer-center": footer,
        "custom-header": [("Accept-Encoding", "gzip")],
        "no-outline": None,
    }


def do_html_to_pdf(file, html, summary):
    if type(file) is str:
        filename = file
    else:
        filename = file.name

    pdfkit.from_file(html, filename, options=get_options(header=summary))


def generate_pdf(ageCat, gender, resultshtml, teamhtml, prefix=None):
    gender_full = GENDER_COMPETITION_MAP[gender]
    output_file = RESULTS_DIR + PDF_DIR + f"/{ageCat}-{gender}.pdf"
    result_file = tempfile.NamedTemporaryFile(
        suffix=".pdf",
    )
    team_file = tempfile.NamedTemporaryFile(
        suffix=".pdf",
    )
    if prefix is None:
        prefix = ""

    do_html_to_pdf(
        file=result_file,
        html=resultshtml,
        summary=f"{prefix}{ageCat} {gender_full} - race results",
    )
    do_html_to_pdf(
        file=team_file,
        html=teamhtml,
        summary=f"{prefix}{ageCat} {gender_full} - team results",
    )

    writer = PdfWriter()
    for file in [result_file, team_file]:
        reader = PdfReader(file.name)
        for page in reader.pages:
            writer.add_page(page)

    with open(output_file, "wb") as f:
        writer.write(f)

    logging.debug("wrote %s", output_file)
    return output_file


def generate_single_pdf(filename, html, summary=None):
    output_file = RESULTS_DIR + PDF_DIR + "/" + filename + ".pdf"

    # wkhtmltopdf stamps its own time-varying /CreationDate//ModDate into
    # the file it writes, which breaks byte-identical regeneration; re-merge
    # the pages through pypdf (as generate_pdf does) so the output carries no
    # document metadata.
    rendered_file = tempfile.NamedTemporaryFile(suffix=".pdf")
    do_html_to_pdf(file=rendered_file, html=html, summary=summary)

    writer = PdfWriter()
    reader = PdfReader(rendered_file.name)
    for page in reader.pages:
        writer.add_page(page)

    with open(output_file, "wb") as f:
        writer.write(f)

    logging.debug("wrote %s", output_file)
    return output_file


def combined_pdf(pdf_list, summary, target):
    writer = PdfWriter()
    summary_file = tempfile.NamedTemporaryFile(suffix=".pdf")

    if summary is not None:
        pdfkit.from_string(input=summary, output_path=summary_file.name)
        reader = PdfReader(summary_file.name)
        for page in reader.pages:
            writer.add_page(page)
    for pdf in pdf_list:
        reader = PdfReader(pdf)
        for page in reader.pages:
            writer.add_page(page)

    with open(target, "wb") as f:
        writer.write(f)

    logging.debug("wrote %s", target)
