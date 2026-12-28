"""Command-line interface for code_prune.

Author: Ron Webb
Since: 1.0.0
"""

from __future__ import annotations

import concurrent.futures
import os
import re
import sys
import tempfile
import uuid
from collections.abc import Generator
from datetime import datetime
from pathlib import Path

import click
from braincraft.ignorefile import IgnoreFile
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from logenrich import setup_logger

from . import __version__
from . import __app_name__ as _APP_NAME
from . import CONF_DIR
from . import PATH_IGNORE_PATH
from . import SYMBOL_IGNORE_PATH
from .baseline import Baseline
from .config import Config
from .language_tables import SUPPORTED_EXTENSIONS
from .list_file import read_list_file, resolve_search_dirs
from .reporter import write_outputs
from .scanner import (
    CATEGORY_UNUSED_ALIAS,
    CATEGORY_UNUSED_SYMBOL,
    CLI_CATEGORIES,
    UNUSED_CATEGORIES,
    load_name_ignore_patterns,
    scan_file,
)
from .searcher import SymbolSearcher
from .store import SessionStore

_VALID_FORMATS = ("json", "html", "all")
_TARGET_IGNORE_FILENAME = ".codepruneignore"
_BASELINE_TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def _configure_stream_encoding(stream: object) -> None:
    """Force *stream* to UTF-8 with a replacing error handler when possible.

    Prevents UnicodeEncodeError on legacy Windows code pages or restrictive
    locales. Streams without ``reconfigure`` (e.g. click's test runner) are
    left untouched instead of raising.

    Author: Ron Webb
    Since: 1.0.0
    """
    reconfigure = getattr(stream, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8", errors="replace")


_configure_stream_encoding(sys.stdout)
_configure_stream_encoding(sys.stderr)
_console = Console(stderr=True)
_logger = setup_logger(__name__, conf_dir=CONF_DIR)
_config = Config()


def _parse_extensions(raw: str) -> list[str]:
    """Parse a comma-separated extension string into a normalised list.

    Each entry is lowercased and prefixed with a dot when absent.
    Example: ``"py,js, TS"`` -> ``['.py', '.js', '.ts']``

    Author: Ron Webb
    Since: 1.0.0
    """
    result: list[str] = []
    for part in raw.split(","):
        ext = part.strip().lower()
        if ext and not ext.startswith("."):
            ext = "." + ext
        if ext:
            result.append(ext)
    return result


def _parse_paths(raw: str) -> list[Path]:
    """Parse a semicolon-separated path string into a list of Path objects.

    Example: ``"/src/a; /src/b"`` -> ``[Path('/src/a'), Path('/src/b')]``

    Author: Ron Webb
    Since: 1.0.0
    """
    result: list[Path] = []
    for part in raw.split(";"):
        stripped = part.strip()
        if stripped:
            result.append(Path(stripped))
    return result


def _read_target_list(list_file: Path) -> list[Path]:
    """Read one target path per line from *list_file*.

    Blank lines and lines starting with ``#`` are skipped.

    Author: Ron Webb
    Since: 1.0.0
    """
    return [Path(entry) for entry in read_list_file(list_file)]


def _require_list_file(paths: list[Path], message: str) -> Path:
    """Return the only path in *paths*, which must be an existing file.

    Raises :class:`click.UsageError` with *message* otherwise.

    Author: Ron Webb
    Since: 2.2.0
    """
    if len(paths) != 1 or not paths[0].is_file():
        raise click.UsageError(message)
    return paths[0]


def _resolve_search_paths(
    search_path: str, use_list: bool, base_dir: Path | None
) -> list[Path]:
    """Return the files and directories to search for symbol references.

    Without *use_list*, *search_path* is a semicolon-separated path list. With
    it, *search_path* names a file listing directories under *base_dir*.
    Raises :class:`click.UsageError` when only one of *use_list* and
    *base_dir* is given, or the list cannot be searched as written.

    Author: Ron Webb
    Since: 2.2.0
    """
    if base_dir is None:
        if use_list:
            raise click.UsageError("--search-path-list requires --search-path-dir.")
        return _parse_paths(search_path)
    if not use_list:
        raise click.UsageError("--search-path-dir requires --search-path-list.")
    list_file = _require_list_file(
        _parse_paths(search_path),
        "--search-path-list requires --search-path to be a single existing file.",
    )
    try:
        entries = read_list_file(list_file, "utf-8-sig")
    except (OSError, ValueError) as exc:
        raise click.UsageError(
            f"Could not read the --search-path-list file: {exc}"
        ) from exc
    try:
        return resolve_search_dirs(entries, base_dir)
    except ValueError as exc:
        raise click.UsageError(str(exc)) from exc


def _parse_categories(raw: str) -> set[str]:
    """Parse a comma-separated category string into a validated set.

    The ``unused`` alias is expanded into ``unused-import``, ``unused-local``
    and ``unused-symbol``, so the returned set only holds concrete finding
    categories. Raises :class:`click.UsageError` when an unknown category is
    given.

    Author: Ron Webb
    Since: 1.0.0
    """
    requested = {part.strip().lower() for part in raw.split(",") if part.strip()}
    if not requested:
        raise click.UsageError(
            "No categories given. Valid categories: " + ", ".join(CLI_CATEGORIES) + "."
        )
    unknown = requested - set(CLI_CATEGORIES)
    if unknown:
        raise click.UsageError(
            f"Unknown categories: {', '.join(sorted(unknown))}. "
            f"Valid categories: {', '.join(CLI_CATEGORIES)}."
        )
    if CATEGORY_UNUSED_ALIAS in requested:
        requested.discard(CATEGORY_UNUSED_ALIAS)
        requested.update(UNUSED_CATEGORIES)
    return requested


def _scan_and_store(task: tuple[Path, SessionStore, str, set[str]]) -> None:
    """Scan one file and write its results to the session store.

    Accepts a 4-tuple so the function can be passed directly to
    :meth:`concurrent.futures.Executor.map` without a closure.

    Author: Ron Webb
    Since: 1.0.0
    """
    file_path, store, session_id, categories = task
    result = scan_file(file_path)
    findings = [f for f in result.findings if _category_enabled(f.category, categories)]
    store.insert_findings(session_id, findings)
    if CATEGORY_UNUSED_SYMBOL in categories:
        store.insert_definitions(session_id, result.definitions)
    store.insert_identifiers(session_id, result.usages)


def _category_enabled(category: str, categories: set[str]) -> bool:
    """Return whether *category* should be reported given selected *categories*.

    Author: Ron Webb
    Since: 1.0.0
    """
    return category in categories


def _load_ignore_file(ignore_path: Path, base_dir: Path) -> IgnoreFile | None:
    """Load an :class:`IgnoreFile` from *ignore_path*, logging failures.

    Returns ``None`` on a missing or non-UTF-8 file instead of raising.

    Author: Ron Webb
    Since: 1.0.0
    """
    try:
        return IgnoreFile(ignore_path, base_dir=base_dir)
    except FileNotFoundError:
        _logger.warning("Ignore file not found at %s", ignore_path)
        return None
    except UnicodeDecodeError as exc:
        _logger.warning("Ignore file at %s is not valid UTF-8: %s", ignore_path, exc)
        return None


def _build_ignore(base_dir: Path) -> IgnoreFile | None:
    """Build a path-ignore matcher anchored at *base_dir*.

    The ignore filename is resolved from ``config.ini``'s
    ``[override] ignore-file`` setting under :data:`CONF_DIR`; when that file
    is missing, the bundled default ``.codepruneignore`` is tried instead.
    Returns ``None`` when neither ignore file is usable, so callers can
    proceed without path filtering instead of failing the whole scan.

    Author: Ron Webb
    Since: 1.0.0
    """
    custom_path = Path(CONF_DIR) / _config.get_ignore_file()
    ignore = _load_ignore_file(custom_path, base_dir)
    _logger.debug("Loaded ignore file from %s: %s", custom_path, ignore)
    if ignore is not None:
        return ignore
    if custom_path == Path(PATH_IGNORE_PATH):
        return None
    return _load_ignore_file(Path(PATH_IGNORE_PATH), base_dir)


class _CombinedIgnore:
    """Path matcher that ignores a path when any wrapped matcher does.

    Author: Ron Webb
    Since: 1.1.0
    """

    def __init__(self, matchers: list[IgnoreFile]) -> None:
        """Store the matchers to consult.

        Author: Ron Webb
        Since: 1.1.0
        """
        self._matchers = matchers

    def is_ignored(self, path: Path) -> bool:
        """Return whether any wrapped matcher ignores *path*.

        Author: Ron Webb
        Since: 1.1.0
        """
        return any(matcher.is_ignored(path) for matcher in self._matchers)


def _build_target_ignore(target: Path) -> IgnoreFile | None:
    """Build a matcher from the ``.codepruneignore`` located at *target*.

    The file is looked up in *target* itself (or its parent for a file target)
    under a fixed name, so it is not affected by ``config.ini``. Returns
    ``None`` when there is no such file.

    Author: Ron Webb
    Since: 1.1.0
    """
    base_dir = target if target.is_dir() else target.parent
    ignore_path = base_dir / _TARGET_IGNORE_FILENAME
    if not ignore_path.is_file():
        return None
    return _load_ignore_file(ignore_path, base_dir)


def _build_combined_ignore(target: Path) -> _CombinedIgnore | None:
    """Combine the configured ignore file with the target's ``.codepruneignore``.

    The target-level file extends, rather than replaces, the configured one.

    Author: Ron Webb
    Since: 1.1.0
    """
    matchers = [m for m in (_build_ignore(target), _build_target_ignore(target)) if m]
    return _CombinedIgnore(matchers) if matchers else None


def _walk_unignored(
    root: Path, ignore: IgnoreFile | _CombinedIgnore | None
) -> Generator[Path, None, None]:
    """Recursively yield files under *root*, pruning directories matched by *ignore*.

    Author: Ron Webb
    Since: 1.0.0
    """
    with os.scandir(root) as entries:
        for entry in entries:
            path = Path(entry.path)
            if ignore is not None and ignore.is_ignored(path):
                continue
            if entry.is_dir():
                yield from _walk_unignored(path, ignore)
            elif entry.is_file():
                yield path


def discover_files(
    path: Path,
    extensions: list[str],
    ignore: IgnoreFile | _CombinedIgnore | None = None,
    restrict_to_supported: bool = True,
) -> list[Path]:
    """Discover source files under *path*.

    By default only files with an extension in :data:`SUPPORTED_EXTENSIONS`
    are returned and *extensions* narrows that set further. With
    ``restrict_to_supported=False`` (used for search paths) *extensions* is
    taken as-is and an empty list accepts every file. Both files and
    directories are accepted. When *ignore* is given, matching files are
    skipped and matching directories are pruned from the walk entirely.

    Author: Ron Webb
    Since: 1.0.0
    """
    candidates: list[Path]
    if path.is_file():
        candidates = [] if ignore is not None and ignore.is_ignored(path) else [path]
    elif path.is_dir():
        candidates = sorted(_walk_unignored(path, ignore))
    else:
        return []

    if restrict_to_supported:
        allowed = (
            SUPPORTED_EXTENSIONS.intersection(extensions)
            if extensions
            else SUPPORTED_EXTENSIONS
        )
    elif not extensions:
        return candidates
    else:
        allowed = frozenset(extensions)
    return [f for f in candidates if f.suffix.lower() in allowed]


def _build_progress() -> Progress:
    """Return a :class:`~rich.progress.Progress` with the CLI's standard columns.

    Shared by every long-running phase (file scanning, symbol search) so they
    all render a spinner, bar, completed-count and elapsed time consistently.

    Author: Ron Webb
    Since: 1.4.0
    """
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=_console,
        transient=True,
    )


