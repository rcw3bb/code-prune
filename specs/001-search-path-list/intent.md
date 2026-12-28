# intent.md

## Requested by
Ron Webb, Developer, December 28, 2026

## What they said
> Add an optional parameter --search-path-list that behaves like a --target-list but for --search-path parameter. If it is used, it must also require the --search-path-dir. The file that will be provided to the --search-path must be a list of directories. Each directory must be a separate line. When the directory is being processed, it must be prefixed with the --search-path-dir.

## What problem this solves
Typing many search directories into `--search-path` is tedious or error-prone, and they cannot be listed one per line in a file the way `--target-list` allows for target paths.

## Why now
- Typing many search directories in `--search-path` is tedious or error-prone.

## Constraints already known
- `--search-path-dir` cannot be used without `--search-path-list`.
- Existing `--search-path` behaviour without `--search-path-list` must not change.
- Existing `--target-list` behaviour must not change.
- Must work on Windows, Linux and macOS.
- Pylint score 10.00/10 and test coverage of at least 80%.

## Explicitly out of scope
- A directory prefix option for `--target-list`.
- Individual files as entries in the list file.
- Wildcard or glob patterns in list entries.
- Changes to how symbols are matched during the search.
