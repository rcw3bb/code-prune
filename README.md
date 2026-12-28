# code-prune

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/rcw3bb/code-prune/blob/main/LICENSE) [![Version](https://img.shields.io/badge/Version-2.2.0-green.svg)](https://github.com/rcw3bb/code-prune/blob/main/CHANGELOG.md) [![Python](https://img.shields.io/badge/Python-3.14%2B-blue)](https://www.python.org/) [![PyPI](https://img.shields.io/badge/PyPI-code--prune-orange)](https://pypi.org/project/code-prune/)


A CLI tool that scans a codebase for unreachable, unused, and obsolete code,
helping you find dead code before it becomes technical debt.

## Features

`code-prune` parses source files with [tree-sitter](https://tree-sitter.github.io/tree-sitter/)
and reports six categories of findings across **Python, JavaScript,
TypeScript, Java, and Gosu**:

- **Unreachable code** — statements after `return`/`raise`/`throw`/`break`/
  `continue`, and `if` branches whose condition is a constant falsy literal
  (`False`/`false`/`0`). Comments are never reported as unreachable.
- **Unused imports & local variables** — per-file, syntactic detection of
  bindings that are never referenced again in the same file.
- **Unused functions/classes/methods/fields** — cross-file detection of
  definitions that are never referenced anywhere in the scanned project. Fields
  cover class-level fields in every language, Python `self.x` attributes,
  JavaScript `#private` fields, TypeScript interface properties and constructor
  parameter properties, and Java enum constants. When a class is itself unused
  only the class is reported, not its methods and fields.
- **Obsolete markers** — `@deprecated`/`@Deprecated`-style decorators and
  annotations, plus comments mentioning `deprecated`.
- **TODO markers** — `TODO`/`FIXME`/`XXX` comment tags (not necessarily
  obsolete, so reported separately).
- **Commented-out code** — comments whose content heuristically resembles
  source code. Documentation comments (Javadoc/JSDoc `/** ... */`) and Python
  docstrings are not treated as commented-out code.

Only supported files (`.py`, `.pyi`, `.js`, `.mjs`, `.cjs`, `.ts`, `.tsx`,
`.java`, `.gs`, `.gsx`) are read; every other file is skipped.

> Detection is heuristic and syntactic rather than a full scope- or
> call-graph-aware analysis — treat findings as a starting point for review,
> not a guarantee.

## Requirements

- Python `>=3.14`

## Installation

```powershell
pip install code-prune
```

## Usage

```powershell
code-prune <path> [options]
```

`<path>` may be a file, a directory, or several of them separated by `;`.

Common options:

| Option            | Description                                                                 |
|-------------------|------------------------------------------------------------------------------|
| `--ext`           | Comma-separated extensions to include (e.g. `py,js,ts,java,gs,gsx`). Omit to scan every supported file. |
| `--categories`    | Comma-separated categories to report: `unreachable`, `unused-import`, `unused-local`, `unused-symbol`, `obsolete`, `todo-marker`, `commented-out`. `unused` is shorthand for all three `unused-*` categories (default: all). |
| `--format`        | Output format: `json`, `html`, or `all` (default: `json`).                  |
| `--output`        | Base output filename without extension (default: `code-prune-output`).     |
| `--output-dir`    | Directory for the report file(s) (default: `reports`).                     |
| `--workers`       | Number of parallel worker threads used to scan files and to read `--search-path` files. |
| `--db`            | Path to the SQLite scratch database used during a scan run.                |
| `--target-list`   | Treat `path` as a file listing target paths, one per line.                 |
| `--search-path`   | Files and/or directories (separated by `;`) searched textually for each `unused-symbol` candidate; a symbol found there is not reported. Classes, functions/methods and fields are all matched by a whole-word regex; a method or field additionally requires its enclosing class's name to appear in the same file. The symbol's own file is skipped and `.codepruneignore` rules apply. With `--search-path-list`, it names a file listing directories instead. |
| `--search-path-list` | Treat `--search-path` as a file listing directories, one per line, each placed under `--search-path-dir`. Blank lines and lines starting with `#` are skipped. |
| `--search-path-dir` | Existing directory placed before every entry of the `--search-path-list` file. The two options must be used together. |
| `--search-ext`    | Comma-separated extensions of the files searched in `--search-path` (e.g. `xml,json`). Omit to search every text file. Requires `--search-path`. |
| `--baseline`      | Baseline file of known findings (as written by `--write-baseline`). Findings it already lists are counted but not reported. |
| `--write-baseline`| Write every finding of this run to this path as a baseline, then report as usual. |
| `--fail-on-findings` | Exit with status `1` when at least one finding is reported (after the baseline is applied). |

Example:

```powershell
code-prune src --categories unreachable,unused-import,todo-marker --format all
code-prune src --categories unused-symbol --search-path "templates;../other-repo" --search-ext xml,json,py
code-prune src --categories unused-symbol --search-path search-dirs.txt --search-path-list --search-path-dir ../other-repo
```

### Search directory lists

With `--search-path-list`, the file named by `--search-path` lists one directory
per line, relative to `--search-path-dir`:

```text
# searched for symbol references
templates
config/jobs
```

The run stops with an error, before scanning, when an entry is rooted (starts
with `/`, `\` or a drive letter), does not exist or is not a directory, or when
the file lists no directories. Use `/` inside entries if the file is shared
between Windows and Linux or macOS.

### Reports

Both report formats include the number of findings per category: the JSON
report has a `category-counts` object, and the HTML report shows the counts in
a category dropdown filter listing the categories present in the report. The
HTML summary line shows only the total number of findings. When a baseline hid
findings, the JSON report also carries `baseline-suppressed` and both the HTML
summary and the console line name that count.

## Baselines

An existing project usually has hundreds of pre-existing findings, which makes
a dead-code report hard to act on. A baseline pins the current state once, and
later runs report only what changed:

```powershell
code-prune src --write-baseline code-prune-baseline.json
code-prune src --baseline code-prune-baseline.json --fail-on-findings
```

Use `--baseline` (plus `--fail-on-findings` in a build) from then on. Findings are matched by category, file and name rather than by line and column, so unrelated edits above a finding do not resurface it; repeated findings with the same three values are matched by count, so one more of them is still reported as new. Regenerate the file with `--write-baseline` whenever the pinned findings are cleaned up.

## Configuration

Logging is bootstrapped via `env-dir-bootstrap`. Set the `CODE_PRUNE_CONFIG_DIR`
environment variable to override the default configuration directory used to
resolve `logging.ini`, `config.ini`, `.codepruneignore`, `symbol_ignore`, and
`suppression_annotations.json`.

### Ignoring files and directories

`.codepruneignore` holds gitignore-style patterns for files/directories to
exclude from scanning (mirroring `.gitignore` syntax). Override the filename
used in the configuration directory via `config.ini`:

```ini
[override]
ignore-file = .codepruneignore
```

In addition, a `.codepruneignore` placed in the target path (the scanned
directory, or the directory containing a scanned file) extends those patterns.
It always uses that fixed name and is not affected by `config.ini`.

### Ignoring symbol names

`symbol_ignore` holds one regex pattern per line, matched against symbol
names to suppress from "unused function/class/method/field" findings — useful for
dunder methods, `main`, test hooks (`test_*`, `setUp`), `serialVersionUID`, and similar
intentionally-unreferenced symbols.

Overriding members are also never reported as unused symbols: Java `@Override`,
Gosu `override` / `@Override`, TypeScript `override`, and Python `@override` /
`@typing.override`.

Gosu `$name` and `${expr}` string interpolation counts as a usage of `name` in
both double- and single-quoted strings.

### Suppression annotations

`suppression_annotations.json` configures the annotations that exempt a
declaration from "unused" findings. An annotation on a class also exempts all
of its members. The default file contains:

```json
{
  "annotations": [
    {
      "name": "SuppressWarnings",
      "languages": ["Java", "Gosu"],
      "parameters": [{"values": ["unused", "all"], "match": "in-array"}]
    },
    {"name": "Export", "languages": ["Gosu"]}
  ]
}
```

- `name` is the simple annotation name (`@a.b.Name` matches `Name`).
- `languages` lists every language the annotation applies to (`Java`, `Gosu`).
- `parameters` is optional. Without it, the annotation suppresses by being
  present; with it, at least one parameter rule must match. A rule has
  `values` (case-insensitive strings, any one is enough unless noted),
  an optional `name` (only inspect the argument with that name; a positional
  argument is named `value`; omit to inspect every argument) and a `match`
  qualifier (default `exists`):

| `match`         | Satisfied when                                                              |
|-----------------|------------------------------------------------------------------------------|
| `exists`        | a value appears anywhere in an argument (plain, array or nested literal).    |
| `in-array`      | a value is a plain argument or an element of an array argument.              |
| `in-array-only` | a value is an element of an array argument (a plain argument does not count).|
| `in-all-arrays` | **all** values are present once the elements of every array argument are combined. |

Edit the copy in the configuration directory (`CODE_PRUNE_CONFIG_DIR`) to
change the behaviour; an invalid file stops the scan with an explanatory error.

## Development

Development uses [Poetry](https://python-poetry.org/) `2.2`.

Install the project and its dev dependencies:

```powershell
poetry install
```

Run the CLI from the working tree:

```powershell
poetry run code-prune <path> [options]
```

Run tests with coverage and generate an HTML report:

```powershell
poetry run pytest --cov=code_prune tests --cov-report html
```

Format and lint the code:

```powershell
poetry run black code_prune; poetry run pylint code_prune
```

## License

This project is licensed under the [MIT License](LICENSE).
