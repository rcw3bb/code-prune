"""Baseline files that pin known findings so that only new ones are reported.

Adopting a dead-code scanner on an existing project otherwise means reading
hundreds of pre-existing findings before the first new one. A baseline records
what was already there, and later runs report only what changed.

A finding is identified by ``(category, file, name)`` rather than by its line
and column, because those move whenever unrelated code is edited above it. Two
findings that share all three values (say, two unused locals called ``tmp`` in
one file) are told apart by counting: a baseline pins at most as many findings
per key as it recorded, so deleting one of them and adding another still shows
the difference.

Author: ghostfix-pm
Since: 2.2.0
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

#: ``(category, file, name)`` identity of a finding, independent of its position.
BaselineKey = tuple[str, str, str]

_DEFAULT_COUNT = 1


def _normalise_path(raw: str) -> str:
    """Return *raw* with Windows directory separators folded to ``/``.

    Baselines are committed and read on other machines, so a report produced on
    Windows must match one produced on Linux for the same file.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    return raw.replace("\\", "/")


def finding_key(finding: Mapping[str, object]) -> BaselineKey:
    """Return the :data:`BaselineKey` identifying *finding*.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    return (
        str(finding["category"]),
        _normalise_path(str(finding["file"])),
        str(finding["name"]),
    )


def _empty_counts() -> dict[BaselineKey, int]:
    """Return an empty count mapping (default factory for dataclass fields).

    Author: ghostfix-pm
    Since: 2.2.0
    """
    return {}


@dataclass(frozen=True)
class Baseline:
    """Known findings, counted by ``(category, file, name)``.

    Author: ghostfix-pm
    Since: 2.2.0
    """

    counts: dict[BaselineKey, int] = field(default_factory=_empty_counts)

    @classmethod
    def from_findings(cls, findings: Iterable[Mapping[str, object]]) -> Baseline:
        """Build a baseline that pins every finding in *findings*.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        counts: dict[BaselineKey, int] = {}
        for finding in findings:
            key = finding_key(finding)
            counts[key] = counts.get(key, 0) + 1
        return cls(counts)

    @property
    def size(self) -> int:
        """Return the number of findings this baseline pins.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        return sum(self.counts.values())

    def split(
        self, findings: list[dict[str, object]]
    ) -> tuple[list[dict[str, object]], int]:
        """Return ``(new_findings, suppressed)`` for *findings*.

        A finding is suppressed while the baseline still has an unused count
        for its key; anything beyond the recorded count is reported as new.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        remaining = dict(self.counts)
        new_findings: list[dict[str, object]] = []
        suppressed = 0
        for finding in findings:
            key = finding_key(finding)
            pinned = remaining.get(key, 0)
            if pinned:
                remaining[key] = pinned - 1
                suppressed += 1
            else:
                new_findings.append(finding)
        return new_findings, suppressed

    @classmethod
    def from_payload(cls, data: object, source: str) -> Baseline:
        """Build a baseline from decoded JSON *data*, validating every entry.

        *source* names the file being read and appears in every error message.
        ``count`` is optional and defaults to ``1``.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        if not isinstance(data, Mapping) or not isinstance(data.get("findings"), list):
            raise ValueError(f"{source}: expected an object with a 'findings' list.")
        counts: dict[BaselineKey, int] = {}
        for index, entry in enumerate(data["findings"]):
            key, count = _parse_entry(entry, index, source)
            counts[key] = counts.get(key, 0) + count
        return cls(counts)

    @classmethod
    def load(cls, path: Path) -> Baseline:
        """Read and validate the baseline JSON file at *path*.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON in {path}: {error}") from error
        return cls.from_payload(data, str(path))

    def to_payload(self, generated: str) -> dict[str, object]:
        """Return this baseline as a JSON-serialisable report object.

        Entries are sorted so that regenerating an unchanged baseline produces
        an identical file.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        entries = [
            {"category": category, "file": path, "name": name, "count": count}
            for (category, path, name), count in sorted(self.counts.items())
        ]
        return {
            "application": "code-prune",
            "version": __version__,
            "generated": generated,
            "findings": entries,
        }

    def save(self, path: Path, generated: str) -> None:
        """Write this baseline to *path* as indented JSON.

        Author: ghostfix-pm
        Since: 2.2.0
        """
        Path(path).write_text(
            json.dumps(self.to_payload(generated), indent=2) + "\n", encoding="utf-8"
        )


def _parse_entry(entry: object, index: int, source: str) -> tuple[BaselineKey, int]:
    """Return the ``(key, count)`` recorded by one baseline *entry*.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    where = f"{source}: findings[{index}]"
    if not isinstance(entry, Mapping):
        raise ValueError(f"{where} must be an object.")
    category = _required_text(entry, "category", where)
    path = _required_text(entry, "file", where)
    name = _required_text(entry, "name", where)
    count = entry.get("count", _DEFAULT_COUNT)
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError(f"{where}: 'count' must be an integer >= 1.")
    return (category, _normalise_path(path), name), count


def _required_text(entry: Mapping[str, object], name: str, where: str) -> str:
    """Return the non-empty string stored under *name*, or raise ``ValueError``.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    value = entry.get(name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where}: '{name}' must be a non-empty string.")
    return value
