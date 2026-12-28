<!--
Sync Impact Report (temporary; remove before committing this amendment)

- Version change: unversioned template → 1.0.0 (initial adoption)
- Modified principles: none (initial adoption)
- Added principles:
  - I. Don't Repeat Yourself (DRY)
  - II. SOLID Design
  - III. Composition Over Inheritance
  - IV. Dependency Injection
- Added sections: Technical Constraints; Development Workflow and Quality Gates; Governance
- Removed sections: fifth principle slot of the template (four principles were requested)
- Follow-up TODOs: none. Existing code has not been audited against these principles.
-->

# code-prune Constitution

## Core Principles

### I. Don't Repeat Yourself (DRY)

- Each piece of logic, data, or business rule MUST have exactly one authoritative definition.
- A change MUST reuse or extend existing code before adding a parallel implementation.
- Behaviour shared by two or more call sites MUST be extracted into one function, class, or
  data table. Code that only looks alike but changes for different reasons MAY stay separate.

**Rationale**: Duplicated logic drifts apart, so a fix in one copy leaves the others wrong.

### II. SOLID Design

- **Single Responsibility**: each module and class MUST have one reason to change. Large
  methods MUST be decomposed into smaller private ones.
- **Open/Closed**: a new variant of existing behaviour SHOULD be added through data or a new
  implementation, not by adding branches to stable code.
- **Liskov Substitution**: every implementation MUST be usable wherever its abstraction is
  expected, without the caller checking its concrete type.
- **Interface Segregation**: interfaces MUST contain only the members their clients use.
- **Dependency Inversion**: high-level logic MUST depend on abstractions or passed-in
  collaborators, not on details it constructs itself (see Principle IV).

**Rationale**: Small, replaceable units keep the detectors and reporting easy to change and
test on their own.

### III. Composition Over Inheritance

- Behaviour MUST be reused by composing objects or functions, not by inheriting from a
  concrete class.
- Inheritance is permitted only to satisfy a contract: a `Protocol` or abstract base class,
  or a base type required by the language or a library (for example, an exception).
- Any other inheritance MUST be justified in the feature plan under Complexity Tracking.

**Rationale**: Composition avoids the hidden coupling and fragile hierarchies that
implementation inheritance creates.

### IV. Dependency Injection

- Collaborators that perform I/O, hold state, or have alternative implementations MUST be
  passed in through constructor or function parameters.
- Business logic MUST NOT create such collaborators itself or reach them through mutable
  global state. They are wired together at the entry point (`code_prune/cli.py`).
- Value objects, standard data structures, and stateless helpers MAY be created directly.
- Injection MUST use plain parameters; a DI framework MUST NOT be added without a
  justification in the feature plan.

**Rationale**: Injected collaborators can be replaced in tests and changed without editing
the code that uses them.

## Technical Constraints

- The project targets Python `>=3.14` and is packaged with Poetry using PEP 621 metadata.
- Dependencies MUST be managed with `poetry add` (`--group dev` for development tools).
- All arguments and return values MUST have type hints; abstract collection types MUST come
  from `collections.abc`, not deprecated `typing` aliases.
- Every module, class, and method MUST have a docstring. Module docstrings MUST include
  `Author` and `Since`.
- New modules MUST be placed in `code_prune/` and mirrored by a `test_*.py` module in `tests/`.
- Modules that log MUST use `logenrich`'s `setup_logger` with `conf_dir=CONF_DIR`.

## Development Workflow and Quality Gates

Every change MUST pass these gates before merge; CI enforces them on each push and pull
request:

- `poetry run black --check code_prune`
- `poetry run pylint code_prune` (score 10.00/10)
- `poetry run pytest --cov=code_prune tests --cov-fail-under=80`

A release version bump MUST update `CHANGELOG.md` (Keep a Changelog format) and the version
badge in `README.md`.

## Governance

- This constitution takes precedence over other project practices. `AGENTS.md` provides
  day-to-day development guidance and MUST NOT contradict it.
- **Amendments**: a change MUST be made to this file, state its reason in the commit or pull
  request, and be approved by the project owner. It MUST include a migration note when
  existing code or specs no longer comply.
- **Versioning**: semantic versioning. MAJOR removes or redefines a principle in an
  incompatible way; MINOR adds or materially expands a principle or section; PATCH clarifies
  wording without changing meaning.
- **Compliance review**: each feature plan's Constitution Check and each pull request review
  MUST verify compliance. Any deviation MUST be justified in writing.

**Version**: 1.0.0 | **Ratified**: 2026-12-28 | **Last Amended**: 2026-12-28
