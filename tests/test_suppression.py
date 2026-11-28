"""Tests for override / ``@SuppressWarnings`` exemption from unused-symbol.

Author: Ron Webb
Since: 1.5.0
"""

from __future__ import annotations

from pathlib import Path

import pytest

from code_prune.scanner import scan_source


def _defined(source: bytes, filename: str, language: str) -> set[str]:
    result = scan_source(source, Path(filename), language)
    return {d.name for d in result.definitions}


def test_python_override_decorators_exempt() -> None:
    """``@override`` / ``@typing.override`` (even stacked) are not definitions."""
    src = (
        b"class A:\n"
        b"    @override\n    def f(self): pass\n"
        b"    @typing.override\n    @property\n    def p(self): pass\n"
        b"    @property\n    def q(self): pass\n"
        b"    def plain(self): pass\n"
    )
    assert _defined(src, "a.py", "Python") == {"A", "q", "plain"}


def test_typescript_override_modifier_exempt() -> None:
    """The ``override`` modifier exempts methods, accessors and fields."""
    src = (
        b"class A {\n"
        b"  override f() {}\n"
        b"  public override get p() { return 1 }\n"
        b"  override x = 1;\n"
        b"  g() {}\n"
        b"  y = 2;\n"
        b"}\n"
    )
    assert _defined(src, "a.ts", "TypeScript") == {"A", "g", "y"}


def test_java_override_annotation_exempt() -> None:
    """``@Override`` exempts a Java method."""
    src = b"class A { @Override public void f() {} void g() {} }"
    assert _defined(src, "A.java", "Java") == {"A", "g"}


def test_gosu_override_modifier_and_annotation_exempt() -> None:
    """Both the ``override`` keyword and ``@Override`` exempt a Gosu function."""
    src = (
        b"class A {\n"
        b"  override function f() {}\n"
        b"  @Override function k() {}\n"
        b"  function g() {}\n"
        b"}\n"
    )
    assert _defined(src, "A.gs", "Gosu") == {"A", "g"}


@pytest.mark.parametrize(
    "annotation",
    [
        '@SuppressWarnings("unused")',
        '@SuppressWarnings("all")',
        '@SuppressWarnings({"rawtypes", "unused"})',
        '@SuppressWarnings({"unused"})',
        '@SuppressWarnings({"unused", "all"})',
        '@SuppressWarnings(value = "ALL")',
        '@java.lang.SuppressWarnings("unused")',
    ],
)
def test_java_suppress_warnings_exempts_members(annotation: str) -> None:
    """Matching ``@SuppressWarnings`` values exempt methods and fields."""
    src = (
        f"class A {{ {annotation} void f() {{}} {annotation} int x; void g() {{}} }}"
    ).encode()
    assert _defined(src, "A.java", "Java") == {"A", "g"}


def test_java_non_matching_suppress_warnings_still_flagged() -> None:
    """``@SuppressWarnings("unchecked")`` does not exempt a method."""
    src = b'class A { @SuppressWarnings("unchecked") void f() {} }'
    assert _defined(src, "A.java", "Java") == {"A", "f"}


def test_java_class_level_suppress_warnings_exempts_everything_inside() -> None:
    """A suppressed class exempts itself and all its members."""
    src = b'@SuppressWarnings("unused") class A { void f() {} int x; }\nclass B { }'
    assert _defined(src, "A.java", "Java") == {"B"}


def test_gosu_suppress_warnings_exempts_declarations() -> None:
    """Gosu ``@SuppressWarnings`` on fields/functions is honoured."""
    src = (
        b"class A {\n"
        b'  @SuppressWarnings("unused") private var x : int\n'
        b'  @SuppressWarnings({"all"}) function g() {}\n'
        b'  @SuppressWarnings("unchecked") function h() {}\n'
        b"  function k() {}\n"
        b"}\n"
    )
    assert _defined(src, "A.gs", "Gosu") == {"A", "h", "k"}


@pytest.mark.parametrize(
    "annotation",
    [
        '@SuppressWarnings({"unused"})',
        '@SuppressWarnings({"unused", "all"})',
    ],
)
def test_gosu_suppress_warnings_array_forms(annotation: str) -> None:
    """Gosu array-valued ``@SuppressWarnings`` forms exempt declarations."""
    src = (
        f"class A {{\n  {annotation} function f() {{}}\n"
        f"  {annotation} private var x : int\n  function g() {{}}\n}}\n"
    ).encode()
    assert _defined(src, "A.gs", "Gosu") == {"A", "g"}


def test_gosu_export_annotation_exempts_declaration() -> None:
    """Gosu ``@Export`` (plain or qualified) exempts functions, fields and classes."""
    src = (
        b"@Export\nclass E { }\n"
        b"class A {\n"
        b"  @Export function f() {}\n"
        b"  @gw.lang.Export private var x : int\n"
        b'  @Export("name") function h() {}\n'
        b"  function g() {}\n"
        b"}\n"
    )
    assert _defined(src, "A.gs", "Gosu") == {"A", "g"}


def test_gosu_class_level_export_exempts_members() -> None:
    """An ``@Export`` class exempts the class and all of its members."""
    src = (
        b"@Export\nclass E {\n  function f() {}\n  var x : int\n}\n"
        b"class B {\n  function g() {}\n}\n"
    )
    assert _defined(src, "E.gs", "Gosu") == {"B", "g"}


def test_export_annotation_ignored_outside_gosu() -> None:
    """``@Export`` is only meaningful in Gosu."""
    src = b"class A { @Export void f() {} }"
    assert _defined(src, "A.java", "Java") == {"A", "f"}


def test_gosu_class_level_suppress_warnings() -> None:
    """A suppressed Gosu class exempts its members."""
    src = b'@SuppressWarnings("unused")\nclass A {\n  function f() {}\n}\n'
    assert _defined(src, "A.gs", "Gosu") == set()


def test_suppress_warnings_ignored_outside_java_and_gosu() -> None:
    """Other languages do not interpret ``@SuppressWarnings``."""
    src = b"class A { @SuppressWarnings('unused') f() {} }"
    assert _defined(src, "a.ts", "TypeScript") == {"A", "f"}
