"""Tests for baseline module.

Author: ghostfix-pm
Since: 2.2.0
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from code_prune.baseline import Baseline, finding_key


def _finding(
    category: str = "unused-local",
    file: str = "src/a.py",
    name: str = "tmp",
    line: int = 1,
) -> dict[str, object]:
    """Return a minimal finding dict for baseline tests.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    return {
        "category": category,
        "file": file,
        "line": line,
        "column": 0,
        "name": name,
        "message": "msg",
    }


def test_finding_key_folds_windows_separators() -> None:
    """A Windows path and its POSIX spelling must share one baseline key."""
    windows = _finding(file="src\\pkg\\a.py")
    posix = _finding(file="src/pkg/a.py")
    assert (
        finding_key(windows)
        == finding_key(posix)
        == (
            "unused-local",
            "src/pkg/a.py",
            "tmp",
        )
    )


def test_from_findings_counts_repeated_keys() -> None:
    """Two findings sharing a key are pinned twice, not once."""
    baseline = Baseline.from_findings([_finding(), _finding(line=9)])
    assert baseline.size == 2


def test_split_suppresses_only_the_recorded_count() -> None:
    """An extra finding with the same key is reported as new."""
    baseline = Baseline.from_findings([_finding(line=1)])
    new_findings, suppressed = baseline.split([_finding(line=1), _finding(line=7)])
    assert suppressed == 1
    assert [f["line"] for f in new_findings] == [7]


def test_split_with_empty_baseline_reports_everything() -> None:
    """An empty baseline must not hide anything."""
    new_findings, suppressed = Baseline().split([_finding(), _finding(name="other")])
    assert len(new_findings) == 2
    assert suppressed == 0


def test_split_is_repeatable() -> None:
    """Applying the same baseline twice must suppress the same findings."""
    baseline = Baseline.from_findings([_finding()])
    first = baseline.split([_finding()])
    second = baseline.split([_finding()])
    assert first[1] == second[1] == 1


def test_split_keeps_findings_of_other_categories() -> None:
    """A finding only matches when category, file and name all agree."""
    baseline = Baseline.from_findings([_finding()])
    new_findings, suppressed = baseline.split([_finding(category="unreachable")])
    assert suppressed == 0
    assert new_findings[0]["category"] == "unreachable"


def test_save_and_load_round_trip(tmp_path: Path) -> None:
    """A saved baseline must load back with the same counts."""
    path = tmp_path / "baseline.json"
    original = Baseline.from_findings([_finding(), _finding(name="other")])
    original.save(path, "2026-12-04 12:00:00")

    loaded = Baseline.load(path)

    assert loaded == original
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["application"] == "code-prune"
    assert payload["generated"] == "2026-12-04 12:00:00"
    assert path.read_text(encoding="utf-8").endswith("\n")


def test_to_payload_is_sorted_and_stable() -> None:
    """Entries are sorted so regenerating an unchanged baseline is a no-op."""
    baseline = Baseline.from_findings(
        [_finding(name="zeta"), _finding(name="alpha"), _finding(name="alpha")]
    )
    payload = baseline.to_payload("now")
    names = [(entry["name"], entry["count"]) for entry in payload["findings"]]
    assert names == [("alpha", 2), ("zeta", 1)]


def test_load_reports_invalid_json(tmp_path: Path) -> None:
    """Malformed JSON must name the file instead of raising JSONDecodeError."""
    path = tmp_path / "baseline.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError) as error:
        Baseline.load(path)
    assert str(path) in str(error.value)


def test_load_rejects_missing_findings_list(tmp_path: Path) -> None:
    """A payload without a 'findings' list is not a baseline."""
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"findings": {}}), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        Baseline.load(path)
    assert "findings" in str(error.value)


@pytest.mark.parametrize("entry", ["not-an-object", {}, {"category": "x"}])
def test_load_rejects_incomplete_entries(tmp_path: Path, entry: object) -> None:
    """Every entry must carry category, file and name."""
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"findings": [entry]}), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        Baseline.load(path)
    assert "findings[0]" in str(error.value)


@pytest.mark.parametrize("count", [0, -1, "2", True, 1.5])
def test_load_rejects_invalid_counts(tmp_path: Path, count: object) -> None:
    """A count must be a positive integer, so a typo cannot silence findings."""
    path = tmp_path / "baseline.json"
    entry = {"category": "unused-local", "file": "a.py", "name": "x", "count": count}
    path.write_text(json.dumps({"findings": [entry]}), encoding="utf-8")
    with pytest.raises(ValueError) as error:
        Baseline.load(path)
    assert "count" in str(error.value)


def test_load_defaults_a_missing_count_to_one(tmp_path: Path) -> None:
    """A hand-written entry without a count pins a single finding."""
    path = tmp_path / "baseline.json"
    entry = {"category": "unused-local", "file": "a.py", "name": "x"}
    path.write_text(json.dumps({"findings": [entry]}), encoding="utf-8")

    baseline = Baseline.load(path)

    assert baseline.counts == {("unused-local", "a.py", "x"): 1}
