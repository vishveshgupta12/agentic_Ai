"""Workspace tools restricted to the sample practice repository."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path, PureWindowsPath


SAMPLE_REPO = (Path(__file__).resolve().parent.parent / "sample-repo").resolve()


def _resolve_file_path(file_path: str) -> Path:
    """Resolve a relative path and reject traversal or symlink escapes."""
    if Path(file_path).is_absolute() or PureWindowsPath(file_path).is_absolute():
        raise ValueError("File paths must be relative to sample-repo.")

    path_parts = file_path.replace("\\", "/").split("/")
    if ".." in path_parts or PureWindowsPath(file_path).drive:
        raise ValueError("File paths cannot escape sample-repo.")

    resolved_path = (SAMPLE_REPO / file_path).resolve()
    try:
        resolved_path.relative_to(SAMPLE_REPO)
    except ValueError as exc:
        raise ValueError("File paths must stay inside sample-repo.") from exc
    return resolved_path


def list_files() -> list[str]:
    """Return all file paths under sample-repo, relative to that directory."""
    return sorted(
        path.relative_to(SAMPLE_REPO).as_posix()
        for path in SAMPLE_REPO.rglob("*")
        if path.is_file()
    )


def read_file(file_path: str) -> str:
    """Read a sample-repo file and prefix each line with its line number."""
    path = _resolve_file_path(file_path)
    if not path.is_file():
        return f"File not found: {file_path}"

    contents = path.read_text(encoding="utf-8")
    return "\n".join(
        f"{line_number:4}: {line}"
        for line_number, line in enumerate(contents.splitlines(), start=1)
    )


def write_file(file_path: str, content: str) -> str:
    """Write content to a file inside sample-repo."""
    path = _resolve_file_path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Re-resolve after creating parent directories to guard against symlinks.
    path = _resolve_file_path(file_path)
    path.write_text(content, encoding="utf-8")
    return f"Wrote {file_path} ({len(content)} characters)."


def run_tests() -> dict[str, bool | int | str]:
    """Run pytest in sample-repo and return status plus captured output."""
    try:
        result = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider"],
            cwd=SAMPLE_REPO,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        return {
            "passed": False,
            "status": "timeout",
            "returncode": -1,
            "stdout": stdout,
            "stderr": stderr,
        }

    return {
        "passed": result.returncode == 0,
        "status": "passed" if result.returncode == 0 else "failed",
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }
