"""Reading list files that name one entry per line.

Author: Ron Webb
Since: 2.2.0
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path, PureWindowsPath


def read_list_file(list_file: Path, encoding: str = "utf-8") -> list[str]:
    """Return the entries of *list_file*, one per line.

    Surrounding whitespace is removed; blank lines and lines starting with
    ``#`` are skipped.

    Author: Ron Webb
    Since: 2.2.0
    """
    lines = (line.strip() for line in list_file.read_text(encoding).splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def resolve_search_dirs(entries: Sequence[str], base_dir: Path) -> list[Path]:
    """Place each of the *entries* under *base_dir*, keeping their order.

    Raises :class:`ValueError` when there are no entries, or naming every entry
    that is rooted, missing or not a directory, so that no directory is ever
    left out of a search unnoticed.

    Author: Ron Webb
    Since: 2.2.0
    """
    if not entries:
        raise ValueError("--search-path-list file lists no directories.")
    problems = [
        f"  {entry}: {reason}"
        for entry in entries
        if (reason := _invalid_reason(entry, base_dir))
    ]
    if problems:
        header = "--search-path-list has invalid entries:"
        raise ValueError("\n".join([header, *problems]))
    return [base_dir / entry for entry in entries]


def _invalid_reason(entry: str, base_dir: Path) -> str | None:
    """Return why *entry* cannot be searched, or ``None`` when it can.

    Rooted entries are detected with Windows path rules on every platform, so
    that ``/x``, ``\\x`` and ``C:x`` are all rejected everywhere.

    Author: Ron Webb
    Since: 2.2.0
    """
    if PureWindowsPath(entry).anchor:
        return "rooted path"
    directory = base_dir / entry
    if not directory.exists():
        return "not found"
    if not directory.is_dir():
        return "not a directory"
    return None
