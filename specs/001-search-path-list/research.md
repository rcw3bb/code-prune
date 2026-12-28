# Research: Search Path List File

The Technical Context had no unknowns. These are the design decisions.

## 1. Where the list logic lives

- **Decision**: New module `code_prune/list_file.py` with `read_list_file` (lines of a list file)
  and `resolve_search_dirs` (entries plus base directory to validated directories).
- **Rationale**: Parsing and validating a file is a separate responsibility from option wiring
  (Constitution II), and `cli.py` is already about 790 lines against pylint's 1000-line limit.
- **Alternatives considered**: Private helpers in `cli.py` (mixes responsibilities); a class
  (there is no state to hold).

## 2. Sharing the line rules with `--target-list`

- **Decision**: `cli._read_target_list` keeps its signature and builds its paths from
  `read_list_file`.
- **Rationale**: One definition of "strip, skip blank and `#` lines" (Constitution I) with no
  behaviour change for `--target-list`.
- **Alternatives considered**: Copying the loop (duplication); removing `_read_target_list`
  (churn in existing tests for no gain).

## 3. Detecting rooted entries

- **Decision**: An entry is rooted when `PureWindowsPath(entry).anchor` is not empty.
- **Rationale**: It recognises `/x`, `\x`, `C:x`, `C:\x` and UNC paths on every platform, as
  FR-007 requires. `Path` on Linux would not recognise `\x` or drive letters.
- **Alternatives considered**: `Path.is_absolute()` (false for `/x` on Windows, so the prefix
  would be silently discarded); a regular expression (re-implements the standard library).
- **Consequence**: On Linux and macOS, a directory whose name starts with one character and a
  colon (such as `a:b`) is rejected.

## 4. Reporting errors

- **Decision**: `resolve_search_dirs` raises `ValueError` listing every invalid entry with its
  reason, or saying the file lists no directories. `cli.py` converts it to `click.UsageError`
  (exit status 2), before file discovery. An unreadable or non-UTF-8 list file is reported the
  same way.
- **Rationale**: Keeps the module free of Click, matching how `Baseline.load` reports problems.
- **Alternatives considered**: Raising `click.UsageError` inside the module; stopping at the
  first bad entry (the spec requires all of them).

## 5. Validating `--search-path-dir` and the list file

- **Decision**: `--search-path-dir` uses `click.Path(exists=True, file_okay=False)`. In list
  mode, the `--search-path` value must resolve to exactly one existing file, using the same check
  as `--target-list`, extracted into one helper.
- **Rationale**: Click already names the bad value; the shared check avoids a second copy.
- **Alternatives considered**: Hand-written directory checks.

## 6. Encoding of the list file

- **Decision**: The search list is read with `utf-8-sig`, so a byte order mark is ignored.
  `--target-list` keeps reading with `utf-8`; the encoding is a parameter of `read_list_file`.
- **Rationale**: Windows PowerShell 5.1 and some editors write a BOM, which would otherwise make
  the first entry "not found" with no visible reason. FR-012 forbids changing `--target-list`.
- **Alternatives considered**: Plain `utf-8` for both.

## 7. Release version

- **Decision**: No version increment; the feature ships as part of 2.2.0.
- **Rationale**: The project owner asked for no increment, and 2.2.0 is not yet released.
- **Alternatives considered**: 2.3.0 (rejected by the project owner).
