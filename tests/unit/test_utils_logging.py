"""Unit tests for tools/src/utils_logging.py"""
import logging

import pytest

from tools.src import utils_logging
from tools.src.utils_logging import Step, error_count, init_logging


@pytest.fixture(autouse=True)
def reset_logging():
    """init_logging mutates the root logger; restore it after each test."""
    root = logging.getLogger()
    old_handlers = root.handlers[:]
    old_level = root.level
    yield
    root.handlers = old_handlers
    root.setLevel(old_level)
    utils_logging._error_counter.errors = 0


def test_init_logging_defaults_to_info(monkeypatch):
    monkeypatch.delenv("LOG_LEVEL", raising=False)
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    assert root.level == logging.INFO


def test_init_logging_honours_log_level(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    assert root.level == logging.DEBUG


def test_init_logging_formats_output(monkeypatch, capsys):
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    logging.info("hello %s", "world")
    assert capsys.readouterr().err == "INFO: hello world\n"


def test_error_count_tracks_errors_only():
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    logging.info("fine")
    logging.warning("careful")
    assert error_count() == 0
    logging.error("broken")
    logging.error("worse")
    assert error_count() == 2


def test_exit_if_errors_raises_when_errors_logged():
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    logging.error("boom")
    with pytest.raises(SystemExit):
        utils_logging.exit_if_errors()


def test_exit_if_errors_passes_without_errors():
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    utils_logging.exit_if_errors()  # must not raise


def test_step_logs_banner_and_elapsed(capsys):
    root = logging.getLogger()
    root.handlers = []
    init_logging()
    step = Step("Do things", "some detail")
    out = capsys.readouterr().err
    assert "==> Do things (some detail)" in out
    step.done("3 files")
    out = capsys.readouterr().err
    assert "==> Do things done in" in out
    assert "3 files" in out
