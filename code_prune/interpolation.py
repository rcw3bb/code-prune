"""Usages hidden inside Gosu string interpolation.

Gosu parses ``"${expr}"`` into real identifier nodes, but a simple ``"$name"``
stays plain string text. Those names are real usages, so they are extracted here
and counted when deciding whether a symbol is unused. Single-quoted Gosu strings
are not interpolated and are therefore ignored.

Author: Ron Webb
Since: 2.0.0
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from tree_sitter import Node  # type: ignore[import-untyped]

from .language_tables import INTERPOLATED_TEXT_NODE_TYPES

_SIMPLE_INTERPOLATION = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")


def interpolated_names(
    nodes: Iterable[Node], source_bytes: bytes, language: str
) -> list[str]:
    """Return the names referenced as ``$name`` within string text of *nodes*.

    Escaped dollars (``\\$name``) are separate escape-sequence nodes in the
    grammar, so they never reach the text checked here.

    Author: Ron Webb
    Since: 2.0.0
    """
    text_types = INTERPOLATED_TEXT_NODE_TYPES.get(language)
    if not text_types:
        return []
    names: list[str] = []
    for node in nodes:
        if node.type in text_types:
            text = source_bytes[node.start_byte : node.end_byte].decode(
                "utf-8", errors="replace"
            )
            names.extend(_SIMPLE_INTERPOLATION.findall(text))
    return names
