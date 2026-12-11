"""
Unit tests for tools/src/ci_control.py — the ci-control.toml exclusion list
and the Season/Event target resolution used by the results-generation CI
workflow.
"""

import json
import logging
import subprocess

import pytest

from tools.src.ci_control import (
    CiControlError,
    EventTarget,
    _changed_files_from_git,
    github_output_lines,
    is_excluded,
    load_exclusions,
    main,
    resolve_targets,
    targets_from_changed_files,
)


def _write_control(tmp_path, content):
    control = tmp_path / "ci-control.toml"
    control.write_text(content, encoding="utf-8")
    return control


class TestLoadExclusions:
    def test_whole_season_entry(self, tmp_path):
        control = _write_control(tmp_path, '[[exclude]]\nseason = "2022-23"\n')
        assert load_exclusions(control) == {"2022-23": None}

    def test_event_level_entry(self, tmp_path):
        control = _write_control(
            tmp_path, '[[exclude]]\nseason = "2025-26"\nevents = [1, "2"]\n'
        )
        # Integers and strings normalise to the same event id
        assert load_exclusions(control) == {"2025-26": {"1", "2"}}

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(CiControlError, match="not found"):
            load_exclusions(tmp_path / "absent.toml")

    def test_malformed_toml_raises(self, tmp_path):
        control = _write_control(tmp_path, "this is = = not toml\n")
        with pytest.raises(CiControlError, match="not valid TOML"):
            load_exclusions(control)

    def test_entry_without_season_raises(self, tmp_path):
        control = _write_control(tmp_path, "[[exclude]]\nevents = [1]\n")
        with pytest.raises(CiControlError, match="season"):
            load_exclusions(control)

    def test_no_entries_processes_nothing_excluded(self, tmp_path):
        control = _write_control(tmp_path, "# nothing excluded yet\n")
        assert load_exclusions(control) == {}

    def test_unknown_keys_ignored(self, tmp_path):
        control = _write_control(
            tmp_path, '[[exclude]]\nseason = "2022-23"\nnote = "archived"\n'
        )
        assert load_exclusions(control) == {"2022-23": None}

    def test_exclude_must_be_an_array(self, tmp_path):
        control = _write_control(tmp_path, 'exclude = "not-an-array"\n')
        with pytest.raises(CiControlError, match="array"):
            load_exclusions(control)

    def test_events_must_be_a_list(self, tmp_path):
        control = _write_control(tmp_path, '[[exclude]]\nseason = "2025-26"\nevents = 5\n')
        with pytest.raises(CiControlError, match="list"):
            load_exclusions(control)


class TestChangedFilesFromGit:
    """The --before/--after push-diff path. git itself is monkeypatched."""

    def _fake_git(self, monkeypatch, returncode, stdout="", stderr=""):
        def _run(cmd, **kwargs):
            assert cmd[:3] == ["git", "diff", "--name-only"]
            return subprocess.CompletedProcess(
                args=cmd, returncode=returncode, stdout=stdout, stderr=stderr
            )

        monkeypatch.setattr(subprocess, "run", _run)

    def test_diff_output_parsed(self, monkeypatch):
        self._fake_git(
            monkeypatch,
            0,
            stdout="data/2026-27/2/club-submissions/3.brr.xlsx\nREADME.md\n",
        )
        assert _changed_files_from_git("abc123", "def456") == [
            "data/2026-27/2/club-submissions/3.brr.xlsx",
            "README.md",
        ]

    def test_git_failure_raises(self, monkeypatch):
        self._fake_git(monkeypatch, 128, stderr="fatal: bad revision 'nope'")
        with pytest.raises(CiControlError, match="git diff"):
            _changed_files_from_git("abc123", "nope")


class TestIsExcluded:
    exclusions = {"2022-23": None, "2025-26": {"2"}}

    def test_whole_season_excluded(self):
        assert is_excluded(self.exclusions, "2022-23", "1")

    def test_listed_event_excluded(self):
        assert is_excluded(self.exclusions, "2025-26", "2")

    def test_unlisted_event_in_partly_excluded_season_passes(self):
        assert not is_excluded(self.exclusions, "2025-26", "1")

    def test_unlisted_season_passes(self):
        assert not is_excluded(self.exclusions, "2026-27", "1")


class TestTargetsFromChangedFiles:
    def test_submissions_path_resolves(self):
        changed = ["data/2026-27/2/club-submissions/3.brr.xlsx"]
        assert targets_from_changed_files(changed) == [
            EventTarget(season="2026-27", event="2")
        ]

    def test_adjustments_path_resolves(self):
        changed = ["data/adjustments/2026-27/2/U12_Boys.adjustments.csv"]
        assert targets_from_changed_files(changed) == [
            EventTarget(season="2026-27", event="2")
        ]

    def test_unrelated_paths_ignored(self):
        # Including the ingested CSVs and results tree a CI results commit
        # contains — they must not resolve to a target (loop avoidance at
        # resolver level)
        changed = [
            "README.md",
            "results/provisional/2026-27/2/meta.json",
            "data/2026-27/2/U12_Boys.times.csv",
            "data/2026-27/2/club-parsed/3.U12_Boys.csv",
        ]
        assert targets_from_changed_files(changed) == []

    def test_duplicates_collapse_and_sort(self):
        changed = [
            "data/2026-27/10/club-submissions/event.xlsx",
            "data/adjustments/2026-27/2/U14_Girls.adjustments.csv",
            "data/2026-27/2/club-submissions/17.calderglen.xlsx",
        ]
        targets = targets_from_changed_files(changed)
        # Numeric event order: 2 before 10
        assert [target.event for target in targets] == ["2", "10"]

    def test_blank_lines_ignored(self):
        assert targets_from_changed_files(["", "  "]) == []


