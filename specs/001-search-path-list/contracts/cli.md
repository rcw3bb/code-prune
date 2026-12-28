# CLI Contract: `--search-path-list` and `--search-path-dir`

## Synopsis

```text
code-prune PATH --search-path LIST_FILE --search-path-list --search-path-dir BASE_DIR [options]
```

## Options

| Option | Value | Meaning |
|--------|-------|---------|
| `--search-path-list` | none (switch) | `--search-path` names one file listing directories, one per line. |
| `--search-path-dir` | one existing directory | Base directory placed before every listed entry. |

The two options must be used together. All other options, including `--search-ext` and
`--target-list`, behave as before.

## List file

See [data-model.md](../data-model.md). Use `/` as the separator inside an entry if the same file is
shared between Windows and Linux or macOS.

```text
# directories searched for symbol references
templates
config/jobs
```

## Errors

Each exits with status 2, before any file is scanned and without writing a report.

| Condition | Message |
|-----------|---------|
| Switch without `--search-path-dir` | `--search-path-list requires --search-path-dir.` |
| `--search-path-dir` without the switch | `--search-path-dir requires --search-path-list.` |
| `--search-path` missing, or not one existing file | `--search-path-list requires --search-path to be a single existing file.` |
| `--search-path-dir` missing or a file | Click's `Invalid value for '--search-path-dir'` message, naming the value |
| Invalid entries | `--search-path-list has invalid entries:` then each entry and its reason |
| No entries | `--search-path-list file lists no directories.` |
| List file unreadable or not UTF-8 | `Could not read the --search-path-list file:` then the cause |

## Unchanged

- `--search-path` without the switch: semicolon-separated files and directories; missing paths are
  skipped silently.
- `--target-list`: same rules, messages and encoding as before.