def _run_concurrent_scan(
    files: list[Path],
    store: SessionStore,
    session_id: str,
    workers: int,
    categories: set[str],
) -> None:
    """Scan *files* concurrently and store results under *session_id*.

    Displays a live progress bar via the module-level rich console.

    Author: Ron Webb
    Since: 1.0.0
    """
    with _build_progress() as progress:
        task = progress.add_task("[cyan]Scanning\u2026", total=len(files))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(_scan_and_store, (f, store, session_id, categories)): f
                for f in files
            }
            for future in concurrent.futures.as_completed(futures):
                try:
                    future.result()
                except Exception as exc:  # pylint: disable=broad-exception-caught
                    _logger.warning("Failed to scan %s: %s", futures[future], exc)
                progress.advance(task)


@click.command()
@click.version_option(
    version=__version__, prog_name=_APP_NAME, message="%(prog)s v%(version)s"
)
@click.argument("path")
@click.option(
    "--ext",
    default="",
    help=(
        "Comma-separated file extensions to include "
        "(e.g. py,java,js,ts,gs,gsx). Omit to scan every supported file."
    ),
)
@click.option(
    "--output",
    default="code-prune-output",
    help=(
        "Base name (without extension) for the output file(s) "
        "(default: code-prune-output)."
    ),
)
@click.option(
    "--output-dir",
    "output_dir",
    default="reports",
    type=click.Path(path_type=Path),
    help=(
        "Directory where the output file will be written "
        "(default: reports). "
        "The filename from --output is placed inside this directory."
    ),
)
@click.option(
    "--format",
    "fmt",
    default="json",
    type=click.Choice(_VALID_FORMATS),
    help="Output format: json, html, or all (default: json).",
)
@click.option(
    "--workers",
    type=click.IntRange(min=1),
    default=min(32, (os.cpu_count() or 1) + 4),
    help=(
        "Number of parallel worker threads used to scan files and to read "
        "--search-path files "
        "(default: min(32, cpu_count + 4))."
    ),
)
@click.option(
    "--db",
    "db_path",
    default=str(Path(tempfile.gettempdir()) / "code_prune.db"),
    type=click.Path(path_type=Path),
    help=(
        "Path to the SQLite scratch database used to store scan results "
        "during a run (default: <system-temp>/code_prune.db). "
        "Session records are removed after the report is written."
    ),
)
@click.option(
    "--categories",
    default=",".join(CLI_CATEGORIES),
    help=(
        "Comma-separated categories to report: "
        f"{', '.join(CLI_CATEGORIES)} (default: all). "
        "'unused' is shorthand for unused-import, unused-local and "
        "unused-symbol (cross-file unused functions/classes/methods)."
    ),
)
@click.option(
    "--target-list",
    "target_list",
    is_flag=True,
    default=False,
    help=(
        "Treat PATH as a single existing file listing target paths (files "
        "and/or directories), one per line, instead of a semicolon-separated "
        "path list. Blank lines and lines starting with '#' are skipped."
    ),
)
@click.option(
    "--search-path",
    "search_path",
    default="",
    help=(
        "Semicolon-separated files and/or directories searched textually for "
        "each unused-symbol candidate. A symbol found there is not reported. "
        "Classes are matched by name; functions/methods by a whole-word regex. "
        "With --search-path-list it names one file listing directories instead."
    ),
)
@click.option(
    "--search-path-list",
    "search_path_list",
    is_flag=True,
    default=False,
    help=(
        "Treat --search-path as a single existing file listing directories, one "
        "per line, each placed under --search-path-dir. Blank lines and lines "
        "starting with '#' are skipped. Requires --search-path-dir."
    ),
)
@click.option(
    "--search-path-dir",
    "search_path_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default=None,
    help=(
        "Existing directory placed before every entry of the "
        "--search-path-list file. Requires --search-path-list."
    ),
)
@click.option(
    "--search-ext",
    "search_ext",
    default="",
    help=(
        "Comma-separated extensions of the files to search in --search-path "
        "(e.g. xml,json,py). Omit to search every text file."
    ),
)
@click.option(
    "--baseline",
    "baseline_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help=(
        "Baseline file of known findings (as written by --write-baseline). "
        "Findings it already lists are counted but not reported, so only new "
        "dead code shows up."
    ),
)
@click.option(
    "--write-baseline",
    "write_baseline_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=None,
    help=(
        "Write every finding of this run to PATH as a baseline, then report as "
        "usual. Use it once to pin the current state of an existing project."
    ),
)
@click.option(
    "--fail-on-findings",
    "fail_on_findings",
    is_flag=True,
    default=False,
    help=(
        "Exit with status 1 when any finding is reported. Combine with "
        "--baseline so a build fails only on newly introduced dead code."
    ),
)
def main(  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals
    path: str,
    ext: str,
    output: str,
    output_dir: Path,
    fmt: str,
    workers: int,
    db_path: Path,
    categories: str,
    target_list: bool,
    search_path: str,
    search_path_list: bool,
    search_path_dir: Path | None,
    search_ext: str,
    baseline_path: Path | None,
    write_baseline_path: Path | None,
    fail_on_findings: bool,
) -> None:
    """Scan source files for unreachable, unused, and obsolete code.

    Author: Ron Webb
    Since: 1.0.0
    """
    _header = f"{_APP_NAME} v{__version__}"
    _logger.info(_header)
    _console.print(f"[bold]{_header}[/bold]")
    extensions = _parse_extensions(ext) if ext else []
    unsupported = sorted(set(extensions) - SUPPORTED_EXTENSIONS)
    if unsupported:
        _console.print(
            f"[yellow]Ignoring unsupported extension(s): {', '.join(unsupported)}[/yellow]"
        )
    selected_categories = _parse_categories(categories)
    baseline = _load_baseline(baseline_path)
    search_paths = _resolve_search_paths(search_path, search_path_list, search_path_dir)
    search_extensions = _parse_extensions(search_ext)
    if search_extensions and not search_paths:
        raise click.UsageError("--search-ext requires --search-path.")
    paths = _parse_paths(path)
    if target_list:
        paths = _read_target_list(
            _require_list_file(
                paths, "--target-list requires PATH to be a single existing file."
            )
        )

    files = _discover_all_files(paths, extensions)
    if not files:
        _logger.info("No files found in %s", path)
        _console.print("[yellow]No files found.[/yellow]")
        return

    _console.print(f"[bold]Scanning[/bold] {len(files)} file(s)\u2026")

    searcher = _build_searcher(search_paths, search_extensions, workers)
    name_ignore_patterns = _load_name_ignore_patterns(selected_categories)
    findings, interrupted = _scan_project(
        files,
        db_path,
        workers,
        selected_categories,
        searcher,
        name_ignore_patterns,
    )

    if interrupted:
        raise SystemExit(1)

    if write_baseline_path is not None:
        _write_baseline(findings, write_baseline_path)

    suppressed = 0
    if baseline is not None:
        findings, suppressed = baseline.split(findings)

    stem = Path(output).stem
    if not stem:
        raise click.UsageError("--output must name a file, not an empty string.")
    try:
        written = write_outputs(
            findings,
            output_dir,
            stem,
            fmt,
            paths_scanned=[str(p) for p in paths],
            categories=sorted(selected_categories),
            suppressed=suppressed,
        )
    except OSError as exc:
        raise click.ClickException(
            f"Could not write the report to {output_dir}: {exc}"
        ) from exc

    _logger.info(
        "Found %s finding(s) -> %s", len(findings), ", ".join(str(w) for w in written)
    )
    _console.print(
        f"[bold green]Found {len(findings)} finding(s)[/bold green]"
        + _suppressed_suffix(suppressed)
        + " -> "
        + ", ".join(str(w) for w in written)
    )
    if fail_on_findings and findings:
        raise SystemExit(1)


