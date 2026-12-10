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