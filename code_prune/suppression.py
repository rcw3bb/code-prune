"""Detection of declarations exempt from ``unused-symbol`` findings.

A declaration is exempt when it overrides an inherited member (it is invoked
through its base type, so it never has a textual usage) or when it (or an
enclosing class) carries an annotation configured in
``suppression_annotations.json`` (by default ``@SuppressWarnings("unused"|"all")``
for Java/Gosu and ``@Export`` for Gosu). Such an annotation on a class also
exempts every member of that class.

Author: Ron Webb
Since: 1.5.0
"""

from __future__ import annotations

from tree_sitter import Node  # type: ignore[import-untyped]

from .annotation_config import (
    DEFAULT_ARGUMENT_NAME,
    AnnotationArgument,
    AnnotationRuleSet,
    default_annotation_rules,
)
from .language_tables import (
    ANNOTATION_ARGUMENT_LIST_TYPES,
    ANNOTATION_ARRAY_TYPES,
    ANNOTATION_NAMED_ARGUMENT_TYPES,
    ANNOTATION_NODE_TYPES,
    OVERRIDE_ANNOTATION_NAMES,
    OVERRIDE_MODIFIER_TYPES,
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


def _string_values(node: Node, source_bytes: bytes) -> frozenset[str]:
    """Return the lower-cased string literal values found inside *node*.

    Author: Ron Webb
    Since: 1.5.0
    """
    values: set[str] = set()
    pending = [node]
    while pending:
        current = pending.pop()
        if current.type == _STRING_NODE_TYPE:
            values.add(_decode(source_bytes, current).strip("\"'").lower())
        else:
            pending.extend(current.children)
    return frozenset(values)


def _build_argument(
    child: Node, source_bytes: bytes, language: str
) -> AnnotationArgument:
    """Return the :class:`AnnotationArgument` for the argument node *child*.

    A ``name = value`` argument carries its name; a positional one is named
    ``value``.

    Author: Ron Webb
    Since: 2.0.0
    """
    name = DEFAULT_ARGUMENT_NAME
    value_node = child
    if child.type in ANNOTATION_NAMED_ARGUMENT_TYPES.get(language, frozenset()):
        name_node = next(
            (item for item in child.named_children if item.type == "identifier"), None
        )
        if name_node is not None and child.named_children:
            name = _decode(source_bytes, name_node)
            value_node = child.named_children[-1]
    is_array = value_node.type in ANNOTATION_ARRAY_TYPES.get(language, frozenset())
    values = _string_values(value_node, source_bytes)
    return AnnotationArgument(
        name=name,
        plain=values if value_node.type == _STRING_NODE_TYPE else frozenset(),
        array=values if is_array else frozenset(),
        all_values=values,
    )


def _annotation_arguments(
    annotation: Node, source_bytes: bytes, language: str
) -> list[AnnotationArgument]:
    """Return the arguments passed to *annotation*.

    Author: Ron Webb
    Since: 2.0.0
    """
    list_types = ANNOTATION_ARGUMENT_LIST_TYPES.get(language, frozenset())
    return [
        _build_argument(child, source_bytes, language)
        for argument_list in annotation.named_children
        if argument_list.type in list_types
        for child in argument_list.named_children
    ]


def _is_annotation_exempt_here(
    node: Node, source_bytes: bytes, language: str, rules: AnnotationRuleSet
) -> bool:
    """Return whether *node* itself carries a configured suppressing annotation.

    Author: Ron Webb
    Since: 2.0.0
    """
    return any(
        rules.is_suppressing(
            language,
            _annotation_name(annotation, source_bytes),
            _annotation_arguments(annotation, source_bytes, language),
        )
        for annotation in _annotations(node, language)
    )


def _is_annotation_exempt(
    node: Node, source_bytes: bytes, language: str, rules: AnnotationRuleSet
) -> bool:
    """Return whether *node* or any enclosing declaration is exempted by *rules*.

    Author: Ron Webb
    Since: 2.0.0
    """
    if not rules.supports(language):
        return False
    current: Node | None = node
    while current is not None:
        if _is_annotation_exempt_here(current, source_bytes, language, rules):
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


def is_exempt_symbol(
    node: Node,
    source_bytes: bytes,
    language: str,
    rules: AnnotationRuleSet | None = None,
) -> bool:
    """Return whether the declaration *node* must not be an unused-symbol finding.

    *rules* are the configured suppression annotations (defaulting to the
    ``suppression_annotations.json`` file).

    Author: Ron Webb
    Since: 1.5.0
    """
    if _is_override(node, source_bytes, language):
        return True
    return _is_annotation_exempt(
        node,
        source_bytes,
        language,
        rules if rules is not None else default_annotation_rules(),
    )
