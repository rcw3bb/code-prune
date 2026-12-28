"""Local names bound by an import/uses clause, per language.

Each supported language spells imports differently, and so does each grammar:
Python distinguishes ``import a.b.c`` (binds ``a``) from ``from m import a``
(binds ``a``), Java and Gosu bind the simple class name of a dotted or scoped
name, and JavaScript/TypeScript bind the *local* half of every clause
(``import { a as b }`` binds ``b``). Returning the identifier nodes here keeps
the scanner free of grammar-shape knowledge.

Author: ghostfix-pm
Since: 2.2.0
"""

from __future__ import annotations

from collections.abc import Iterator

from tree_sitter import Node  # type: ignore[import-untyped]


def _iter_nodes(node: Node) -> Iterator[Node]:
    """Recursively yield *node* and every descendant.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    yield node
    for child in node.children:
        yield from _iter_nodes(child)


def _last_identifier(node: Node) -> Node | None:
    """Return the last ``identifier`` descendant of *node*, if any.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    identifiers = [child for child in _iter_nodes(node) if child.type == "identifier"]
    return identifiers[-1] if identifiers else None


def _python_import_bound_names(import_node: Node) -> list[Node]:
    """Return bound-name identifier nodes for a Python import statement.

    ``import a.b.c`` binds ``a``; ``import a.b.c as x`` and
    ``from m import a as x`` bind ``x``; ``from m import a`` binds ``a``.
    The ``from``-clause module path itself (``module_name`` field) is never a
    binding and is excluded.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    module_name = import_node.child_by_field_name("module_name")
    bound: list[Node] = []
    for child in import_node.named_children:
        if child == module_name:
            continue
        if child.type == "aliased_import":
            alias = child.named_children[-1] if child.named_children else None
            if alias is not None:
                bound.append(alias)
        elif child.type == "dotted_name":
            is_from_import = import_node.type == "import_from_statement"
            target = (
                child.named_children[-1] if is_from_import else child.named_children[0]
            )
            if target is not None:
                bound.append(target)
    return bound


def _javascript_import_bound_names(import_node: Node) -> list[Node]:
    """Return bound-name identifier nodes for a JavaScript/TypeScript import.

    Only the *local* binding of each clause is returned: ``import { a as b }``
    binds ``b`` (``a`` is the exported name), ``import d from m`` binds ``d``,
    ``import * as ns from m`` binds ``ns`` and a side-effect ``import 'm'``
    binds nothing. TypeScript ``import type`` and inline ``{ type X }`` clauses
    are shaped identically, so they need no special handling.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    bound: list[Node] = []
    for clause in import_node.named_children:
        if clause.type != "import_clause":
            continue
        for item in clause.named_children:
            if item.type == "identifier":
                bound.append(item)
            elif item.type == "namespace_import":
                namespace = _last_identifier(item)
                if namespace is not None:
                    bound.append(namespace)
            elif item.type == "named_imports":
                for specifier in item.named_children:
                    if specifier.type != "import_specifier":
                        continue
                    local = _last_identifier(specifier)
                    if local is not None:
                        bound.append(local)
    return bound


def import_bound_name_nodes(import_node: Node, language: str) -> list[Node]:
    """Return the identifier nodes that *import_node* binds locally.

    Languages without a dedicated rule bind the last identifier of the
    import's dotted/scoped name (the simple class name); wildcard imports
    therefore fall back to the declaration's own identifiers.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    if language == "Python":
        return _python_import_bound_names(import_node)
    if language in ("JavaScript", "TypeScript"):
        return _javascript_import_bound_names(import_node)
    identifiers = [n for n in import_node.named_children if n.type == "identifier"]
    tail = _last_identifier(import_node)
    return [tail] if tail is not None else identifiers