def _load_baseline(path: Path | None) -> Baseline | None:
    """Read the baseline file at *path*, or ``None`` when none was given.

    A malformed baseline is reported as a one-line error rather than a
    traceback, because the file is hand-editable and meant to be committed.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    if path is None:
        return None
    try:
        return Baseline.load(path)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc


def _write_baseline(findings: list[dict[str, object]], path: Path) -> None:
    """Write *findings* to *path* as a baseline under the current timestamp.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    baseline = Baseline.from_findings(findings)
    try:
        baseline.save(path, datetime.now().strftime(_BASELINE_TIMESTAMP_FORMAT))
    except OSError as exc:
        raise click.ClickException(
            f"Could not write the baseline to {path}: {exc}"
        ) from exc
    _console.print(f"[bold]Baseline written[/bold] {path} ({baseline.size} finding(s))")


def _suppressed_suffix(suppressed: int) -> str:
    """Return the console suffix naming findings hidden by the baseline.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    if not suppressed:
        return ""
    return f" ({suppressed} known finding(s) hidden by the baseline)"


def _discover_all_files(
    paths: list[Path], extensions: list[str], restrict_to_supported: bool = True
) -> list[Path]:
    """Discover the de-duplicated set of files to scan across *paths*.

    Author: Ron Webb
    Since: 1.0.0
    """
    seen: set[Path] = set()
    files: list[Path] = []
    with _console.status("[bold cyan]Discovering files\u2026", spinner="dots"):
        for target_path in paths:
            ignore = _build_combined_ignore(target_path)
            for found_file in discover_files(
                target_path, extensions, ignore, restrict_to_supported
            ):
                if found_file not in seen:
                    seen.add(found_file)
                    files.append(found_file)
    return files


def _build_searcher(
    search_paths: list[Path], search_extensions: list[str], workers: int = 1
) -> SymbolSearcher | None:
    """Build a :class:`SymbolSearcher` over *search_paths*, or ``None`` when unset.

    *workers* is the number of threads used to read the search files.

    Author: Ron Webb
    Since: 1.2.0
    """
    if not search_paths:
        return None
    search_files = _discover_all_files(search_paths, search_extensions, False)
    _logger.info("Searching %s file(s) for unused-symbol references", len(search_files))
    return SymbolSearcher(search_files, workers)


def _load_name_ignore_patterns(categories: set[str]) -> list[re.Pattern[str]]:
    """Load the symbol-name ignore patterns needed for *categories*.

    Only the ``unused-symbol`` pass reads them, so they are loaded (and, if
    malformed, reported) before the scan starts instead of after every file has
    been processed.

    Author: ghostfix-pm
    Since: 2.2.0
    """
    if CATEGORY_UNUSED_SYMBOL not in categories:
        return []
    try:
        return load_name_ignore_patterns(Path(SYMBOL_IGNORE_PATH))
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc


def _compute_unused_symbols(
    store: SessionStore,
    session_id: str,
    name_ignore_patterns: list[re.Pattern[str]],
    searcher: SymbolSearcher | None,
) -> list[dict[str, object]]:
    """Resolve ``unused-symbol`` findings, reporting progress when *searcher* is set.

    Without a search path this is instant (a single SQL anti-join), so no
    progress bar is shown. With one, every search file has to be read
    textually, which can take a while and would otherwise leave the CLI
    looking unresponsive; a live progress bar is shown in that case.

    Author: Ron Webb
    Since: 1.4.0
    """
    if searcher is None:
        return store.compute_unused_symbols(session_id, name_ignore_patterns)
    with _build_progress() as progress:
        task = progress.add_task(
            "[cyan]Searching for symbol references\u2026", total=searcher.file_count
        )
        return store.compute_unused_symbols(
            session_id,
            name_ignore_patterns,
            searcher,
            on_progress=lambda: progress.advance(task),
        )


def _scan_project(  # pylint: disable=too-many-arguments,too-many-positional-arguments
    files: list[Path],
    db_path: Path,
    workers: int,
    categories: set[str],
    searcher: SymbolSearcher | None = None,
    name_ignore_patterns: list[re.Pattern[str]] | None = None,
) -> tuple[list[dict[str, object]], bool]:
    """Run the full scan pipeline and return ``(findings, interrupted)``.

    *name_ignore_patterns* are the loaded symbol-name ignore patterns; when
    ``None`` they are read from the configured ``symbol_ignore`` file.

    Author: Ron Webb
    Since: 1.0.0
    """
    session_id = str(uuid.uuid4())
    store = SessionStore(db_path)
    interrupted = False
    findings: list[dict[str, object]] = []
    try:
        _run_concurrent_scan(files, store, session_id, workers, categories)
        findings = store.read_findings(session_id)
        if CATEGORY_UNUSED_SYMBOL in categories:
            patterns = (
                name_ignore_patterns
                if name_ignore_patterns is not None
                else load_name_ignore_patterns(Path(SYMBOL_IGNORE_PATH))
            )
            findings.extend(
                _compute_unused_symbols(store, session_id, patterns, searcher)
            )
    except KeyboardInterrupt:
        interrupted = True
        _console.print("[yellow]Scan interrupted by user.[/yellow]")
    finally:
        store.delete_session(session_id)
        store.close()
    return findings, interrupted
