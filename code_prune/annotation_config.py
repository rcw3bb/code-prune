"""JSON-configurable annotations that exempt declarations from ``unused-symbol``.

Each configured annotation lists the languages it applies to and, optionally,
parameter rules qualifying which arguments make it suppress. See the README for
the file format.

Author: Ron Webb
Since: 2.0.0
"""

from __future__ import annotations

import json
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import SUPPRESSION_ANNOTATIONS_PATH
from .language_tables import ANNOTATION_NODE_TYPES

MATCH_EXISTS = "exists"
MATCH_IN_ARRAY = "in-array"
MATCH_IN_ARRAY_ONLY = "in-array-only"
MATCH_IN_ALL_ARRAYS = "in-all-arrays"
MATCH_MODES = frozenset(
    {MATCH_EXISTS, MATCH_IN_ARRAY, MATCH_IN_ARRAY_ONLY, MATCH_IN_ALL_ARRAYS}
)

#: Name assumed for a positional (unnamed) annotation argument.
DEFAULT_ARGUMENT_NAME = "value"


@dataclass(frozen=True)
class AnnotationArgument:
    """The string values of one argument of an annotation usage.

    ``plain`` holds the value of a scalar string argument, ``array`` the
    elements of an array argument and ``all_values`` every string literal found
    anywhere inside the argument. Values are lower-cased.

    Author: Ron Webb
    Since: 2.0.0
    """

    name: str = DEFAULT_ARGUMENT_NAME
    plain: frozenset[str] = frozenset()
    array: frozenset[str] = frozenset()
    all_values: frozenset[str] = frozenset()


@dataclass(frozen=True)
class ParameterRule:
    """A qualifier on the arguments of a configured annotation.

    *name* restricts the rule to the argument of that name (``None`` means any
    argument). *match* is one of :data:`MATCH_MODES`:

    - ``exists``: any of *values* appears anywhere in an argument.
    - ``in-array``: any of *values* is a plain argument or an array element.
    - ``in-array-only``: any of *values* is an array element.
    - ``in-all-arrays``: *all* of *values* are present once the elements of
      every array argument are combined.

    Author: Ron Webb
    Since: 2.0.0
    """

    values: frozenset[str]
    match: str = MATCH_EXISTS
    name: str | None = None

    def matches(self, arguments: Sequence[AnnotationArgument]) -> bool:
        """Return whether *arguments* satisfy this rule.

        Author: Ron Webb
        Since: 2.0.0
        """
        candidates = [
            argument
            for argument in arguments
            if self.name is None or argument.name == self.name
        ]
        if self.match == MATCH_IN_ALL_ARRAYS:
            pooled = frozenset().union(*(argument.array for argument in candidates))
            return self.values <= pooled
        return any(self._argument_matches(argument) for argument in candidates)

    def _argument_matches(self, argument: AnnotationArgument) -> bool:
        """Return whether a single *argument* satisfies a per-argument mode.

        Author: Ron Webb
        Since: 2.0.0
        """
        if self.match == MATCH_EXISTS:
            return bool(self.values & argument.all_values)
        if self.match == MATCH_IN_ARRAY:
            return bool(self.values & (argument.plain | argument.array))
        return bool(self.values & argument.array)


@dataclass(frozen=True)
class AnnotationRule:
    """A configured suppression annotation.

    Without *parameters* the annotation suppresses by being present; otherwise
    at least one parameter rule must match.

    Author: Ron Webb
    Since: 2.0.0
    """

    name: str
    languages: frozenset[str]
    parameters: tuple[ParameterRule, ...] = ()

    def matches(self, arguments: Sequence[AnnotationArgument]) -> bool:
        """Return whether the annotation usage with *arguments* suppresses.

        Author: Ron Webb
        Since: 2.0.0
        """
        if not self.parameters:
            return True
        return any(rule.matches(arguments) for rule in self.parameters)


