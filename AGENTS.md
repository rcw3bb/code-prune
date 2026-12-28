## Purpose

`code-prune` is a Python `>=3.14` tool that finds unreachable, unused, and obsolete
code before it becomes technical debt. It is packaged with Poetry `2.2` using
PEP 621 metadata. Logging uses `logenrich` (`setup_logger`) and configuration
directory bootstrapping uses `env-dir-bootstrap` (`EnvDirBootstrap`), wired up in
`code_prune/__init__.py`, which exposes `CONF_DIR` and `__version__`.

- Install: `poetry install`
- Test + coverage: `poetry run pytest --cov=code_prune tests --cov-report html`
- Format + lint: `poetry run black code_prune; poetry run pylint code_prune`
- Lint must always score 10.00/10 (config in `.pylintrc`).
- Minimum test coverage: 80%.

## Tree

- code_prune/ — main package; all new modules go here
- code_prune/__init__.py — defines `__version__`, bootstraps `CONF_DIR` via `env-dir-bootstrap`; exposes `PATH_IGNORE_PATH`/`SYMBOL_IGNORE_PATH`/`SUPPRESSION_ANNOTATIONS_PATH`
- code_prune/logging.ini — `logenrich` logging config, packaged as a resource (log file: `code_prune.log`)
- code_prune/config.ini — `[override] ignore-file` setting, packaged as a resource
- code_prune/.codepruneignore — bundled default gitignore-style path-ignore patterns
- code_prune/symbol_ignore — bundled default regex symbol-name-ignore patterns (for unused-symbol findings)
- code_prune/suppression_annotations.json — bundled default JSON of suppression annotations (name, languages, optional parameter rules with `exists`/`in-array`/`in-array-only`/`in-all-arrays`); bootstrapped into `CONF_DIR`, exposed as `SUPPRESSION_ANNOTATIONS_PATH`
- code_prune/annotation_config.py — loads/validates the annotation JSON into `AnnotationRuleSet` (`ParameterRule`/`AnnotationRule`/`AnnotationArgument`)
- code_prune/interpolation.py — Gosu `$name` string-interpolation usages
- code_prune/config.py — `Config` class reading `config.ini`
- code_prune/imports.py — per-language rules for the local names an import/uses clause binds (`import_bound_name_nodes`)
- code_prune/baseline.py — `Baseline`: pins known findings by `(category, file, name)` count so `--baseline` reports only new ones
- code_prune/parser.py — tree-sitter `Language`/`Parser` loader (Python, JavaScript, TypeScript, Java, Gosu)
- code_prune/language_tables.py — per-language tree-sitter node-type tables, `EXTENSION_TO_LANGUAGE`/`SUPPORTED_EXTENSIONS`
- code_prune/scanner.py — `Finding`/`Definition`/`ScanResult` + all detectors (unreachable, unused, obsolete, todo-marker, commented-out, class/function/field definitions) + `scan_file`
- code_prune/searcher.py — `SymbolSearcher`: textual search of `--search-path` files to suppress unused-symbol findings (whole-word regex; methods and fields also need their class name in the same file; own file skipped)
- code_prune/store.py — SQLite `SessionStore` (findings/definitions/identifiers tables, cross-file unused-symbol aggregation)
- code_prune/suppression.py — `is_exempt_symbol`: overrides (Java/Gosu/TS/Python) plus annotations configured in `suppression_annotations.json` get no `Definition`
- code_prune/reporter.py — JSON/HTML `write_outputs` (per-category counts, HTML category dropdown, `baseline-suppressed` when a baseline hid findings)
- code_prune/list_file.py — `read_list_file` (one-entry-per-line files, shared by `--target-list` and `--search-path-list`) + `resolve_search_dirs` (joins and validates listed search directories)
- code_prune/cli.py — Click CLI entry point (`code-prune` script, `code_prune.cli:main`); file discovery honours config ignore + target-level `.codepruneignore`; `--search-path-list`/`--search-path-dir`; `--baseline`/`--write-baseline`/`--fail-on-findings`
- tests/ — test package, mirrors `code_prune/` structure; modules named `test_*.py`
- tests/fixtures/cli_project/ — small multi-file fixture project for CLI end-to-end tests
- .github/workflows/tests.yml — CI: black --check, pylint, pytest (--cov-fail-under=80) on push/PR to any branch
- .github/workflows/publish.yml — CI: build and publish to PyPI on push to main
- .pylintrc — Pylint configuration (must score 10/10)
- pyproject.toml — PEP 621 project metadata, `[dependency-groups] dev`, `[tool.poetry]` packages/include
- CHANGELOG.md — Keep a Changelog format
- README.md — includes license and version badges
- LICENSE — MIT License
- specs/ — Spec Kit feature folders (`001-search-path-list/`: intent, spec, plan and design docs); `.specify/` holds the constitution and Spec Kit tooling

