"""
Unit tests for tools/src/adapter_pdf.py

pdfkit is mocked throughout: these tests exercise the adapter's own logic
(temp files, pypdf merging, output paths) without needing a
wkhtmltopdf-compatible binary.
"""
from pathlib import Path
from unittest.mock import patch

from pypdf import PdfReader, PdfWriter

from tools.src import adapter_pdf


def _write_pdf(path, pages=1):
    """Write a small valid PDF to path, using pypdf"""
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=100, height=100)
    with open(path, "wb") as f:
        writer.write(f)


def _fake_from_file(html, output, options=None):
    """Stand-in for pdfkit.from_file: writes a one-page PDF to output"""
    _write_pdf(output, pages=1)


def _fake_from_file_with_metadata(html, output, options=None):
    """Stand-in for pdfkit.from_file: writes a one-page PDF stamped with
    time-varying /CreationDate//ModDate, as wkhtmltopdf does"""
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.add_metadata(
        {
            "/CreationDate": "D:20261210113011+00'00'",
            "/ModDate": "D:20261210113011+00'00'",
        }
    )
    with open(output, "wb") as f:
        writer.write(f)


class TestGetOptions:
    """Tests for get_options function"""

    def test_returns_pdf_options_with_header_and_footer(self, monkeypatch):
        """Should build wkhtmltopdf options carrying the header and a
        timestamped footer (the timestamp is pinned on explicitly — the
        ambient .env must not leak in; CI runs with it off)"""
        monkeypatch.setattr(adapter_pdf, "PDF_FOOTER_TIMESTAMP", True)
        options = adapter_pdf.get_options(header="Test header")

        assert options["page-size"] == "A4"
        assert options["encoding"] == "UTF-8"
        assert options["header-center"] == "Test header"
        assert options["footer-center"].startswith("updated: ")
        assert options["no-outline"] is None

    def test_footer_timestamp_can_be_excluded(self, monkeypatch):
        """With PDF_FOOTER_TIMESTAMP off, the footer carries no timestamp"""
        monkeypatch.setattr(adapter_pdf, "PDF_FOOTER_TIMESTAMP", False)
        options = adapter_pdf.get_options(header="Test header")

        assert options["footer-center"] == "latest at: results.westleague.org.uk"


class TestDoHtmlToPdf:
    """Tests for do_html_to_pdf function"""

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_calls_pdfkit_with_str_output(self, mock_pdfkit):
        """Should pass the html input and str output path to pdfkit"""
        adapter_pdf.do_html_to_pdf(
            file="out.pdf", html="in.html", summary="Summary"
        )

        mock_pdfkit.from_file.assert_called_once()
        args = mock_pdfkit.from_file.call_args.args
        assert args[0] == "in.html"
        assert args[1] == "out.pdf"
        assert mock_pdfkit.from_file.call_args.kwargs["options"]["header-center"] == (
            "Summary"
        )

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_uses_name_of_file_like_object(self, mock_pdfkit):
        """Should use .name when given a file-like object (eg. NamedTemporaryFile)"""

        class FakeTmpFile:
            name = "tmp-out.pdf"

        adapter_pdf.do_html_to_pdf(
            file=FakeTmpFile(), html="in.html", summary="Summary"
        )

        assert mock_pdfkit.from_file.call_args.args[1] == "tmp-out.pdf"


