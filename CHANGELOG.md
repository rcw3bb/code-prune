# Changelog

## 2.2.0 - 2026-12-28

### Added

- Add finding baselines to report only newly introduced findings, with an option
  to fail when findings remain.
- Add `--search-path-list` and `--search-path-dir` to list the directories of
  `--search-path` in a file, one per line, under a common base directory.

### Changed

- Raise the minimum versions of `env-dir-bootstrap` (1.1.0), `click` (8.5.1),
  `braincraft` (1.3.2), `tree-sitter` (0.27.0), and `tree-sitter-gosu` (0.3.1).
- Raise the minimum development tool versions of `black` (26.12.0), `pylint`
  (4.2.1), and `pytest` (9.2.0).

### Fixed

- JavaScript and TypeScript aliased imports now bind only the local name.
- Invalid CLI values and symbol-ignore patterns now produce clear errors instead
  of crashing.

## 2.1.0 - 2026-12-05

### Added

- Gosu string interpolation in single-quoted strings now counts as a usage:
  both `'$name'` and `'${expr}'` (every identifier inside the expression), so
  symbols referenced only that way are no longer reported as unused. Escaped
  `\$` is ignored in both quote styles.
- Baseline support: `--write-baseline` records every finding of a run to a JSON
  file, and `--baseline` then reports only findings that file does not already
  contain. Findings are matched by category, file and name (not by line and
  column, which move with unrelated edits), and repeats of one key are matched
  by count. The suppressed count appears in the console line, the JSON report
  (`baseline-suppressed`) and the HTML summary.
- `--fail-on-findings` exits with status `1` when findings remain, so a build
  can fail only on newly introduced dead code once a baseline is committed.
- `code_prune/imports.py` holds the per-language import-binding rules that used
  to live in `scanner.py`.

### Fixed

- JavaScript/TypeScript aliased imports were bound twice: `import { a as b }`
  recorded both `a` (the exported name) and `b` (the local binding), so a used
  alias was reported as "Unused import 'a'" and an unused one produced two
  findings for a single statement. Only the local name of each clause is bound
  now.
- `--workers` below `1` raised `ValueError` from the thread pool after file
  discovery; it is rejected as a usage error instead.
- `--output ""` wrote a report to an unnamed `.json` file, and `--output-dir`
  pointing at an existing file raised `FileExistsError`; both are now reported
  as one-line errors.
- `--categories ""` selected nothing and printed `Found 0 finding(s)` for a file
  full of dead code; an empty selection is now a usage error.
- An invalid regex in `symbol_ignore` raised `re.PatternError` out of the scan;
  the loader now names the file, line and pattern, and the CLI reports it
  before scanning starts.

## 2.0.0 - 2026-12-04

### Added

- `suppression_annotations.json`: JSON configuration of the annotations that
  exempt declarations from `unused-symbol`. Each annotation lists one or more
  languages and optional parameter rules (`values`, optional `name`, and a
  `match` of `exists`, `in-array`, `in-array-only` or `in-all-arrays`). It is
  bootstrapped into `CODE_PRUNE_CONFIG_DIR` so it can be customised.
- Gosu `$name` string interpolation (double-quoted strings) now counts as a
  usage, so symbols referenced only that way are no longer reported as unused.

### Changed

- **Breaking:** the `@SuppressWarnings` (Java/Gosu) and `@Export` (Gosu) rules
  moved from hard-coded tables (`SUPPRESS_WARNINGS_NAME`,
  `SUPPRESS_WARNINGS_VALUES`, `EXPORT_ANNOTATION_NAMES` in
  `code_prune.language_tables`) into the default JSON file, which preserves the
  previous behaviour.

## 1.7.0 - 2026-11-29

### Changed

- `unused-symbol` no longer reports the methods and fields of a class that is
  itself reported as unused (in the same file); only the class is reported,
  since removing it removes its members. A class that is exempt (Gosu `@Export`,
  or `@SuppressWarnings("unused"|"all")` in Java/Gosu) likewise exempts all of
  its members.

## 1.6.0 - 2026-11-29

### Changed

- `unused-symbol` no longer reports Gosu declarations (classes, functions,
  fields) annotated with `@Export`.

## 1.5.0 - 2026-11-29

### Changed

- `unused-symbol` no longer reports overriding members: Java `@Override`, Gosu
  `override` / `@Override`, TypeScript `override`, and Python `@override` /
  `@typing.override` (including stacked decorators such as `@property`).
