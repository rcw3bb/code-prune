# Data Model: Search Path List File

Nothing is persisted; the SQLite scratch database and the report format are unchanged.

## Search directory list file

A text file named by `--search-path` when `--search-path-list` is set.

| Item | Rule |
|------|------|
| Encoding | UTF-8, with or without a byte order mark |
| Line | Surrounding whitespace is removed |
| Ignored lines | Empty lines and lines starting with `#` |
| Entry | Every other line, taken literally: no splitting on `;`, no wildcards |

## Entry

One directory, relative to the search base directory.

| Field | Validation (in order) | Error reason | Requirement |
|-------|-----------------------|--------------|-------------|
| `Entry.rooted` | Not rooted (`/`, `\`, drive letter, UNC) | rooted path | FR-007 |
| `Entry.exists` | `<base>/<entry>` exists | not found | FR-007 |
| `Entry.directory` | `<base>/<entry>` is a directory | not a directory | FR-007 |

The file must contain at least one entry (FR-008). `.` and `..` segments are allowed. Duplicate
entries are harmless because discovered files are already de-duplicated.

## Search base directory

`Search base directory.value`: the value of `--search-path-dir`, one existing directory,
relative to the current working directory or absolute.

## Resolved search directory

`<base> / <entry>`, in file order. The list of these replaces the parsed `--search-path` value in
the existing pipeline (discovery, `--search-ext`, ignore rules, symbol search).
