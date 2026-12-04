"""Tests for Gosu string-interpolation usages.

Author: Ron Webb
Since: 2.0.0
"""

from __future__ import annotations

from pathlib import Path

from code_prune.scanner import scan_source


def _usages(source: bytes, filename: str, language: str) -> list[str]:
    return scan_source(source, Path(filename), language).usages


def test_gosu_simple_interpolation_counts_as_usage() -> None:
    """``"$name"`` and ``"${expr}"`` in a double-quoted string are usages."""
    src = b'class A {\n  function f() {\n    var s = "a $one b ${two()} $three_3"\n  }\n}\n'
    usages = _usages(src, "A.gs", "Gosu")
    assert {"one", "two", "three_3"} <= set(usages)


def test_gosu_escaped_dollar_and_single_quotes_are_not_usages() -> None:
    """Escaped ``\\$name``, a lone ``$`` and single-quoted strings are text."""
    src = (
        b"class A {\n  function f() {\n"
        b'    var a = "x \\$escaped $ 5 $9"\n'
        b"    var b = 'y $single ${other}'\n"
        b"  }\n}\n"
    )
    usages = set(_usages(src, "A.gs", "Gosu"))
    assert not usages & {"escaped", "single", "other", "9"}


def test_interpolation_only_applies_to_gosu() -> None:
    """Other languages keep ``$name`` inside strings as plain text."""
    src = b'class A { void f() { String s = "$name"; } }'
    assert "name" not in _usages(src, "A.java", "Java")


def test_symbol_used_only_via_interpolation_is_not_unused() -> None:
    """A function/field referenced only as ``$name`` stays a usage."""
    src = (
        b"class A {\n"
        b"  var label : String\n"
        b'  function show() : String { return "label=$label" }\n'
        b"}\n"
    )
    result = scan_source(src, Path("A.gs"), "Gosu")
    defined = {d.name for d in result.definitions}
    assert {"label", "show"} <= defined
    assert "label" in result.usages