- `unused-symbol` no longer reports Java and Gosu declarations annotated with
  `@SuppressWarnings("unused")` or `@SuppressWarnings("all")` (string, array,
  or `value =` forms). An annotated class exempts all of its members.

## 1.4.0 - 2026-11-22

### Changed

- The `--search-path` textual symbol search now shows a live progress bar
  (file count and elapsed time) while it reads through the search files,
  instead of leaving the CLI apparently idle after the "Scanning" phase
  finishes.
- The `--search-path` search is much faster on large search sets: each file is
  tokenized once and matched against all candidate names at once (instead of
  testing every candidate against every file), and search files are read in
  parallel using `--workers`. File discovery also uses `os.scandir`.

## 1.3.0 - 2026-11-16

### Added

- `unused-symbol` now also reports unused fields/attributes (kind `field`):
  class-level fields in Python, JavaScript (including `#private`), TypeScript
  (including interface properties and constructor parameter properties), Java
  (including enum constants) and Gosu (`var` fields without an `as` alias), plus
  Python `self.x = ...` attributes assigned in methods.
- `--search-path` applies to fields with the same rule as methods: the field
  name and its enclosing class's name must both be found in the same file.
- `serialVersionUID` is ignored by the default `symbol_ignore`.

### Changed

- Private JavaScript/TypeScript property usages (`this.#x`) are now counted as
  identifier usages.
- `code_prune.log` now uses a `RotatingFileHandler` (10 MB per file, 10 backups)
  with UTF-8 encoding, instead of an unbounded, platform-default-encoded
  `FileHandler`.

## 1.2.0 - 2026-11-15

### Added

- `--search-path`: files and/or directories (separated by `;`) searched
  textually for each `unused-symbol` candidate. Symbols found there are no
  longer reported. Classes and functions/methods are both matched with a
  whole-word regex; a method additionally requires its enclosing class's name
  to be found in the same file. The symbol's own file is ignored and
  `.codepruneignore` rules apply.
- `--search-ext`: extensions of the files searched in `--search-path`
  (default: every text file). Requires `--search-path`.

## 1.1.0 - 2026-11-05

### Added

- `todo-marker` category: `TODO`/`FIXME`/`XXX` comments are reported separately
  from `obsolete` since they are not necessarily obsolete.
- `--categories` now accepts `unused-import`, `unused-local` and `unused-symbol`
  explicitly; `unused` remains as shorthand for all three.
- `category-counts` in the JSON report, and per-category counts in the HTML
  report category filter dropdown.
- A `.codepruneignore` in the target path extends the configured ignore
  patterns; it is not affected by `config.ini`.

### Changed

- The HTML report's category filter is now a dropdown of the categories present
  in the report (with counts).
- Only supported source files are read; all other files are skipped.
- `obsolete` now covers `@deprecated`-style markers and `deprecated` comments
  only (TODO/FIXME/XXX moved to `todo-marker`).
- README: installation uses `pip install code-prune`; Poetry instructions moved
  to a Development section.

### Fixed

- Comments following a terminating statement are no longer reported as
  unreachable code.
- Documentation comments (Javadoc/JSDoc `/** ... */`) are no longer reported as
  commented-out code.

## 1.0.0 - 2026-11-01

### Added

- Core dead-code CLI: `code-prune <path> [options]`, built on Click and Rich,
  mirroring the `litscan` basis project's architecture.
- Tree-sitter based detection across Python, JavaScript, TypeScript, Java,
  and Gosu for five categories of findings: unreachable code, unused imports
  & local variables, cross-file unused functions/classes/methods, obsolete
  (`@deprecated`/TODO/FIXME) markers, and commented-out code.
- `config.ini` with an `[override] ignore-file` setting, a bundled
  `.codepruneignore` (gitignore-style path exclusions), and a bundled
  `symbol_ignore` (regex symbol-name exclusions for unused-symbol findings).
- SQLite-backed `SessionStore` for concurrent per-file scanning and a
  SQL-aggregated cross-file "unused symbol" resolution pass.
- JSON and HTML report output via `--format`.

### Fixed

- Upgraded `tree-sitter-gosu` to `>=0.3.0,<0.4.0`, which decomposes `${...}`
  string interpolation into real `interpolation`/`identifier` nodes. This
  resolves a false-positive `unused-local`/`unused-import`/`unused-symbol`
  finding for Gosu names referenced only inside string interpolation (e.g.
  `"... ${myVar} ..."`).