class TestResolveTargets:
    def test_excluded_targets_drop(self):
        exclusions = {"2025-26": None}
        candidates = [
            EventTarget(season="2025-26", event="1"),
            EventTarget(season="2026-27", event="1"),
        ]
        assert resolve_targets(exclusions, candidates) == [
            EventTarget(season="2026-27", event="1")
        ]

    def test_permissive_default_keeps_everything_unlisted(self):
        candidates = [EventTarget(season="2026-27", event="1")]
        assert resolve_targets({}, candidates) == candidates


class TestGithubOutputLines:
    def test_skip_when_no_targets(self):
        lines = github_output_lines([])
        assert "skip=true" in lines
        assert "count=0" in lines
        assert "targets=[]" in lines

    def test_single_target_convenience_keys(self):
        lines = github_output_lines([EventTarget(season="2026-27", event="2")])
        assert "skip=false" in lines
        assert "season=2026-27" in lines
        assert "event=2" in lines
        targets_json = next(
            line.removeprefix("targets=") for line in lines if line.startswith("targets=")
        )
        assert json.loads(targets_json) == [{"season": "2026-27", "event": "2"}]

    def test_multiple_targets_have_no_convenience_keys(self):
        targets = [
            EventTarget(season="2026-27", event="1"),
            EventTarget(season="2026-27", event="2"),
        ]
        lines = github_output_lines(targets)
        assert not any(line.startswith("season=") for line in lines)
        assert "count=2" in lines


class TestMain:
    def test_dispatch_mode_resolves_target(self, tmp_path, caplog):
        caplog.set_level(logging.INFO)
        control = _write_control(tmp_path, '[[exclude]]\nseason = "2022-23"\n')
        result = main(
            ["--season", "2026-27", "--event", "2", "--control", str(control)]
        )
        assert result == 0
        assert "season=2026-27 event=2" in caplog.text

    def test_excluded_dispatch_is_a_quiet_skip(self, tmp_path, caplog):
        caplog.set_level(logging.INFO)
        control = _write_control(tmp_path, '[[exclude]]\nseason = "2022-23"\n')
        result = main(
            ["--season", "2022-23", "--event", "1", "--control", str(control)]
        )
        assert result == 0
        assert "skip" in caplog.text

    def test_changed_files_mode(self, tmp_path):
        control = _write_control(tmp_path, "# nothing excluded\n")
        changed = tmp_path / "changed.txt"
        changed.write_text("data/2026-27/2/club-submissions/3.brr.xlsx\n", encoding="utf-8")
        assert (
            main(["--changed-files", str(changed), "--control", str(control)]) == 0
        )

    def test_missing_control_file_fails_loudly(self, tmp_path, caplog):
        result = main(
            [
                "--season",
                "2026-27",
                "--event",
                "1",
                "--control",
                str(tmp_path / "absent.toml"),
            ]
        )
        assert result == 1
        assert "not found" in caplog.text

    def test_season_without_event_is_an_error(self, tmp_path, caplog):
        control = _write_control(tmp_path, "# nothing excluded\n")
        assert main(["--season", "2026-27", "--control", str(control)]) == 1
        assert "together" in caplog.text

    def test_before_without_after_is_an_error(self, tmp_path, caplog):
        control = _write_control(tmp_path, "# nothing excluded\n")
        assert main(["--before", "abc123", "--control", str(control)]) == 1
        assert "requires" in caplog.text

    def test_no_input_source_is_an_error(self, tmp_path, caplog):
        control = _write_control(tmp_path, "# nothing excluded\n")
        assert main(["--control", str(control)]) == 1
        assert "no input source" in caplog.text

    def test_unreadable_changed_files_is_an_error(self, tmp_path, caplog):
        control = _write_control(tmp_path, "# nothing excluded\n")
        result = main(
            [
                "--changed-files",
                str(tmp_path / "absent.txt"),
                "--control",
                str(control),
            ]
        )
        assert result == 1
        assert "could not read inputs" in caplog.text

    def test_before_after_end_to_end(self, tmp_path, monkeypatch, caplog):
        caplog.set_level(logging.INFO)
        control = _write_control(
            tmp_path,
            '[[exclude]]\nseason = "2022-23"\n',
        )

        def _fake_git(cmd, **kwargs):
            return subprocess.CompletedProcess(
                args=cmd,
                returncode=0,
                stdout=(
                    "data/2026-27/2/club-submissions/17.calderglen.xlsx\n"
                    "data/adjustments/2022-23/1/U11_Boys.adjustments.csv\n"
                ),
                stderr="",
            )

        monkeypatch.setattr(subprocess, "run", _fake_git)
        result = main(["--before", "a", "--after", "b", "--control", str(control)])
        assert result == 0
        # The excluded Season's Adjustment dropped; the current one remains
        assert "season=2026-27 event=2" in caplog.text
        assert "2022-23" not in caplog.text

    def test_github_output_written_when_env_set(self, tmp_path, monkeypatch):
        control = _write_control(tmp_path, '[[exclude]]\nseason = "2022-23"\n')
        output = tmp_path / "github_output"
        monkeypatch.setenv("GITHUB_OUTPUT", str(output))
        result = main(
            ["--season", "2026-27", "--event", "3", "--control", str(control)]
        )
        assert result == 0
        written = output.read_text(encoding="utf-8")
        assert "skip=false" in written
        assert "season=2026-27" in written
        assert "event=3" in written
