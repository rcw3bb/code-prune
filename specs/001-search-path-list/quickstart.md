# Quickstart: validating `--search-path-list`

Rules and messages are in [contracts/cli.md](./contracts/cli.md).

## Prerequisites

Run `poetry install` from the repository root. The commands below are PowerShell; on Linux or
macOS, create the same files with any shell.

## Setup

```powershell
$demo = Join-Path ([IO.Path]::GetTempPath()) "code-prune-demo"
New-Item -ItemType Directory -Force "$demo\project", "$demo\search\templates", "$demo\search\scripts" | Out-Null
Set-Content "$demo\project\app.py" "def helper_a():`n    pass`n`ndef helper_b():`n    pass"
Set-Content "$demo\search\templates\a.txt" "helper_a"
Set-Content "$demo\search\scripts\b.txt" "helper_b"
Set-Content "$demo\dirs.txt" "# search directories`ntemplates`n`nscripts"
$common = @("$demo\project", "--categories", "unused-symbol", "--output-dir", "$demo\out")
```

## Scenarios

| # | Command | Expected |
|---|---------|----------|
| 1 | `poetry run code-prune @common` | 2 findings |
| 2 | `poetry run code-prune @common --search-path "$demo\dirs.txt" --search-path-list --search-path-dir "$demo\search"` | 0 findings |
| 3 | `poetry run code-prune @common --search-path "$demo\search\templates;$demo\search\scripts"` | Same findings as 2 (SC-002) |
| 4 | `poetry run code-prune @common --search-path "$demo\dirs.txt" --search-path-list` | Usage error, exit 2 |
| 5 | `poetry run code-prune @common --search-path-dir "$demo\search"` | Usage error, exit 2 |
| 6 | Add the line `missing` to `dirs.txt`, then repeat 2 | Usage error naming `missing`, exit 2 |

Check the exit status with `$LASTEXITCODE`. Remove `$demo` afterwards with
`Remove-Item -Recurse -Force $demo`.

## Quality gates

```powershell
poetry run black --check code_prune
poetry run pylint code_prune
poetry run pytest --cov=code_prune tests --cov-fail-under=80
```