class TestGeneratePdf:
    """Tests for generate_pdf function"""

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_merges_results_and_team_pdfs(self, mock_pdfkit, tmp_path, monkeypatch):
        """Should merge the results and team PDFs into one output file"""
        (tmp_path / "pdf").mkdir()
        monkeypatch.setattr(adapter_pdf, "RESULTS_DIR", str(tmp_path))
        mock_pdfkit.from_file.side_effect = _fake_from_file

        output = adapter_pdf.generate_pdf(
            ageCat="U12",
            gender="M",
            resultshtml="results.html",
            teamhtml="team.html",
            prefix="2026-27, Event #1 ",
        )

        assert output == str(tmp_path) + "/pdf/U12-M.pdf"
        assert Path(output).is_file()
        # one page from the results PDF + one from the team PDF
        assert len(PdfReader(output).pages) == 2

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_prefix_defaults_to_empty(self, mock_pdfkit, tmp_path, monkeypatch):
        """Should build the summary headers without a prefix when none given"""
        (tmp_path / "pdf").mkdir()
        monkeypatch.setattr(adapter_pdf, "RESULTS_DIR", str(tmp_path))
        mock_pdfkit.from_file.side_effect = _fake_from_file

        adapter_pdf.generate_pdf(
            ageCat="U12",
            gender="F",
            resultshtml="results.html",
            teamhtml="team.html",
        )

        headers = [
            call.kwargs["options"]["header-center"]
            for call in mock_pdfkit.from_file.call_args_list
        ]
        assert headers == [
            "U12 female - race results",
            "U12 female - team results",
        ]


class TestGenerateSinglePdf:
    """Tests for generate_single_pdf function"""

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_writes_single_pdf(self, mock_pdfkit, tmp_path, monkeypatch):
        """Should write one PDF at RESULTS_DIR/pdf/{filename}.pdf"""
        (tmp_path / "pdf").mkdir()
        monkeypatch.setattr(adapter_pdf, "RESULTS_DIR", str(tmp_path))
        mock_pdfkit.from_file.side_effect = _fake_from_file

        output = adapter_pdf.generate_single_pdf(
            filename="volunteers", html="volunteers.html", summary="Volunteers"
        )

        assert output == str(tmp_path) + "/pdf/volunteers.pdf"
        assert Path(output).is_file()
        mock_pdfkit.from_file.assert_called_once()

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_strips_time_varying_metadata(self, mock_pdfkit, tmp_path, monkeypatch):
        """The output must not carry wkhtmltopdf's /CreationDate//ModDate, so
        regeneration is byte-identical"""
        (tmp_path / "pdf").mkdir()
        monkeypatch.setattr(adapter_pdf, "RESULTS_DIR", str(tmp_path))
        mock_pdfkit.from_file.side_effect = _fake_from_file_with_metadata

        output = adapter_pdf.generate_single_pdf(
            filename="volunteers", html="volunteers.html", summary="Volunteers"
        )

        raw = Path(output).read_bytes()
        assert b"/CreationDate" not in raw
        assert b"/ModDate" not in raw
        assert len(PdfReader(output).pages) == 1


class TestCombinedPdf:
    """Tests for combined_pdf function"""

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_combines_summary_and_pdf_pages(self, mock_pdfkit, tmp_path):
        """Should put the summary page first, then all the given PDFs"""
        mock_pdfkit.from_string.side_effect = (
            lambda input, output_path: _write_pdf(output_path, pages=1)
        )
        pdf_one = tmp_path / "a.pdf"
        pdf_two = tmp_path / "b.pdf"
        _write_pdf(pdf_one, pages=1)
        _write_pdf(pdf_two, pages=2)
        target = tmp_path / "out.pdf"

        adapter_pdf.combined_pdf(
            pdf_list=[str(pdf_one), str(pdf_two)],
            summary="<p>Summary</p>",
            target=str(target),
        )

        assert len(PdfReader(str(target)).pages) == 1 + 1 + 2

    @patch("tools.src.adapter_pdf.pdfkit")
    def test_summary_none_skips_summary_page(self, mock_pdfkit, tmp_path):
        """Should not render a summary page when summary is None"""
        pdf_one = tmp_path / "a.pdf"
        _write_pdf(pdf_one, pages=1)
        target = tmp_path / "out.pdf"

        adapter_pdf.combined_pdf(
            pdf_list=[str(pdf_one)], summary=None, target=str(target)
        )

        assert len(PdfReader(str(target)).pages) == 1
        mock_pdfkit.from_string.assert_not_called()