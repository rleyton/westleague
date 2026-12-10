"""
Unit tests for tools/src/utils_config.py

NOTE: utils_config reads .env at import time (the whole suite relies on
this), so the tests below reload the module with a patched dotenv_values
and restore the real state afterwards.
"""
import importlib

import dotenv

import tools.src.utils_config as utils_config


def _reload_with_config(monkeypatch, fake_config):
    """Reload utils_config with dotenv_values patched to return fake_config"""
    monkeypatch.setattr(dotenv, "dotenv_values", lambda path: fake_config)
    importlib.reload(utils_config)


def _restore(monkeypatch):
    """Undo the dotenv patch and reload with the real .env"""
    monkeypatch.undo()
    importlib.reload(utils_config)


class TestEventWorkbook:
    """Tests for the EVENT_WORKBOOK constant"""

    def test_default_is_event_workbook_in_club_submissions(self, monkeypatch):
        """With no EVENT_WORKBOOK override, the workbook is read from the
        event's club-submissions directory"""
        _reload_with_config(
            monkeypatch, {"PROCESS_YEAR": "2026-27", "PROCESS_EVENT": "1"}
        )
        try:
            assert (
                utils_config.EVENT_WORKBOOK
                == "data/2026-27/1/club-submissions/event.xlsx"
            )
        finally:
            _restore(monkeypatch)

    def test_env_override_is_honoured(self, monkeypatch):
        """An explicit EVENT_WORKBOOK in .env wins over the default"""
        _reload_with_config(
            monkeypatch,
            {
                "PROCESS_YEAR": "2026-27",
                "PROCESS_EVENT": "1",
                "EVENT_WORKBOOK": "somewhere/else.xlsx",
            },
        )
        try:
            assert utils_config.EVENT_WORKBOOK == "somewhere/else.xlsx"
        finally:
            _restore(monkeypatch)


class TestGeneratePdf:
    """Tests for the GENERATE_PDF constant"""

    def test_enabled_by_default(self, monkeypatch):
        """PDF generation is on when GENERATE_PDF is not set"""
        _reload_with_config(
            monkeypatch, {"PROCESS_YEAR": "2026-27", "PROCESS_EVENT": "1"}
        )
        try:
            assert utils_config.GENERATE_PDF is True
        finally:
            _restore(monkeypatch)

    def test_false_disables(self, monkeypatch):
        """GENERATE_PDF=false turns PDF generation off"""
        _reload_with_config(
            monkeypatch,
            {
                "PROCESS_YEAR": "2026-27",
                "PROCESS_EVENT": "1",
                "GENERATE_PDF": "false",
            },
        )
        try:
            assert utils_config.GENERATE_PDF is False
        finally:
            _restore(monkeypatch)

    def test_off_variants_and_case_insensitivity(self, monkeypatch):
        """0/no and mixed case are also treated as off; true stays on"""
        for value, expected in [
            ("FALSE", False),
            ("0", False),
            ("no", False),
            (" true ", True),
            ("1", True),
        ]:
            _reload_with_config(
                monkeypatch,
                {
                    "PROCESS_YEAR": "2026-27",
                    "PROCESS_EVENT": "1",
                    "GENERATE_PDF": value,
                },
            )
            try:
                assert utils_config.GENERATE_PDF is expected, value
            finally:
                _restore(monkeypatch)


class TestPdfFooterTimestamp:
    """Tests for the PDF_FOOTER_TIMESTAMP constant"""

    def test_enabled_by_default(self, monkeypatch):
        """The footer timestamp is on when PDF_FOOTER_TIMESTAMP is not set"""
        _reload_with_config(
            monkeypatch, {"PROCESS_YEAR": "2026-27", "PROCESS_EVENT": "1"}
        )
        try:
            assert utils_config.PDF_FOOTER_TIMESTAMP is True
        finally:
            _restore(monkeypatch)

    def test_false_disables(self, monkeypatch):
        """PDF_FOOTER_TIMESTAMP=false drops the footer timestamp"""
        _reload_with_config(
            monkeypatch,
            {
                "PROCESS_YEAR": "2026-27",
                "PROCESS_EVENT": "1",
                "PDF_FOOTER_TIMESTAMP": "false",
            },
        )
        try:
            assert utils_config.PDF_FOOTER_TIMESTAMP is False
        finally:
            _restore(monkeypatch)

    def test_off_variants_and_case_insensitivity(self, monkeypatch):
        """0/no and mixed case are also treated as off; true stays on"""
        for value, expected in [
            ("FALSE", False),
            ("0", False),
            ("no", False),
            (" true ", True),
            ("1", True),
        ]:
            _reload_with_config(
                monkeypatch,
                {
                    "PROCESS_YEAR": "2026-27",
                    "PROCESS_EVENT": "1",
                    "PDF_FOOTER_TIMESTAMP": value,
                },
            )
            try:
                assert utils_config.PDF_FOOTER_TIMESTAMP is expected, value
            finally:
                _restore(monkeypatch)