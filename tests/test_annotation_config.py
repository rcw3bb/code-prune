"""Tests for the JSON-configurable suppression annotation rules.

Author: Ron Webb
Since: 2.0.0
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from code_prune.annotation_config import (
    AnnotationArgument,
    default_annotation_rules,
    load_annotation_rules,
    parse_annotation_rules,
)


def _rules(*annotations: dict) -> object:
    return parse_annotation_rules({"annotations": list(annotations)})


def _param(match: str, *values: str, name: str | None = None) -> dict:
    rule: dict = {"values": list(values), "match": match}
    if name is not None:
        rule["name"] = name
    return rule


def _suppresses(match: str, args: list[AnnotationArgument], *values: str) -> bool:
    rules = _rules(
        {"name": "A", "languages": ["Java"], "parameters": [_param(match, *values)]}
    )
    return rules.is_suppressing("Java", "A", args)


PLAIN = AnnotationArgument(plain=frozenset({"x"}), all_values=frozenset({"x"}))
ARRAY = AnnotationArgument(
    array=frozenset({"x", "y"}), all_values=frozenset({"x", "y"})
)
NESTED = AnnotationArgument(all_values=frozenset({"x"}))


@pytest.mark.parametrize(
    ("match", "argument", "expected"),
    [
        ("exists", PLAIN, True),
        ("exists", ARRAY, True),
        ("exists", NESTED, True),
        ("in-array", PLAIN, True),
        ("in-array", ARRAY, True),
        ("in-array", NESTED, False),
        ("in-array-only", PLAIN, False),
        ("in-array-only", ARRAY, True),
        ("in-array-only", NESTED, False),
    ],
)
def test_match_modes(match: str, argument: AnnotationArgument, expected: bool) -> None:
    """Each match mode qualifies where the value may appear."""
    assert _suppresses(match, [argument], "x") is expected


def test_in_all_arrays_requires_every_value_across_arrays() -> None:
    """``in-all-arrays`` pools every array argument and needs all values."""
    first = AnnotationArgument(array=frozenset({"x"}))
    second = AnnotationArgument(array=frozenset({"y"}))
    assert _suppresses("in-all-arrays", [first, second], "x", "y")
    assert not _suppresses("in-all-arrays", [first], "x", "y")
    assert not _suppresses("in-all-arrays", [PLAIN], "x")
    assert not _suppresses("in-all-arrays", [], "x")


def test_named_parameter_restricts_argument() -> None:
    """A rule with ``name`` only inspects the argument of that name."""
    rules = _rules(
        {
            "name": "A",
            "languages": ["Java"],
            "parameters": [_param("exists", "x", name="names")],
        }
    )
    other = AnnotationArgument(name="other", all_values=frozenset({"x"}))
    wanted = AnnotationArgument(name="names", all_values=frozenset({"x"}))
    assert not rules.is_suppressing("Java", "A", [other])
    assert rules.is_suppressing("Java", "A", [other, wanted])


def test_values_are_case_insensitive_and_any_rule_suffices() -> None:
    """Values are lower-cased and several parameter rules are alternatives."""
    rules = _rules(
        {
            "name": "A",
            "languages": ["Java"],
            "parameters": [_param("exists", "NEVER"), _param("exists", "X")],
        }
    )
    assert rules.is_suppressing("Java", "A", [PLAIN])


def test_annotation_without_parameters_suppresses_by_presence() -> None:
    """No ``parameters`` means the bare annotation suppresses."""
    rules = _rules({"name": "Keep", "languages": ["Java", "Gosu"]})
    assert rules.is_suppressing("Java", "Keep", [])
    assert rules.is_suppressing("Gosu", "Keep", [PLAIN])
    assert not rules.is_suppressing("Java", "Other", [])
    assert rules.supports("Gosu")
    assert not rules.supports("Python")


def test_default_rules_convert_initial_configuration() -> None:
    """The bundled JSON reproduces the former hard-coded behaviour."""
    rules = default_annotation_rules()
    unused = AnnotationArgument(plain=frozenset({"unused"}))
    in_array = AnnotationArgument(array=frozenset({"all", "x"}))
    unrelated = AnnotationArgument(plain=frozenset({"unchecked"}))
    for language in ("Java", "Gosu"):
        assert rules.is_suppressing(language, "SuppressWarnings", [unused])
        assert rules.is_suppressing(language, "SuppressWarnings", [in_array])
        assert not rules.is_suppressing(language, "SuppressWarnings", [unrelated])
        assert not rules.is_suppressing(language, "SuppressWarnings", [])
    assert rules.is_suppressing("Gosu", "Export", [])
    assert not rules.is_suppressing("Java", "Export", [])


def test_load_annotation_rules_from_file(tmp_path: Path) -> None:
    """A user JSON file is loaded and indexed by language."""
    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps({"annotations": [{"name": "Keep", "languages": ["Java"]}]}),
        encoding="utf-8",
    )
    rules = load_annotation_rules(path)
    assert rules.is_suppressing("Java", "Keep", [])
    assert not rules.supports("Gosu")


@pytest.mark.parametrize(
    "data",
    [
        [],
        {},
        {"annotations": [1]},
        {"annotations": [{"languages": ["Java"]}]},
        {"annotations": [{"name": "A", "languages": []}]},
        {"annotations": [{"name": "A", "languages": ["Cobol"]}]},
        {"annotations": [{"name": "A", "languages": ["Java"], "parameters": {}}]},
        {"annotations": [{"name": "A", "languages": ["Java"], "parameters": [1]}]},
        {
            "annotations": [
                {"name": "A", "languages": ["Java"], "parameters": [{"values": []}]}
            ]
        },
        {
            "annotations": [
                {
                    "name": "A",
                    "languages": ["Java"],
                    "parameters": [{"values": ["x"], "match": "bogus"}],
                }
            ]
        },
        {
            "annotations": [
                {
                    "name": "A",
                    "languages": ["Java"],
                    "parameters": [{"values": ["x"], "name": ""}],
                }
            ]
        },
    ],
)
def test_invalid_configuration_raises(data: object) -> None:
    """Malformed configuration is rejected with a ``ValueError``."""
    with pytest.raises(ValueError):
        parse_annotation_rules(data)


def test_load_reports_invalid_json_and_schema(tmp_path: Path) -> None:
    """File loading wraps JSON and schema errors with the file path."""
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON"):
        load_annotation_rules(broken)
    wrong = tmp_path / "wrong.json"
    wrong.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid suppression annotations"):
        load_annotation_rules(wrong)
