"""Tests for cli module.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

import json
from pathlib import Path

import click
import pytest
from braincraft.ignorefile import IgnoreFile
from click.testing import CliRunner

from code_prune import cli
from code_prune.scanner import CLI_CATEGORIES, FINDING_CATEGORIES

_FIXTURES = Path(__file__).parent / "fixtures"
_CLI_PROJECT = _FIXTURES / "cli_project"


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def test_parse_extensions_normalises_and_dots() -> None:
    """Extensions should be lowercased and dot-prefixed when missing."""
    assert cli._parse_extensions("py,JS, .ts") == [".py", ".js", ".ts"]


def test_parse_paths_multiple_paths() -> None:
    """A semicolon-separated string should parse into multiple Path objects."""
    assert cli._parse_paths("src; lib ; tests") == [
        Path("src"),
        Path("lib"),
        Path("tests"),
    ]


def test_parse_paths_ignores_empty_segments() -> None:
    """Empty segments from trailing/double semicolons should be skipped."""
    assert cli._parse_paths("src;;lib;") == [Path("src"), Path("lib")]


def test_read_target_list_skips_blank_and_comment_lines(tmp_path: Path) -> None:
    """Blank lines and '#' comments should be skipped."""
    list_file = tmp_path / "targets.txt"
    list_file.write_text("src\n\n# a comment\n  \nlib\n", encoding="utf-8")
    assert cli._read_target_list(list_file) == [Path("src"), Path("lib")]


def test_parse_categories_defaults_to_all() -> None:
    """All CLI categories should be accepted together; 'unused' is expanded."""
    result = cli._parse_categories(",".join(CLI_CATEGORIES))
    assert result == set(FINDING_CATEGORIES)


def test_parse_categories_expands_unused_alias() -> None:
    """The blanket 'unused' alias must expand to the three unused-* categories."""
    assert cli._parse_categories("unused") == {
        "unused-import",
        "unused-local",
        "unused-symbol",
    }


@pytest.mark.parametrize(
    "category", ["unused-import", "unused-local", "unused-symbol", "todo-marker"]
)
def test_parse_categories_accepts_explicit_category(category: str) -> None:
    """Explicit unused-* and todo-marker categories must be selectable alone."""
    assert cli._parse_categories(category) == {category}


def test_parse_categories_rejects_unknown_category() -> None:
    """An unrecognised category name should raise a UsageError."""
    with pytest.raises(click.UsageError):
        cli._parse_categories("unreachable,bogus")


def test_category_enabled_is_plain_membership() -> None:
    """A category is enabled only when it is explicitly selected."""
    categories = {"unused-import"}
    assert cli._category_enabled("unused-import", categories)
    assert not cli._category_enabled("unused-local", categories)
    assert not cli._category_enabled("unused-symbol", categories)
    assert not cli._category_enabled("unreachable", categories)


# ---------------------------------------------------------------------------
# discover_files
# ---------------------------------------------------------------------------


def test_discover_files_for_file_and_dir(tmp_path: Path) -> None:
    """Files should be discovered from both file and directory inputs."""
    sample_file = tmp_path / "sample.py"
    sample_file.write_text("x = 1\n", encoding="utf-8")
    nested = tmp_path / "pkg"
    nested.mkdir()
    nested_file = nested / "mod.py"
    nested_file.write_text("y = 2\n", encoding="utf-8")

    assert cli.discover_files(sample_file, []) == [sample_file]
    assert nested_file in cli.discover_files(tmp_path, [])


def test_discover_files_extension_filter(tmp_path: Path) -> None:
    """Only files matching the given extensions should be returned."""
    py_file = tmp_path / "app.py"
    py_file.write_text("x = 1", encoding="utf-8")
    txt_file = tmp_path / "notes.txt"
    txt_file.write_text("hello", encoding="utf-8")

    result = cli.discover_files(tmp_path, [".py"])

    assert py_file in result
    assert txt_file not in result


def test_discover_files_skips_unsupported_files(tmp_path: Path) -> None:
    """Only supported source files are returned, even when --ext is empty."""
    py_file = tmp_path / "app.py"
    py_file.write_text("x = 1", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "image.png").write_bytes(b"\x89PNG")

    assert cli.discover_files(tmp_path, []) == [py_file]
    assert cli.discover_files(tmp_path / "notes.txt", []) == []


def test_discover_files_unsupported_extension_filter_returns_nothing(
    tmp_path: Path,
) -> None:
    """An --ext value that is not supported can never widen the result."""
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    assert cli.discover_files(tmp_path, [".txt"]) == []


def test_discover_files_nonexistent_path_returns_empty(tmp_path: Path) -> None:
    """A path that does not exist should yield an empty list."""
    assert cli.discover_files(tmp_path / "missing", []) == []


def test_discover_files_prunes_ignored_directory(tmp_path: Path) -> None:
    """discover_files must not descend into a directory matched by the ignore file."""
    kept = tmp_path / "kept.py"
    kept.write_text("x = 1\n", encoding="utf-8")
    ignored_dir = tmp_path / "dist"
    ignored_dir.mkdir()
    (ignored_dir / "hidden.py").write_text("y = 2\n", encoding="utf-8")

    ignore_file = tmp_path / ".codepruneignore"
    ignore_file.write_text("dist/\n", encoding="utf-8")
    ignore = IgnoreFile(ignore_file, base_dir=tmp_path)

    result = cli.discover_files(tmp_path, [], ignore)

    assert kept in result
    assert not any(p.parent == ignored_dir for p in result)


def test_build_ignore_returns_none_when_file_missing(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must return None when neither ignore file exists."""
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: ".codepruneignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", tmp_path / ".codepruneignore")

    assert cli._build_ignore(tmp_path) is None


