# Feature Specification: Search Path List File

**Feature Branch**: `001-search-path-list`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "Add an optional parameter --search-path-list that behaves like a
--target-list but for --search-path parameter. If it is used, it must also require the
--search-path-dir. The file that will be provided to the --search-path must be a list of
directories. Each directory must be a separate line. When the directory is being processed, it
must be prefixed with the --search-path-dir." (source: [intent.md](intent.md))

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Search directories listed in a file (Priority: P1)

A developer keeps the directories to be searched for symbol references in a text file, one per
line. They run the scan with `--search-path` naming that file, add `--search-path-list`, and give
the common parent directory with `--search-path-dir`. Each listed directory, prefixed with that
parent, is searched exactly as if it had been typed into `--search-path`.

**Why this priority**: This is the whole purpose of the feature: replacing a long, error-prone
command line with a reusable list.

**Independent Test**: Create a parent directory with two subdirectories that each reference an
otherwise unused symbol, list both in a file, run the scan, and confirm neither symbol is
reported.

**Acceptance Scenarios**:

1. **Given** a list file naming `templates` and `scripts`, **When** the user runs the scan with
   `--search-path <file> --search-path-list --search-path-dir <parent>`, **Then** the directories
   `<parent>/templates` and `<parent>/scripts` are searched.
2. **Given** the same setup, **When** the scan finishes, **Then** the findings are the same as
   when both full directory paths are named in `--search-path`.
3. **Given** a list file with blank lines, lines starting with `#`, and entries with surrounding
   spaces, **When** the scan runs, **Then** blank and `#` lines are skipped and the spaces are
   ignored.
4. **Given** `--search-ext` is also supplied, **When** the scan runs, **Then** it narrows the
   files searched in the listed directories as it does for `--search-path` today.

---

### User Story 2 - Clear errors for incorrect option use (Priority: P2)

A developer who combines the options incorrectly is told what is missing or wrong before any
scanning starts, instead of getting a misleading report.

**Why this priority**: A search that silently does not happen makes used symbols look unused,
which can lead to deleting live code.

**Independent Test**: Run each invalid combination and confirm a usage error is shown, the exit
status is non-zero, and no report is written.

**Acceptance Scenarios**:

1. **Given** `--search-path-list` without `--search-path-dir`, **When** the user runs the
   command, **Then** it stops with an error saying `--search-path-dir` is required.
2. **Given** `--search-path-dir` without `--search-path-list`, **When** the user runs the
   command, **Then** it stops with an error saying `--search-path-list` is required.
3. **Given** `--search-path-list` without `--search-path`, or with a `--search-path` value that is
   not a single existing file, **When** the user runs the command, **Then** it stops with an error
   saying `--search-path` must name one existing file.
4. **Given** a `--search-path-dir` that is not an existing directory, **When** the user runs the
   command, **Then** it stops with an error naming that value.
5. **Given** a list file with entries that are missing, are files, or are rooted paths (FR-007),
   **When** the user runs the command, **Then** it stops with an error naming those entries.
6. **Given** a list file containing only blank and `#` lines, **When** the user runs the command,
   **Then** it stops with an error saying the file lists no directories.

---

### Edge Cases

- A listed directory does not exist, or is a file rather than a directory: the run stops with an
  error naming every such entry.
- A listed entry is rooted (FR-007): the run stops with an error naming every such entry.
- The list file cannot be read or is not UTF-8 text: the run stops with an error giving the
  cause.
- The list file has no entries after blank and `#` lines are removed: the run stops with an
  error.
- The same directory is listed more than once: the findings are the same as if it were listed
  once.
- A listed directory contains spaces or a semicolon: the whole line is one directory.
- A list entry contains `*` or `?`: it is taken literally, with no pattern expansion.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The command MUST offer an optional `--search-path-list` switch under which
  `--search-path` must name one existing file listing directories, checked as `--target-list`
  checks `PATH`.
- **FR-002**: The command MUST offer a `--search-path-dir` option that takes one existing
  directory.
- **FR-003**: `--search-path-list` and `--search-path-dir` MUST only be accepted together; using
  either one alone MUST stop the run with a usage error.
- **FR-004**: `--search-path-list` MUST stop the run with a usage error when `--search-path` is
  missing or is not a single existing file.
- **FR-005**: The list file MUST be read as one directory per line, ignoring surrounding spaces,
  blank lines, and lines starting with `#`, matching `--target-list`.
- **FR-006**: Each listed directory MUST be prefixed with the `--search-path-dir` directory before
  it is searched.
- **FR-007**: A listed entry that is rooted (starts with `/`, `\`, or a drive letter), does not
  exist once prefixed, or is not a directory MUST stop the run with a usage error naming every
  invalid entry.
- **FR-008**: A list file with no directory entries MUST stop the run with a usage error.
- **FR-009**: The listed directories MUST be searched with the same matching, extension
  filtering, and ignore rules that `--search-path` applies today.
- **FR-010**: All usage errors introduced by this feature MUST be reported before scanning starts
  and MUST leave no report.
- **FR-011**: Without `--search-path-list`, the behaviour of `--search-path` MUST be unchanged.
- **FR-012**: The behaviour of `--target-list` MUST be unchanged, and it MUST work together with
  `--search-path-list` in the same run.
- **FR-013**: The command help and user documentation MUST describe both new options.
- **FR-014**: The feature MUST work on Windows, Linux, and macOS.

### Key Entities

- **Search directory list file**: a plain text file with one directory per line, each relative to
  the search base directory.
- **Search base directory**: the directory given by `--search-path-dir`, placed in front of every
  listed entry.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can search any number of directories with a command whose length does not
  grow with the number of directories.
- **SC-002**: For the same set of directories, a list-file run reports exactly the same findings
  as a run that names them all in `--search-path`.
- **SC-003**: 100% of the invalid option combinations in User Story 2 stop with a message that
  names the option to fix.
- **SC-004**: Existing commands that do not use the new options produce the same results as before.

## Assumptions

- `--search-path-list` is a switch with no value of its own, like `--target-list`.
- A relative list file path or `--search-path-dir` is resolved from the current working directory.
- The list file is UTF-8 text, as for `--target-list`.
- Out of scope: a directory prefix for `--target-list`, individual files as list entries,
  wildcard or glob patterns, and any change to how symbols are matched.
- The quality gates in the project constitution (lint score and minimum test coverage) apply.
