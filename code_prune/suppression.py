"""Detection of declarations exempt from ``unused-symbol`` findings.

A declaration is exempt when it overrides an inherited member (it is invoked
through its base type, so it never has a textual usage) or, for Java and Gosu,
when it (or an enclosing class) carries ``@SuppressWarnings`` with ``"unused"``
or ``"all"``, or when a Gosu declaration is annotated ``@Export``. Both
annotations on a class also exempt every member of that class.

Author: Ron Webb
Since: 1.5.0
"""

from __future__ import annotations

from tree_sitter import Node  # type: ignore[import-untyped]

from .language_tables import (
    ANNOTATION_NODE_TYPES,
    EXPORT_ANNOTATION_NAMES,
    OVERRIDE_ANNOTATION_NAMES,
    OVERRIDE_MODIFIER_TYPES,
    SUPPRESS_WARNINGS_NAME,
    SUPPRESS_WARNINGS_VALUES,
    SUPPRESSIBLE_LANGUAGES,
)

_STRING_NODE_TYPE = "string_literal"
_MODIFIERS_NODE_TYPE = "modifiers"
_DECORATED_NODE_TYPE = "decorated_definition"
_DECORATOR_NODE_TYPE = "decorator"
_PYTHON_OVERRIDE_NAME = "override"


def _decode(source_bytes: bytes, node: Node) -> str:
    """Return the source text covered by *node*.

    Author: Ron Webb
    Since: 1.5.0
    """
    return source_bytes[node.start_byte : node.end_byte].decode(
        "utf-8", errors="replace"
    )


def _simple_name(text: str) -> str:
    """Return the last dotted segment of *text* (``a.b.C`` -> ``C``).

    Author: Ron Webb
    Since: 1.5.0
    """
    return text.strip().rsplit(".", maxsplit=1)[-1]


def _modifier_nodes(node: Node, language: str) -> list[Node]:
    """Return the ``modifiers`` nodes attached to the declaration *node*.

    Java holds ``modifiers`` as a child; Gosu places it as the preceding
    sibling of the declaration (so a Gosu node's own children are never its
    modifiers, e.g. a ``class_body`` holds its members' modifiers).

    Author: Ron Webb
    Since: 1.5.0
    """
    if language == "Java":
        return [child for child in node.children if child.type == _MODIFIERS_NODE_TYPE]
    previous = node.prev_named_sibling
    if previous is not None and previous.type == _MODIFIERS_NODE_TYPE:
        return [previous]
    return []


def _annotations(node: Node, language: str) -> list[Node]:
    """Return the annotation nodes applied to the declaration *node*.

    Author: Ron Webb
    Since: 1.5.0
    """
    annotation_types = ANNOTATION_NODE_TYPES.get(language, frozenset())
    return [
        child
        for modifiers in _modifier_nodes(node, language)
        for child in modifiers.children
        if child.type in annotation_types
    ]


def _annotation_name(annotation: Node, source_bytes: bytes) -> str:
    """Return the simple name of *annotation* (``@a.B(...)`` -> ``B``).

    Author: Ron Webb
    Since: 1.5.0
    """
    for child in annotation.named_children:
        if child.type in {"identifier", "qualified_name", "scoped_identifier"}:
            return _simple_name(_decode(source_bytes, child))
    return ""


def _string_arguments(annotation: Node, source_bytes: bytes) -> set[str]:
    """Return the lower-cased string literal values passed to *annotation*.

    Author: Ron Webb
    Since: 1.5.0
    """
    values: set[str] = set()
    pending = list(annotation.children)
    while pending:
        node = pending.pop()
        if node.type == _STRING_NODE_TYPE:
            values.add(_decode(source_bytes, node).strip("\"'").lower())
        else:
            pending.extend(node.children)
    return values


def _is_suppressed_here(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether *node* itself carries a matching ``@SuppressWarnings``.

    Author: Ron Webb
    Since: 1.5.0
    """
    return any(
        _annotation_name(annotation, source_bytes) == SUPPRESS_WARNINGS_NAME
        and _string_arguments(annotation, source_bytes) & SUPPRESS_WARNINGS_VALUES
        for annotation in _annotations(node, language)
    )


def _is_suppressed(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether *node* or any enclosing declaration suppresses ``unused``.

    Author: Ron Webb
    Since: 1.5.0
    """
    if language not in SUPPRESSIBLE_LANGUAGES:
        return False
    current: Node | None = node
    while current is not None:
        if _is_suppressed_here(current, source_bytes, language):
            return True
        current = current.parent
    return False


def _python_overrides(node: Node, source_bytes: bytes) -> bool:
    """Return whether the Python definition *node* is decorated ``@override``.

    Author: Ron Webb
    Since: 1.5.0
    """
    parent = node.parent
    if parent is None or parent.type != _DECORATED_NODE_TYPE:
        return False
    return any(
        _simple_name(_decode(source_bytes, child).lstrip("@")) == _PYTHON_OVERRIDE_NAME
        for child in parent.children
        if child.type == _DECORATOR_NODE_TYPE
    )


def _is_override(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether *node* is explicitly marked as overriding a member.

    Author: Ron Webb
    Since: 1.5.0
    """
    if language == "Python":
        return _python_overrides(node, source_bytes)
    modifier_types = OVERRIDE_MODIFIER_TYPES.get(language, frozenset())
    if any(child.type in modifier_types for child in node.children):
        return True
    if language not in SUPPRESSIBLE_LANGUAGES:
        return False
    if any(
        child.type in modifier_types
        for modifiers in _modifier_nodes(node, language)
        for child in modifiers.children
    ):
        return True
    return any(
        _annotation_name(annotation, source_bytes) in OVERRIDE_ANNOTATION_NAMES
        for annotation in _annotations(node, language)
    )


def _is_exported_here(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether *node* itself carries an ``@Export``-style annotation.

    Author: Ron Webb
    Since: 1.6.0
    """
    export_names = EXPORT_ANNOTATION_NAMES.get(language, frozenset())
    return any(
        _annotation_name(annotation, source_bytes) in export_names
        for annotation in _annotations(node, language)
    )


def _is_exported(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether *node* or any enclosing declaration is ``@Export``-ed.

    Author: Ron Webb
    Since: 1.7.0
    """
    if language not in EXPORT_ANNOTATION_NAMES:
        return False
    current: Node | None = node
    while current is not None:
        if _is_exported_here(current, source_bytes, language):
            return True
        current = current.parent
    return False


def is_exempt_symbol(node: Node, source_bytes: bytes, language: str) -> bool:
    """Return whether the declaration *node* must not be an unused-symbol finding.

    Author: Ron Webb
    Since: 1.5.0
    """
    return (
        _is_override(node, source_bytes, language)
        or _is_exported(node, source_bytes, language)
        or _is_suppressed(node, source_bytes, language)
    )
