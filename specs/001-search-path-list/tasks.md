---

description: "Task list for the search path list file feature"
---

# Tasks: Search Path List File

**Input**: Design documents from `specs/001-search-path-list/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/cli.md](./contracts/cli.md),
[quickstart.md](./quickstart.md)

**Tests**: Included. The constitution requires a test module for each new module, and the plan
sets an 80% coverage gate. Write each story's tests first and see them fail.

**Organization**: Tasks are grouped by user story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1 or US2, from spec.md

## Phase 1: Setup

- [X] T001 Run `poetry install` and the three quality gates in
  `specs/001-search-path-list/quickstart.md` to record a green baseline

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: The shared line reader and list-file check that both stories use, with no behaviour
change for `--target-list`.

- [X] T002 Create `tests/test_list_file.py` with failing tests for `read_list_file`: strips each
  line, skips blank and `#` lines, keeps `;`, spaces inside a line, `*` and `?` literally, and
  ignores a byte order mark only when called with `utf-8-sig`
- [X] T003 Create `code_prune/list_file.py` (module docstring with `Author: Ron Webb` and
  `Since: 2.2.0`) with `read_list_file(list_file: Path, encoding: str = "utf-8") -> list[str]`,
  applying `data-model.md` `Search directory list file.Line`,
  `Search directory list file.Ignored lines` and `Search directory list file.Entry`
- [X] T004 In `code_prune/cli.py`, build `_read_target_list` from `read_list_file`, and extract
  the "exactly one existing file" check in `main` into
  `_require_list_file(paths: list[Path], message: str) -> Path`, keeping the `--target-list`
  message unchanged; existing tests in `tests/test_cli.py` must pass without edits

**Checkpoint**: All existing tests pass.

---

## Phase 3: User Story 1 - Search directories listed in a file (Priority: P1) 🎯 MVP

**Goal**: Directories listed in a file, each joined to `--search-path-dir`, are searched as if
typed into `--search-path`.

**Independent Test**: Quickstart scenarios 1 to 3: 2 findings without a search path, 0 with the
list file, and the same findings as naming both directories in `--search-path`.

### Tests for User Story 1

- [X] T005 [P] [US1] In `tests/test_list_file.py`, add failing tests that `resolve_search_dirs`
  returns `<base>/<entry>` in file order, including nested entries written with `/`. Create each
  listed directory under `tmp_path`, so the tests still pass after T012 adds validation
- [X] T006 [P] [US1] In `tests/test_cli.py`, add failing end-to-end tests: listed directories
  suppress referenced symbols; findings equal those of the direct `--search-path` form (SC-002);
  comments, blank lines, surrounding spaces and a byte order mark are accepted; `--search-ext`
  narrows the listed directories; and `--target-list` works in the same run (FR-012). A
  `.codepruneignore` in a listed directory excludes files as it does for `--search-path`

### Implementation for User Story 1

- [X] T007 [US1] In `code_prune/list_file.py`, add
  `resolve_search_dirs(entries: Sequence[str], base_dir: Path) -> list[Path]`, joining each
  `data-model.md` `Search directory list file.Entry` to the base directory
- [X] T008 [US1] In `code_prune/cli.py`, add the `--search-path-list` switch and the
  `--search-path-dir` option to `main`, with help text, using
  `click.Path(exists=True, file_okay=False, path_type=Path)` for `data-model.md`
  `Search base directory.value`. Update the `--search-path` help to mention
  `--search-path-list`
- [X] T009 [US1] In `code_prune/cli.py`, add
  `_resolve_search_paths(search_path: str, use_list: bool, base_dir: Path | None) -> list[Path]`
  and call it from `main` in place of `_parse_paths(search_path)`. Without the switch it returns
  `_parse_paths(search_path)`; with it, it uses `_require_list_file` with the single-file
  message in `contracts/cli.md`, reads with `utf-8-sig`
  (`data-model.md` `Search directory list file.Encoding`) and returns `resolve_search_dirs`

**Checkpoint**: Valid list-file runs work. Invalid input is not yet rejected, so do not release
before User Story 2.

---

## Phase 4: User Story 2 - Clear errors for incorrect option use (Priority: P2)

