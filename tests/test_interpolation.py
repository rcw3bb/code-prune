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


def test_gosu_single_quoted_interpolation_counts_as_usage() -> None:
    """``'$name'`` and ``'${expr}'`` (raw text in the grammar) are usages."""
    src = (
        b"class A {\n  function f() {\n"
        b"    var s = 'a $one b ${two(three.four)} \\$nope \\${nor}'\n"
        b"  }\n}\n"
    )
    usages = set(_usages(src, "A.gs", "Gosu"))
    assert {"one", "two", "three", "four"} <= usages
    assert not usages & {"nope", "nor"}


def test_gosu_escaped_dollar_and_lone_dollar_are_not_usages() -> None:
    """Escaped ``\\$name`` and a lone ``$`` in a double-quoted string are text."""
    src = b'class A {\n  function f() {\n    var a = "x \\$escaped $ 5 $9"\n  }\n}\n'
    usages = set(_usages(src, "A.gs", "Gosu"))
    assert not usages & {"escaped", "9"}


def test_gosu_local_used_only_in_backtick_template_is_not_unused() -> None:
    """A local referenced via ``${message}`` in a backtick template is used."""
    src = (
        b"class A {\n  function f() {\n"
        b'    var message = "Test"\n'
        b'    var payload = `{"messageBody": "${message}"}`\n'
        b"  }\n}\n"
    )
    result = scan_source(src, Path("A.gs"), "Gosu")
    unused_locals = {
        finding.name
        for finding in result.findings
        if finding.category == "unused-local"
    }
    assert "message" not in unused_locals
    assert unused_locals == {"payload"}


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