def test_build_ignore_uses_configured_custom_filename(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must use the config.ini-configured filename when present."""
    custom_file = tmp_path / "custom.ignore"
    custom_file.write_text("*.log\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", tmp_path / ".codepruneignore")

    result = cli._build_ignore(tmp_path)

    assert result is not None
    assert result.is_ignored(tmp_path / "app.log")


def test_build_ignore_falls_back_to_default_when_custom_missing(
    tmp_path: Path, monkeypatch
) -> None:
    """_build_ignore must fall back to the bundled default ignore file."""
    default_file = tmp_path / ".codepruneignore"
    default_file.write_text("*.log\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(tmp_path))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")
    monkeypatch.setattr(cli, "PATH_IGNORE_PATH", default_file)

    result = cli._build_ignore(tmp_path)

    assert result is not None
    assert result.is_ignored(tmp_path / "app.log")


def test_build_target_ignore_returns_none_without_file(tmp_path: Path) -> None:
    """No .codepruneignore at the target means no extra matcher."""
    assert cli._build_target_ignore(tmp_path) is None


def test_build_target_ignore_independent_of_config(tmp_path: Path, monkeypatch) -> None:
    """The target's .codepruneignore applies regardless of config.ini's setting."""
    (tmp_path / ".codepruneignore").write_text("*.gen.py\n", encoding="utf-8")
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")

    result = cli._build_target_ignore(tmp_path)

    assert result is not None
    assert result.is_ignored(tmp_path / "x.gen.py")


def test_build_target_ignore_uses_parent_for_file_target(tmp_path: Path) -> None:
    """For a file target the .codepruneignore beside the file is used."""
    target = tmp_path / "a.py"
    target.write_text("x = 1\n", encoding="utf-8")
    (tmp_path / ".codepruneignore").write_text("a.py\n", encoding="utf-8")

    result = cli._build_target_ignore(target)

    assert result is not None
    assert result.is_ignored(target)


def test_combined_ignore_extends_configured_ignore(tmp_path: Path, monkeypatch) -> None:
    """Both the configured and the target-level patterns must apply."""
    conf_ignore = tmp_path / "conf" / "custom.ignore"
    conf_ignore.parent.mkdir()
    conf_ignore.write_text("*.log\n", encoding="utf-8")
    target = tmp_path / "project"
    target.mkdir()
    (target / ".codepruneignore").write_text("*.tmp\n", encoding="utf-8")
    monkeypatch.setattr(cli, "CONF_DIR", str(conf_ignore.parent))
    monkeypatch.setattr(cli._config, "get_ignore_file", lambda: "custom.ignore")

    combined = cli._build_combined_ignore(target)

    assert combined is not None
    assert combined.is_ignored(target / "a.log")
    assert combined.is_ignored(target / "a.tmp")
    assert not combined.is_ignored(target / "a.py")


# ---------------------------------------------------------------------------
# main (end-to-end via CliRunner)
# ---------------------------------------------------------------------------


def test_main_returns_zero_when_no_files(tmp_path: Path) -> None:
    """The command should exit zero when there are no files to scan."""
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path)])
    assert result.exit_code == 0
    assert "No files found" in result.output


def test_main_writes_json_with_findings(tmp_path: Path) -> None:
    """A dead-code sample should produce a JSON report with findings."""
    sample = tmp_path / "a.py"
    sample.write_text("def foo():\n    return 1\n    dead()\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert any(f["category"] == "unreachable" for f in data["findings"])


def test_main_format_html_writes_html_file(tmp_path: Path) -> None:
    """--format html should write only an HTML report."""
    sample = tmp_path / "a.py"
    sample.write_text("def foo():\n    return 1\n    dead()\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--output-dir", str(out_dir), "--format", "html"]
    )

    assert result.exit_code == 0
    assert (out_dir / "code-prune-output.html").exists()
    assert not (out_dir / "code-prune-output.json").exists()


def test_main_format_all_writes_both_files(tmp_path: Path) -> None:
    """--format all should write both JSON and HTML reports."""
    sample = tmp_path / "a.py"
    sample.write_text("x = 1\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--output-dir", str(out_dir), "--format", "all"]
    )

    assert result.exit_code == 0
    assert (out_dir / "code-prune-output.json").exists()
    assert (out_dir / "code-prune-output.html").exists()


def test_main_ext_flag_filters_files(tmp_path: Path) -> None:
    """--ext should restrict scanning to the given extensions."""
    (tmp_path / "a.py").write_text(
        "def foo():\n    return 1\n    dead()\n", encoding="utf-8"
    )
    (tmp_path / "b.txt").write_text("not code", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--output-dir", str(out_dir), "--ext", "py"]
    )
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert all("a.py" in f["file"] for f in data["findings"])


def test_main_categories_flag_restricts_findings(tmp_path: Path) -> None:
    """Selecting only 'obsolete' should exclude unreachable-code findings."""
    sample = tmp_path / "a.py"
    sample.write_text(
        "# deprecated: use bar\ndef foo():\n    return 1\n    dead()\n",
        encoding="utf-8",
    )
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--output-dir", str(out_dir), "--categories", "obsolete"],
    )
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    categories_found = {f["category"] for f in data["findings"]}
    assert categories_found == {"obsolete"}
    assert data["category-counts"] == {"obsolete": 1}


def test_main_explicit_unused_import_category(tmp_path: Path) -> None:
    """--categories unused-import must report only unused imports."""
    (tmp_path / "a.py").write_text(
        "import os\n\ndef orphan():\n    local = 1\n    return 2\n", encoding="utf-8"
    )
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--output-dir", str(out_dir), "--categories", "unused-import"],
    )
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert {f["category"] for f in data["findings"]} == {"unused-import"}
    assert data["categories"] == ["unused-import"]


def test_main_explicit_unused_symbol_category(tmp_path: Path) -> None:
    """--categories unused-symbol must run only the cross-file symbol pass."""
    (tmp_path / "a.py").write_text(
        "import os\n\ndef orphan():\n    local = 1\n    return 2\n", encoding="utf-8"
    )
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--output-dir", str(out_dir), "--categories", "unused-symbol"],
    )
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert {f["category"] for f in data["findings"]} == {"unused-symbol"}


def test_main_todo_marker_category(tmp_path: Path) -> None:
    """TODO comments are reported as todo-marker, not obsolete."""
    (tmp_path / "a.py").write_text("# TODO fix\nx = 1\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(tmp_path), "--output-dir", str(out_dir), "--categories", "todo-marker"],
    )
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert {f["category"] for f in data["findings"]} == {"todo-marker"}


def test_main_warns_on_unsupported_extension(tmp_path: Path) -> None:
    """An unsupported --ext value is reported and yields no files."""
    (tmp_path / "notes.txt").write_text("hello", encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--ext", "txt"])

    assert result.exit_code == 0
    assert "unsupported" in result.output.lower()
    assert "No files found" in result.output


def test_main_target_codepruneignore_extends_ignore(tmp_path: Path) -> None:
    """A .codepruneignore in the target directory must exclude matching files."""
    (tmp_path / "kept.py").write_text("x = 1\n", encoding="utf-8")
    skipped = tmp_path / "generated"
    skipped.mkdir()
    (skipped / "skip.py").write_text(
        "def foo():\n    return 1\n    dead()\n", encoding="utf-8"
    )
    (tmp_path / ".codepruneignore").write_text("generated/\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    assert not any("skip.py" in f["file"] for f in data["findings"])


def test_main_unknown_category_fails(tmp_path: Path) -> None:
    """An unknown --categories value should fail with a usage error."""
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path), "--categories", "bogus"])
    assert result.exit_code != 0


def test_parse_categories_rejects_empty_string() -> None:
    """An empty --categories value must not silently report nothing."""
    with pytest.raises(click.UsageError):
        cli._parse_categories("  ,  ")


def test_main_workers_below_one_is_usage_error(tmp_path: Path) -> None:
    """--workers must reject a value that cannot start a thread pool."""
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path), "--workers", "0"])
    assert result.exit_code == 2
    assert "workers" in result.output.lower()


def test_main_rejects_empty_output_name(tmp_path: Path) -> None:
    """--output must name a file, so an empty value is a usage error."""
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path), "--output", ""])
    assert result.exit_code == 2
    assert "--output" in result.output


def test_main_malformed_symbol_ignore_reports_a_clean_error(
    tmp_path: Path, monkeypatch
) -> None:
    """A bad regex in symbol_ignore must be a one-line error, not a traceback."""
    (tmp_path / "a.py").write_text("def free():\n    return 1\n", encoding="utf-8")
    ignore_file = tmp_path / "symbol_ignore"
    ignore_file.write_text("^main$\n([unclosed\n", encoding="utf-8")
    monkeypatch.setattr(cli, "SYMBOL_IGNORE_PATH", ignore_file)
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(tmp_path), "--output-dir", str(tmp_path / "o")]
    )

    assert result.exit_code == 1
    assert "line 2" in result.output
    assert "Traceback" not in result.output


def test_main_output_dir_pointing_at_a_file_reports_an_error(tmp_path: Path) -> None:
    """An unwritable --output-dir must report a message, not a traceback."""
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    blocker = tmp_path / "reports"
    blocker.write_text("not a directory\n", encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(blocker)])
    assert result.exit_code == 1
    assert "Could not write the report" in result.output
    assert "Traceback" not in result.output


def test_main_target_list_scans_listed_targets(tmp_path: Path) -> None:
    """--target-list should treat PATH as a file listing target paths."""
    sample = tmp_path / "a.py"
    sample.write_text("x = 1\n", encoding="utf-8")
    list_file = tmp_path / "targets.txt"
    list_file.write_text(str(sample) + "\n", encoding="utf-8")
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [str(list_file), "--output-dir", str(out_dir), "--target-list"],
    )

    assert result.exit_code == 0
    assert (out_dir / "code-prune-output.json").exists()


def test_main_target_list_rejects_directory_path(tmp_path: Path) -> None:
    """--target-list combined with a directory PATH should raise a usage error."""
    runner = CliRunner()
    result = runner.invoke(cli.main, [str(tmp_path), "--target-list"])
    assert result.exit_code != 0


def test_main_version_flag_prints_version() -> None:
    """--version should print the application name and version."""
    runner = CliRunner()
    result = runner.invoke(cli.main, ["--version"])
    assert result.exit_code == 0
    assert "code-prune" in result.output


def test_main_cross_file_unused_symbol_resolved_across_project(tmp_path: Path) -> None:
    """A function used only from another file must not be flagged unused."""
    (tmp_path / "a.py").write_text(
        "def used_elsewhere():\n    return 1\n\ndef orphan():\n    return 2\n",
        encoding="utf-8",
    )
    (tmp_path / "b.py").write_text(
        "def main():\n    return used_elsewhere()\n", encoding="utf-8"
    )
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(cli.main, [str(tmp_path), "--output-dir", str(out_dir)])
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))

    assert result.exit_code == 0
    unused_names = {
        f["name"] for f in data["findings"] if f["category"] == "unused-symbol"
    }
    assert "used_elsewhere" not in unused_names
    assert "main" not in unused_names  # excluded via bundled symbol_ignore
    assert "orphan" in unused_names


def _findings(out_dir: Path) -> list[dict[str, object]]:
    """Return the findings of the JSON report."""
    report = (out_dir / "code-prune-output.json").read_text(encoding="utf-8")
    return json.loads(report)["findings"]


def _unused_symbol_names(out_dir: Path) -> set[str]:
    """Return the names of unused-symbol findings from the JSON report."""
    return {
        str(f["name"]) for f in _findings(out_dir) if f["category"] == "unused-symbol"
    }


def _make_search_project(tmp_path: Path) -> tuple[Path, Path]:
    """Create a project with two orphan symbols and a search dir referencing them."""
    project = tmp_path / "proj"
    project.mkdir()
    (project / "a.py").write_text(
        "class Widget:\n    pass\n\ndef orphan_fn():\n    return 1\n\n"
        "def lonely():\n    return 2\n",
        encoding="utf-8",
    )
    search = tmp_path / "search"
    search.mkdir()
    (search / "conf.xml").write_text("<x class='Widget'/>", encoding="utf-8")
    (search / "usage.txt").write_text("orphan_fn()", encoding="utf-8")
    return project, search


def test_main_search_path_suppresses_referenced_symbols(tmp_path: Path) -> None:
    """Symbols found textually in --search-path must not be reported."""
    project, search = _make_search_project(tmp_path)
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(
        cli.main,
        [str(project), "--output-dir", str(out_dir), "--search-path", str(search)],
    )

    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"lonely"}


def test_main_search_ext_limits_searched_files(tmp_path: Path) -> None:
    """--search-ext must restrict which files in --search-path are searched."""
    project, search = _make_search_project(tmp_path)
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(
        cli.main,
        [
            str(project),
            "--output-dir",
            str(out_dir),
            "--search-path",
            f"{search / 'conf.xml'};{search / 'usage.txt'}",
            "--search-ext",
            "xml",
        ],
    )

    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"orphan_fn", "lonely"}


def test_main_without_search_path_reports_all_unused(tmp_path: Path) -> None:
    """Without --search-path every unreferenced symbol is still reported."""
    project, _ = _make_search_project(tmp_path)
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(cli.main, [str(project), "--output-dir", str(out_dir)])

    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"Widget", "orphan_fn", "lonely"}


def test_main_search_path_requires_class_and_method_together(tmp_path: Path) -> None:
    """A method is suppressed only when its class and method names co-occur."""
    project = tmp_path / "proj"
    project.mkdir()
    (project / "a.py").write_text(
        "class Job:\n    def run(self):\n        return 1\n", encoding="utf-8"
    )
    search = tmp_path / "search"
    search.mkdir()
    (search / "method_only.txt").write_text("run()", encoding="utf-8")
    (search / "class_only.txt").write_text("Job()", encoding="utf-8")
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(
        cli.main,
        [str(project), "--output-dir", str(out_dir), "--search-path", str(search)],
    )

    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"run"}

    (search / "both.txt").write_text("Job().run()", encoding="utf-8")
    result = CliRunner().invoke(
        cli.main,
        [str(project), "--output-dir", str(out_dir), "--search-path", str(search)],
    )

    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == set()


def test_main_reports_unused_field_and_search_path_suppresses_it(
    tmp_path: Path,
) -> None:
    """An unreferenced field is reported; class+field names in --search-path hide it."""
    project = tmp_path / "proj"
    project.mkdir()
    (project / "a.py").write_text(
        "class Job:\n    retries = 3\n    def __init__(self):\n        self.timeout = 1\n"
        "    def run(self):\n        return self.retries\n\n\nDEFAULT = Job\n",
        encoding="utf-8",
    )
    search = tmp_path / "search"
    search.mkdir()
    (search / "method_only.txt").write_text("run() timeout", encoding="utf-8")
    out_dir = tmp_path / "out"
    args = [str(project), "--output-dir", str(out_dir), "--search-path", str(search)]

    result = CliRunner().invoke(cli.main, [str(project), "--output-dir", str(out_dir)])
    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"timeout", "run"}
    data = json.loads((out_dir / "code-prune-output.json").read_text(encoding="utf-8"))
    messages = {f["name"]: f["message"] for f in data["findings"]}
    assert messages["timeout"] == "Field 'timeout' is never referenced."

    result = CliRunner().invoke(cli.main, args)
    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == {"timeout", "run"}

    (search / "both.txt").write_text("Job timeout run", encoding="utf-8")
    result = CliRunner().invoke(cli.main, args)
    assert result.exit_code == 0
    assert _unused_symbol_names(out_dir) == set()


def test_main_search_ext_requires_search_path(tmp_path: Path) -> None:
    """--search-ext without --search-path is a usage error."""
    result = CliRunner().invoke(cli.main, [str(tmp_path), "--search-ext", "xml"])

    assert result.exit_code != 0
    assert "--search-ext requires --search-path" in result.output


def test_discover_files_unrestricted_accepts_any_extension(tmp_path: Path) -> None:
    """With restrict_to_supported=False, empty extensions accept every file."""
    note = tmp_path / "notes.txt"
    note.write_text("x", encoding="utf-8")

    assert cli.discover_files(tmp_path, [], None, False) == [note]
    assert cli.discover_files(tmp_path, [".txt"], None, False) == [note]
    assert cli.discover_files(tmp_path, [".xml"], None, False) == []


def test_cli_command_scans_fixture_project(tmp_path: Path) -> None:
    """The full cli_project fixture should scan cleanly end to end."""
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main, [str(_CLI_PROJECT), "--output-dir", str(out_dir), "--format", "all"]
    )

    assert result.exit_code == 0
    assert (out_dir / "code-prune-output.json").exists()
    assert (out_dir / "code-prune-output.html").exists()


# ---------------------------------------------------------------------------
# baseline and exit-code options
# ---------------------------------------------------------------------------


def _dead_code_project(tmp_path: Path) -> Path:
    """Write the two-statement sample used by the baseline tests."""
    (tmp_path / "a.py").write_text(
        "def foo():\n    return 1\n    print('dead')\n", encoding="utf-8"
    )
    return tmp_path


def test_main_write_baseline_pins_findings(tmp_path: Path) -> None:
    """--write-baseline records the findings of the run, then reports them."""
    project = _dead_code_project(tmp_path)
    baseline = tmp_path / "baseline.json"
    out_dir = tmp_path / "out"
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--categories",
            "unreachable",
            "--output-dir",
            str(out_dir),
            "--write-baseline",
            str(baseline),
        ],
    )

    assert result.exit_code == 0
    data = json.loads((out_dir / "code-prune-output.json").read_text("utf-8"))
    assert len(data["findings"]) == 1
    assert json.loads(baseline.read_text("utf-8"))["findings"][0]["name"] == (
        "expression_statement"
    )


def test_main_baseline_hides_known_findings(tmp_path: Path) -> None:
    """A pinned finding is counted as suppressed instead of reported."""
    project = _dead_code_project(tmp_path)
    baseline = tmp_path / "baseline.json"
    out_dir = tmp_path / "out"
    runner = CliRunner()

    assert (
        runner.invoke(
            cli.main,
            [
                str(project),
                "--categories",
                "unreachable",
                "--output-dir",
                str(out_dir / "1"),
                "--write-baseline",
                str(baseline),
            ],
        ).exit_code
        == 0
    )
    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--categories",
            "unreachable",
            "--output-dir",
            str(out_dir / "2"),
            "--baseline",
            str(baseline),
        ],
    )

    data = json.loads((out_dir / "2" / "code-prune-output.json").read_text("utf-8"))
    assert result.exit_code == 0
    assert data["findings"] == []
    assert data["baseline-suppressed"] == 1
    assert "hidden by the baseline" in result.output


def test_main_baseline_reports_one_more_occurrence_as_new(tmp_path: Path) -> None:
    """A second finding with a pinned key is new: the baseline pins a count."""
    project = _dead_code_project(tmp_path)
    baseline = tmp_path / "baseline.json"
    out_dir = tmp_path / "out"
    runner = CliRunner()

    assert (
        runner.invoke(
            cli.main,
            [
                str(project),
                "--categories",
                "unreachable",
                "--output-dir",
                str(out_dir / "1"),
                "--write-baseline",
                str(baseline),
            ],
        ).exit_code
        == 0
    )
    (project / "a.py").write_text(
        "def foo():\n    return 1\n    print('dead')\n\n\ndef bar():\n    return 2\n    print('dead2')\n",
        encoding="utf-8",
    )
    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--categories",
            "unreachable",
            "--output-dir",
            str(out_dir / "2"),
            "--baseline",
            str(baseline),
        ],
    )

    data = json.loads((out_dir / "2" / "code-prune-output.json").read_text("utf-8"))
    assert result.exit_code == 0
    assert len(data["findings"]) == 1
    assert data["baseline-suppressed"] == 1


def test_main_fail_on_findings_sets_exit_code(tmp_path: Path) -> None:
    """--fail-on-findings exits 1 while findings remain."""
    project = _dead_code_project(tmp_path)
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--categories",
            "unreachable",
            "--output-dir",
            str(tmp_path / "o"),
            "--fail-on-findings",
        ],
    )

    assert result.exit_code == 1


def test_main_fail_on_findings_passes_when_baseline_covers_everything(
    tmp_path: Path,
) -> None:
    """--fail-on-findings exits 0 when the baseline hides every finding."""
    project = _dead_code_project(tmp_path)
    baseline = tmp_path / "baseline.json"
    runner = CliRunner()

    assert (
        runner.invoke(
            cli.main,
            [
                str(project),
                "--categories",
                "unreachable",
                "--output-dir",
                str(tmp_path / "1"),
                "--write-baseline",
                str(baseline),
            ],
        ).exit_code
        == 0
    )
    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--categories",
            "unreachable",
            "--output-dir",
            str(tmp_path / "2"),
            "--baseline",
            str(baseline),
            "--fail-on-findings",
        ],
    )

    assert result.exit_code == 0


def test_main_malformed_baseline_reports_a_clean_error(tmp_path: Path) -> None:
    """A hand-edited baseline with a bad entry fails before scanning."""
    project = _dead_code_project(tmp_path)
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"findings": [{"category": "x"}]}), encoding="utf-8")
    runner = CliRunner()

    result = runner.invoke(
        cli.main,
        [
            str(project),
            "--baseline",
            str(baseline),
            "--output-dir",
            str(tmp_path / "o"),
        ],
    )

    assert result.exit_code == 1
    assert "findings[0]" in result.output
    assert "Traceback" not in result.output


# ---------------------------------------------------------------------------
# --search-path-list
# ---------------------------------------------------------------------------


def _make_list_search(tmp_path: Path, content: str) -> tuple[Path, Path, Path]:
    """Spread the search files of _make_search_project over two listed directories.

    ``templates`` references ``Widget`` and ``scripts`` references ``orphan_fn``.
    """
    project, search = _make_search_project(tmp_path)
    base = tmp_path / "base"
    for directory, name in (("templates", "conf.xml"), ("scripts", "usage.txt")):
        (base / directory).mkdir(parents=True)
        (search / name).rename(base / directory / name)
    list_file = tmp_path / "dirs.txt"
    list_file.write_text(content, encoding="utf-8")
    return project, base, list_file


def _list_args(project: Path, base: Path, list_file: Path, out_dir: Path) -> list[str]:
    """Return the CLI arguments for a --search-path-list run."""
    return [
        str(project),
        "--output-dir",
        str(out_dir),
        "--search-path",
        str(list_file),
        "--search-path-list",
        "--search-path-dir",
        str(base),
    ]


def test_main_search_path_list_matches_direct_search_path(tmp_path: Path) -> None:
    """Listed directories behave like the same directories typed out."""
    project, base, list_file = _make_list_search(
        tmp_path, "\ufeff# directories\n\n  templates  \nscripts\n"
    )
    listed, direct = tmp_path / "listed", tmp_path / "direct"

    result = CliRunner().invoke(cli.main, _list_args(project, base, list_file, listed))
    CliRunner().invoke(
        cli.main,
        [
            str(project),
            "--output-dir",
            str(direct),
            "--search-path",
            f"{base / 'templates'};{base / 'scripts'}",
        ],
    )

    assert result.exit_code == 0, result.output
    assert _unused_symbol_names(listed) == {"lonely"}
    assert _findings(listed) == _findings(direct)


def test_main_search_path_list_honours_search_ext(tmp_path: Path) -> None:
    """--search-ext narrows the files searched in the listed directories."""
    project, base, list_file = _make_list_search(tmp_path, "templates\nscripts\n")
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(
        cli.main,
        [*_list_args(project, base, list_file, out_dir), "--search-ext", "xml"],
    )

    assert result.exit_code == 0, result.output
    assert _unused_symbol_names(out_dir) == {"orphan_fn", "lonely"}


def test_main_search_path_list_honours_ignore_file(tmp_path: Path) -> None:
    """A listed directory's .codepruneignore excludes files from the search."""
    project, base, list_file = _make_list_search(tmp_path, "templates\nscripts\n")
    (base / "scripts" / ".codepruneignore").write_text("*.txt\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(cli.main, _list_args(project, base, list_file, out_dir))

    assert result.exit_code == 0, result.output
    assert _unused_symbol_names(out_dir) == {"orphan_fn", "lonely"}


def test_main_search_path_list_works_with_target_list(tmp_path: Path) -> None:
    """--target-list and --search-path-list can be used in the same run."""
    project, base, list_file = _make_list_search(tmp_path, "templates\nscripts\n")
    targets = tmp_path / "targets.txt"
    targets.write_text(f"{project}\n", encoding="utf-8")
    out_dir = tmp_path / "out"

    result = CliRunner().invoke(
        cli.main,
        [*_list_args(targets, base, list_file, out_dir), "--target-list"],
    )

    assert result.exit_code == 0, result.output
    assert _unused_symbol_names(out_dir) == {"lonely"}


def _assert_usage_error(args: list[str], out_dir: Path, message: str) -> None:
    """Run the CLI and expect a usage error with no report written."""
    result = CliRunner().invoke(cli.main, args)

    assert result.exit_code == 2, result.output
    assert message in result.output
    assert not out_dir.exists()


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (
            ["--search-path", "{list}", "--search-path-list"],
            "--search-path-list requires --search-path-dir.",
        ),
        (
            ["--search-path-dir", "{base}"],
            "--search-path-dir requires --search-path-list.",
        ),
        (
            ["--search-path-list", "--search-path-dir", "{base}"],
            "--search-path-list requires --search-path to be a single existing file.",
        ),
        (
            ["--search-path", "{base}", "--search-path-list"]
            + ["--search-path-dir", "{base}"],
            "--search-path-list requires --search-path to be a single existing file.",
        ),
        (
            ["--search-path", "{list};{list}", "--search-path-list"]
            + ["--search-path-dir", "{base}"],
            "--search-path-list requires --search-path to be a single existing file.",
        ),
        (
            ["--search-path", "{list}", "--search-path-list"]
            + ["--search-path-dir", "{base}-missing"],
            "Invalid value for '--search-path-dir'",
        ),
        (
            ["--search-path", "{list}", "--search-path-list"]
            + ["--search-path-dir", "{list}"],
            "Invalid value for '--search-path-dir'",
        ),
    ],
)
def test_main_search_path_list_rejects_bad_options(
    tmp_path: Path, options: list[str], message: str
) -> None:
    """Invalid option combinations stop before anything is scanned."""
    project, base, list_file = _make_list_search(tmp_path, "templates\n")
    out_dir = tmp_path / "out"
    values = [option.format(list=list_file, base=base) for option in options]

    _assert_usage_error(
        [str(project), "--output-dir", str(out_dir), *values], out_dir, message
    )


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (
            b"templates\nnope\n/x\n",
            "--search-path-list has invalid entries:\n  nope: not found\n  /x: rooted path",
        ),
        (b"# nothing\n\n", "--search-path-list file lists no directories."),
        (b"\xff\xfe\x00", "Could not read the --search-path-list file:"),
    ],
)
def test_main_search_path_list_rejects_bad_list_files(
    tmp_path: Path, content: bytes, message: str
) -> None:
    """A list that cannot be searched as written is reported, not skipped."""
    project, base, list_file = _make_list_search(tmp_path, "")
    list_file.write_bytes(content)
    out_dir = tmp_path / "out"

    _assert_usage_error(_list_args(project, base, list_file, out_dir), out_dir, message)


def test_main_search_path_list_reports_unreadable_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An operating system error while reading is reported without a traceback."""
    project, base, list_file = _make_list_search(tmp_path, "templates\n")
    out_dir = tmp_path / "out"

    def _deny(*_args: object) -> list[str]:
        """Fail the way reading a file without permission does."""
        raise PermissionError("access denied")

    monkeypatch.setattr(cli, "read_list_file", _deny)

    _assert_usage_error(
        _list_args(project, base, list_file, out_dir),
        out_dir,
        "Could not read the --search-path-list file: access denied",
    )