class AnnotationRuleSet:
    """Configured annotation rules indexed by language and annotation name.

    Author: Ron Webb
    Since: 2.0.0
    """

    def __init__(self, rules: Collection[AnnotationRule] = ()) -> None:
        """Index *rules* by language and annotation name.

        Author: Ron Webb
        Since: 2.0.0
        """
        self._index: dict[str, dict[str, list[AnnotationRule]]] = {}
        for rule in rules:
            for language in rule.languages:
                self._index.setdefault(language, {}).setdefault(rule.name, []).append(
                    rule
                )

    def supports(self, language: str) -> bool:
        """Return whether any annotation is configured for *language*.

        Author: Ron Webb
        Since: 2.0.0
        """
        return language in self._index

    def is_suppressing(
        self, language: str, name: str, arguments: Sequence[AnnotationArgument]
    ) -> bool:
        """Return whether annotation *name* with *arguments* suppresses.

        Author: Ron Webb
        Since: 2.0.0
        """
        rules = self._index.get(language, {}).get(name, [])
        return any(rule.matches(arguments) for rule in rules)


def _string_list(raw: object, where: str) -> list[str]:
    """Return *raw* as a non-empty list of strings or raise ``ValueError``.

    Author: Ron Webb
    Since: 2.0.0
    """
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(item, str) and item for item in raw)
    ):
        raise ValueError(f"{where} must be a non-empty list of non-empty strings.")
    return raw


def _parse_parameter(raw: object, where: str) -> ParameterRule:
    """Build a :class:`ParameterRule` from its JSON object.

    Author: Ron Webb
    Since: 2.0.0
    """
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where} must be an object.")
    match = raw.get("match", MATCH_EXISTS)
    if match not in MATCH_MODES:
        raise ValueError(
            f"{where}: 'match' must be one of {sorted(MATCH_MODES)}, got {match!r}."
        )
    name = raw.get("name")
    if name is not None and (not isinstance(name, str) or not name):
        raise ValueError(f"{where}: 'name' must be a non-empty string.")
    values = _string_list(raw.get("values"), f"{where}: 'values'")
    return ParameterRule(
        values=frozenset(value.lower() for value in values), match=match, name=name
    )


def _parse_annotation(
    raw: object, index: int, supported_languages: Collection[str]
) -> AnnotationRule:
    """Build an :class:`AnnotationRule` from its JSON object.

    Author: Ron Webb
    Since: 2.0.0
    """
    where = f"annotations[{index}]"
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where} must be an object.")
    name = raw.get("name")
    if not isinstance(name, str) or not name:
        raise ValueError(f"{where}: 'name' must be a non-empty string.")
    languages = _string_list(raw.get("languages"), f"{where}: 'languages'")
    unsupported = sorted(set(languages) - set(supported_languages))
    if unsupported:
        raise ValueError(
            f"{where}: unsupported language(s) {unsupported}; "
            f"supported: {sorted(supported_languages)}."
        )
    parameters = raw.get("parameters", [])
    if not isinstance(parameters, list):
        raise ValueError(f"{where}: 'parameters' must be a list.")
    return AnnotationRule(
        name=name,
        languages=frozenset(languages),
        parameters=tuple(
            _parse_parameter(parameter, f"{where}.parameters[{position}]")
            for position, parameter in enumerate(parameters)
        ),
    )


def parse_annotation_rules(
    data: object, supported_languages: Collection[str] = tuple(ANNOTATION_NODE_TYPES)
) -> AnnotationRuleSet:
    """Build an :class:`AnnotationRuleSet` from decoded JSON *data*.

    Raises ``ValueError`` when *data* does not follow the documented format.

    Author: Ron Webb
    Since: 2.0.0
    """
    if not isinstance(data, Mapping) or not isinstance(data.get("annotations"), list):
        raise ValueError("Top level must be an object with an 'annotations' list.")
    return AnnotationRuleSet(
        [
            _parse_annotation(raw, index, supported_languages)
            for index, raw in enumerate(data["annotations"])
        ]
    )


def load_annotation_rules(path: Path) -> AnnotationRuleSet:
    """Read and validate the suppression annotation JSON file at *path*.

    Author: Ron Webb
    Since: 2.0.0
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {path}: {error}") from error
    try:
        return parse_annotation_rules(data)
    except ValueError as error:
        raise ValueError(
            f"Invalid suppression annotations in {path}: {error}"
        ) from error


@lru_cache(maxsize=1)
def default_annotation_rules() -> AnnotationRuleSet:
    """Return the rules from the configured ``suppression_annotations.json``.

    Author: Ron Webb
    Since: 2.0.0
    """
    return load_annotation_rules(Path(SUPPRESSION_ANNOTATIONS_PATH))