**Goal**: Every invalid combination or list stops with a usage error before scanning.

**Independent Test**: Run each row of the Errors table in `contracts/cli.md`: exit status 2, the
stated message, and no report written.

### Tests for User Story 2

- [X] T010 [P] [US2] In `tests/test_list_file.py`, add failing tests that `resolve_search_dirs`
  raises `ValueError` for rooted entries (`/x`, `\x`, `C:x`), missing entries and file entries,
  names all of them in one message, and rejects an empty entry list
- [X] T011 [P] [US2] In `tests/test_cli.py`, add failing tests for each row of the Errors table
  in `specs/001-search-path-list/contracts/cli.md`, asserting exit status 2, the message and that
  no report exists. The `--search-path-dir` and single-file rows may already pass after User
  Story 1; the others must fail first

### Implementation for User Story 2

- [X] T012 [US2] In `code_prune/list_file.py`, make `resolve_search_dirs` validate `data-model.md`
  `Entry.rooted` (via `PureWindowsPath(entry).anchor`), `Entry.exists` and `Entry.directory`,
  collecting every failure, and require at least one `Search directory list file.Entry`. The
  `ValueError` message is the full text from `contracts/cli.md` for that case
- [X] T013 [US2] In `code_prune/cli.py`, raise `click.UsageError` with the messages in
  `contracts/cli.md` from `_resolve_search_paths`: each option without the other, and a
  `--search-path` that is not one existing file. Convert errors from reading and from resolving
  in separate `try` blocks, because `UnicodeDecodeError` is also a `ValueError`. Pass the
  message from `resolve_search_dirs` through unchanged

**Checkpoint**: Both stories work; quickstart scenarios 4 to 6 pass.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T014 [P] In `README.md`, add both options to the options table with an example and set the
  version badge unchanged (FR-013). Update the `--search-path` table row to match
- [X] T015 [P] Add the feature to the unreleased `2.2.0` entry in `CHANGELOG.md`
- [X] T016 [P] Keep the version at 2.2.0 (user decision): make no change to the version in
  `pyproject.toml` or `code_prune/__init__.py`
- [X] T017 [P] In `AGENTS.md`, add `code_prune/list_file.py` to the Tree and record any session
  learnings
- [X] T018 Run every scenario and quality gate in `specs/001-search-path-list/quickstart.md` on
  Windows (CI covers Linux) and record macOS as unverified in the pull request

---

## Dependencies & Execution Order

```text
T001 -> T002 -> T003 -> T004 -> US1 (T005-T009) -> US2 (T010-T013) -> Polish (T014-T018)
```

- **Foundational** blocks both stories.
- **US2 depends on US1**: it adds validation to the functions and options US1 creates.
- **Within a story**: tests, then `code_prune/list_file.py`, then `code_prune/cli.py`.
- **T018** runs last.

## Parallel Examples

```text
User Story 1:  T005 (tests/test_list_file.py)  +  T006 (tests/test_cli.py)
User Story 2:  T010 (tests/test_list_file.py)  +  T011 (tests/test_cli.py)
Polish:        T014  +  T015  +  T016  +  T017
```

## Implementation Strategy

1. **MVP**: Setup, Foundational and User Story 1, then validate with scenarios 1 to 3.
2. **Release increment**: add User Story 2; a silently skipped directory would make used code
   look unused, so both stories ship together.
3. **Finish**: documentation and the full quickstart.

## Notes

- New methods and modules take `Since: 2.2.0` in their docstrings.
- Tests must not depend on the operating system; CI runs on Linux only.

## Phase 6: Convergence

- [X] T019 CRITICAL: Add a docstring to the nested `_deny` stub in `tests/test_cli.py` per
  Constitution: Technical Constraints (contradicts)
- [X] T020 CRITICAL: In `tests/test_cli.py`, make `_make_list_search` reuse the project and
  reference files of `_make_search_project`, and make `_unused_symbol_names` read the report
  through `_findings`, per Constitution I (contradicts)
- [ ] T021 Record in the pull request description that macOS is unverified, and confirm that the
  Linux CI run passes, per FR-014 and T018 (partial)
