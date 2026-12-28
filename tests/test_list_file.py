"""Tests for list_file module.

Author: Ron Webb
Since: 2.2.0
"""

from __future__ import annotations

from pathlib import Path

import pytest

from code_prune.list_file import read_list_file, resolve_search_dirs


def _write_list(tmp_path: Path, content: str, encoding: str = "utf-8") -> Path:
    """Write *content* to a list file and return its path."""
    list_file = tmp_path / "list.txt"
    list_file.write_text(content, encoding=encoding)
    return list_file


def test_read_list_file_strips_and_skips_blank_and_comment_lines(
    tmp_path: Path,
) -> None:
    """Surrounding spaces are removed; blank and '#' lines are ignored."""
    list_file = _write_list(tmp_path, "  src  \n\n# comment\n   \n  # indented\nlib\n")
    assert read_list_file(list_file) == ["src", "lib"]


def test_read_list_file_takes_each_line_literally(tmp_path: Path) -> None:
    """Semicolons, inner spaces and wildcard characters are part of the entry."""
    list_file = _write_list(tmp_path, "a;b\nmy dir\njobs/*\nfile?\n")
    assert read_list_file(list_file) == ["a;b", "my dir", "jobs/*", "file?"]


def test_read_list_file_drops_byte_order_mark_only_with_utf_8_sig(
    tmp_path: Path,
) -> None:
    """The default encoding keeps a BOM, as --target-list always has."""
    list_file = _write_list(tmp_path, "src\n", encoding="utf-8-sig")
    assert read_list_file(list_file, "utf-8-sig") == ["src"]
    assert read_list_file(list_file) == ["\ufeffsrc"]


def test_resolve_search_dirs_joins_entries_in_file_order(tmp_path: Path) -> None:
    """Each entry, including a nested one, is placed under the base directory."""
    (tmp_path / "templates").mkdir()
    (tmp_path / "config" / "jobs").mkdir(parents=True)

    assert resolve_search_dirs(["templates", "config/jobs"], tmp_path) == [
        tmp_path / "templates",
        tmp_path / "config" / "jobs",
    ]


def test_resolve_search_dirs_reports_every_invalid_entry(tmp_path: Path) -> None:
    """Rooted, missing and file entries are all named with their reason."""
    (tmp_path / "good").mkdir()
    (tmp_path / "file.txt").write_text("", encoding="utf-8")
    entries = ["good", "/x", "\\x", "C:x", "nope", "file.txt"]

    with pytest.raises(ValueError) as error:
        resolve_search_dirs(entries, tmp_path)

    assert str(error.value).splitlines() == [
        "--search-path-list has invalid entries:",
        "  /x: rooted path",
        "  \\x: rooted path",
        "  C:x: rooted path",
        "  nope: not found",
        "  file.txt: not a directory",
    ]


def test_resolve_search_dirs_rejects_an_empty_list(tmp_path: Path) -> None:
    """A list without directories would silently search nothing."""
    with pytest.raises(ValueError, match="lists no directories"):
        resolve_search_dirs([], tmp_path)
