"""Usages hidden inside Gosu string interpolation.

Gosu parses ``"${expr}"`` into real identifier nodes, but a simple ``"$name"``
stays plain string text, and a single-quoted string is one opaque literal
(``'${expr}'`` is not parsed at all). Those names are real usages, so they are
extracted here and counted when deciding whether a symbol is unused.

Author: Ron Webb
Since: 2.0.0
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from tree_sitter import Node  # type: ignore[import-untyped]

from .language_tables import (
    INTERPOLATED_LITERAL_NODE_TYPES,
    INTERPOLATED_TEXT_NODE_TYPES,
)

_SIMPLE_INTERPOLATION = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)")
_EXPRESSION_INTERPOLATION = re.compile(r"\$\{([^}]*)\}")
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ESCAPED_DOLLAR = re.compile(r"\\\$")


def _text_names(text: str) -> list[str]:
    """Return the names referenced by ``$name`` / ``${expr}`` in *text*.

    Author: Ron Webb
    Since: 2.1.0
    """
    text = _ESCAPED_DOLLAR.sub("", text)
    names = _SIMPLE_INTERPOLATION.findall(text)
    for expression in _EXPRESSION_INTERPOLATION.findall(text):
        names.extend(_IDENTIFIER.findall(expression))
    return names


def interpolated_names(
    nodes: Iterable[Node], source_bytes: bytes, language: str
) -> list[str]:
    """Return the names referenced through interpolation within *nodes*.

    Two shapes are inspected: ``string_content`` text of a double-quoted string
    (only ``$name`` there, as ``${expr}`` is already parsed into identifier
    nodes and ``\\$`` is a separate escape-sequence node) and childless
    single-quoted string literals, whose ``$name`` and ``${expr}`` are both raw
    text.

    Author: Ron Webb
    Since: 2.0.0
    """
    text_types = INTERPOLATED_TEXT_NODE_TYPES.get(language, frozenset())
    literal_types = INTERPOLATED_LITERAL_NODE_TYPES.get(language, frozenset())
    names: list[str] = []
    for node in nodes:
        if node.type in text_types:
            names.extend(
                _SIMPLE_INTERPOLATION.findall(_decode_node(node, source_bytes))
            )
        elif node.type in literal_types and node.child_count == 0:
            text = _decode_node(node, source_bytes)
            if text.startswith("'"):
                names.extend(_text_names(text))
    return names


def _decode_node(node: Node, source_bytes: bytes) -> str:
    """Return the source text covered by *node*.

    Author: Ron Webb
    Since: 2.1.0
    """
    return source_bytes[node.start_byte : node.end_byte].decode(
        "utf-8", errors="replace"
    )