## Rules

- Place all new modules in `code_prune/`, mirrored by a `test_*.py` module in `tests/` in the same relative location.
- Use relative imports within the package.
- Add docstrings to every module, class, and method; include `Author: Ron Webb` and `Since: <version>` in module docstrings (add author/since to new methods/classes in existing modules only when the project version is not 1.0.0).
- Use type hints for all arguments and return values; use `collections.abc`, never deprecated `typing` aliases.
- Naming: snake_case for methods/variables, PascalCase for classes, UPPER_CASE for constants. Prefix private/protected members with `_`.
- Follow SOLID and DRY; prefer composition over inheritance; use dependency injection where applicable; decompose large methods into smaller private ones.
- Use `logenrich`'s `setup_logger` with `conf_dir=CONF_DIR` for any module that logs; do not hand-roll logging config.
- Use `python-dotenv` whenever reading `.env` values.
- Use `poetry add` / `poetry add --group dev` to manage dependencies — never hand-edit dependency version strings without re-running these.
- Never modify `pyproject.toml`'s `[tool.poetry]`, `[build-system]`, or dependency-group format without re-checking this file's Purpose section.
- Before releasing a version bump, update `CHANGELOG.md` (Keep a Changelog format) and the version badge in `README.md`.
- When you create or discover new files, update the Tree above.

## Note-taking

- After each task, log any correction, preference, or pattern learned.
- Write one dated line in plain language under a "Session learnings" note below;
  if none fits, add to Rules above instead.
  e.g. "Prefer X over Y for Z (learned 9/20)"
- 3+ related notes on one topic → create a `docs/` context file, move the notes
  there, and update the Tree. Keep this file under 100 lines.

### Session learnings

- Gosu `modifiers` is a *preceding sibling* of its declaration (so a `class_body`
  holds its members' modifiers as children); Java's is a child. Exempt
  declarations (override / `@SuppressWarnings`) are skipped at `Definition`
  creation in `scanner._BindingCollector`, not filtered later (learned 11/29).
- Tree-sitter grammar node types/fields (e.g. import binding shape, dead
  "false" condition representation, class-vs-method name field type) vary
  subtly per language and should be verified empirically (parse a sample and
  print the tree) before hard-coding node-type tables in `scanner.py`
  (learned 11/1).
- `--categories` takes concrete finding categories (`unused-import`, `unused-local`,
  `unused-symbol`, ...); `unused` is only an alias expanded in `cli._parse_categories`
  (learned 11/5).
- Search-path checks are injected into `SessionStore.compute_unused_symbols` as a
  `SymbolSearcher` (batch `find_referenced`) so finding dicts/reports are unchanged;
  `discover_files(..., restrict_to_supported=False)` is used for search paths
  (learned 11/15).
- `Definition.enclosing_class` (direct parent class of a method, reset across
  nested functions) is threaded through `_collect_bindings`'s recursive walk,
  the `definitions` SQLite table (with an `ALTER TABLE` fallback for reused
  scratch DBs), and `SymbolSearcher`: a method candidate is only considered
  referenced when both its own name and its class name match in the same
  search file (learned 11/15).
- Unused fields reuse the same pipeline with `Definition.kind == "field"`
  (`_BindingCollector` in `scanner.py`; Python `self.x` is tracked via
  `_Scope.owner_class`). Keep `scanner.py` under pylint's 1000-line limit by
  putting pure-data tables in `language_tables.py` (learned 11/16).
- Long-running CLI phases get a live `rich.progress.Progress` bar (built via
  shared `cli._build_progress()`) instead of a bare `_console.status` spinner,
  so users see real file counts/elapsed time; `SymbolSearcher.find_referenced`
  and `SessionStore.compute_unused_symbols` both take an optional
  `on_progress` callback so the `--search-path` phase isn't silent on large
  search paths (learned 11/22).
- Suppression annotations are data, not code: add/alter them in
  `suppression_annotations.json` (languages must have entries in
  `language_tables.ANNOTATION_*` tables). Gosu `"$name"` is plain `string_content`
  (only `${expr}` becomes an `interpolation` node), so `interpolation.py` scans it
  with a regex; single-quoted Gosu strings are childless `string_literal` leaves
  whose `$name`/`${expr}` are also regex-scanned (learned 12/5). The user prefers
  minor version bumps for this work (1.8.0), not major.
- A JS/TS `import_specifier` binds its *last* identifier (the alias when
  present, else the imported name); the first is the exported name and must not
  be a binding (learned 12/4).
- Ask before bumping the version: the user declined a bump for
  `--search-path-list`, which joined the unreleased 2.2.0 entry (learned 12/29).
- `tree-sitter-gosu` pins the `tree-sitter` range it works with (0.3.1 needs
  `>=0.27.0`), so upgrade the two together (learned 12/28).
