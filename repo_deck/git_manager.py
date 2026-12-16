"""Safe helpers for inspecting and updating local Git repositories."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from typing import Sequence


class GitCommandError(RuntimeError):
    """Raised when a Git command fails."""

    def __init__(self, path: Path, command: Sequence[str], detail: str) -> None:
        self.path = path
        self.command = tuple(command)
        self.detail = detail
        super().__init__(detail or f"Command failed: {' '.join(command)}")


@dataclass(frozen=True)
class RepositoryStatus:
    branch: str
    uncommitted_count: int


@dataclass(frozen=True)
class Commit:
    subject: str
    author: str
    date: str


def _run_git(
    path: Path, args: Sequence[str], *, timeout: int = 30
) -> subprocess.CompletedProcess[str]:
    command = ["git", *args]
    try:
        result = subprocess.run(
            command,
            cwd=path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitCommandError(path, command, str(exc)) from exc

    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise GitCommandError(path, command, detail)
    return result


def discover_repositories(folder: str | Path) -> list[Path]:
    """Find Git working trees below folder, including folder itself if applicable."""
    root = Path(folder).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Folder does not exist: {root}")

    repositories: list[Path] = []
    for current, directories, _files in os.walk(root, followlinks=False):
        current_path = Path(current)
        if (current_path / ".git").exists():
            repositories.append(current_path)
        directories[:] = [name for name in directories if name != ".git"]

    return sorted(repositories, key=lambda path: str(path).casefold())


def get_status(repository: str | Path) -> RepositoryStatus:
    """Return the current branch and number of changed or untracked paths."""
    path = Path(repository).expanduser().resolve()
    branch_result = _run_git(path, ["branch", "--show-current"])
    branch = branch_result.stdout.strip() or "Detached HEAD"

    status_result = _run_git(path, ["status", "--porcelain=v1", "-z", "-uall"])
    records = status_result.stdout.split("\0")
    uncommitted_count = 0
    index = 0
    while index < len(records):
        record = records[index]
        if not record:
            index += 1
            continue
        uncommitted_count += 1
        if "R" in record[:2] or "C" in record[:2]:
            index += 1
        index += 1
    return RepositoryStatus(branch=branch, uncommitted_count=uncommitted_count)


def get_recent_commits(
    repository: str | Path, limit: int = 5
) -> list[Commit]:
    """Return recent commit subjects, authors, and ISO-formatted dates."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    path = Path(repository).expanduser().resolve()
    result = _run_git(
        path,
        ["log", f"-n{limit}", "--format=%s%x00%an%x00%aI"],
    )
    commits: list[Commit] = []
    for line in result.stdout.splitlines():
        fields = line.split("\0", 2)
        if len(fields) == 3:
            commits.append(Commit(subject=fields[0], author=fields[1], date=fields[2]))
    return commits


def stage_all(repository: str | Path) -> None:
    """Stage tracked changes and untracked files."""
    path = Path(repository).expanduser().resolve()
    _run_git(path, ["add", "--all"])


def commit_changes(repository: str | Path, message: str) -> None:
    """Create a commit with the staged changes."""
    message = message.strip()
    if not message:
        raise ValueError("Commit message cannot be empty")
    path = Path(repository).expanduser().resolve()
    _run_git(path, ["commit", "-m", message])


def pull(repository: str | Path) -> None:
    """Pull from the configured upstream, refusing non-fast-forward merges."""
    path = Path(repository).expanduser().resolve()
    _run_git(path, ["pull", "--ff-only"], timeout=120)


def open_in_editor(repository: str | Path) -> None:
    """Open a repository in VS Code, VSCodium, or the configured EDITOR."""
    path = Path(repository).expanduser().resolve()
    editor = shutil.which("code") or shutil.which("codium")
    if editor:
        command = [editor, str(path)]
    else:
        configured_editor = os.environ.get("EDITOR", "").strip()
        command = shlex.split(configured_editor) if configured_editor else []
        if not command or not shutil.which(command[0]):
            raise RuntimeError(
                "No supported editor found. Install VS Code/VSCodium or set EDITOR."
            )
        command.append(str(path))

    try:
        subprocess.Popen(command, shell=False)
    except OSError as exc:
        raise RuntimeError(f"Could not open editor: {exc}") from exc
