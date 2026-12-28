# Implementation Plan: Search Path List File

**Branch**: `001-search-path-list` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-search-path-list/spec.md`

## Summary

Add a `--search-path-list` switch and a `--search-path-dir` option. With the switch,
`--search-path` names a file that lists directories, one per line; each is joined to the
`--search-path-dir` directory. The resulting directories go into the existing search pipeline
unchanged, so matching, extension filtering and ignore rules need no work.

Reading and validating the list moves into a new `code_prune/list_file.py` module.
`--target-list` reuses its line reader, and `cli.py` turns validation failures into usage errors
before any file is scanned. Decisions are recorded in [research.md](./research.md).

## Technical Context

**Language/Version**: Python `>=3.14`

**Primary Dependencies**: Click (options and usage errors); standard library `pathlib`. No new
dependencies.

**Storage**: Plain UTF-8 text list file (read only). The SQLite scratch database is unchanged.

**Testing**: pytest with `click.testing.CliRunner`, pytest-cov

**Target Platform**: Windows, Linux, macOS

**Project Type**: Command-line tool (single package)

**Performance Goals**: No change to scan or search speed; the list is read and checked once.

**Constraints**: Existing `--search-path` and `--target-list` behaviour unchanged; all new usage
errors raised before scanning; pylint 10.00/10; coverage at least 80%.

**Scale/Scope**: One new module (two functions), two CLI options and documentation. The version
stays at 2.2.0.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Pre-research | Post-design | How the design meets it |
|------|--------------|-------------|-------------------------|
| I. DRY | Pass | Pass | One line reader serves both list options; listed directories reuse `_build_searcher`. |
| II. SOLID | Pass | Pass | List handling is its own module; `main` delegates to one new private helper. |
| III. Composition over inheritance | Pass | Pass | Two plain functions; no classes or inheritance. |
| IV. Dependency injection | Pass | Pass | Functions take the file and base directory as parameters; no global state or new collaborators. |
| Technical constraints | Pass | Pass | Type hints, docstrings, new module mirrored by a test module, no new dependencies. |
| Quality gates | Pass | Pass | black, pylint and pytest with coverage run as in CI. |

No violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-search-path-list/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/cli.md     # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
code_prune/
├── list_file.py            # NEW: read_list_file, resolve_search_dirs
└── cli.py                  # two options, _resolve_search_paths, _read_target_list reuse

tests/
├── test_list_file.py       # NEW: reading and validation rules
└── test_cli.py             # option combinations and end-to-end search

README.md                   # options table, example
CHANGELOG.md                # added to the unreleased 2.2.0 entry
AGENTS.md                   # Tree entry for list_file.py
```

**Structure Decision**: Keep the single `code_prune` package. The list rules get their own module,
mirrored by `tests/test_list_file.py`; only option wiring and error translation stay in `cli.py`.

## Complexity Tracking

No constitution violations to justify.
