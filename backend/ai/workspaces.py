"""Owner-scoped Git worktrees backed by the hosted bare repositories."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import shutil
import subprocess
import threading
from collections.abc import Iterator

from repo_deck.hosting.config import Settings
from repo_deck.hosting.repositories import Repository, repository_path


class WorkspaceError(RuntimeError):
    """Raised when an isolated repository workspace cannot be prepared safely."""


_lock_guard = threading.Lock()
_workspace_locks = {}


def _lock_for(repository_id: int):
    with _lock_guard:
        return _workspace_locks.setdefault(repository_id, threading.RLock())


@contextmanager
def locked_workspace(repository_id: int) -> Iterator[None]:
    with _lock_for(repository_id):
        yield


def _run_git(
    cwd: Path, args: list[str], *, timeout: int = 60
) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError(f"Git workspace operation failed: {exc}") from exc
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise WorkspaceError(detail or "Git workspace operation failed.")
    return result


def workspace_path(settings: Settings, repository: Repository) -> Path:
    root = settings.repositories_dir.resolve()
    workspaces_root = root / "workspaces"
    path = workspaces_root / str(repository.id)
    if (
        workspaces_root.is_symlink()
        or path.is_symlink()
        or workspaces_root.resolve(strict=False).parent != root
        or path.resolve(strict=False).parent != workspaces_root
    ):
        raise WorkspaceError("Invalid workspace path.")
    return path


def prepare_workspace(settings: Settings, repository: Repository) -> Path:
    """Create or safely fast-forward the owner's persistent checkout."""
    with _lock_for(repository.id):
        repositories_root = settings.repositories_dir.resolve()
        repositories_root.mkdir(parents=True, exist_ok=True)
        bare_path = repository_path(settings, repository.id)
        worktree = workspace_path(settings, repository)
        worktree.parent.mkdir(parents=True, exist_ok=True)

        if worktree.is_symlink():
            raise WorkspaceError("Workspace path must not be a symbolic link.")
        if not worktree.exists():
            try:
                _run_git(
                    repositories_root,
                    ["clone", "--shared", "--", str(bare_path), str(worktree)],
                    timeout=120,
                )
            except WorkspaceError:
                if worktree.exists() and not worktree.is_symlink():
                    shutil.rmtree(worktree)
                raise
        if not worktree.is_dir():
            raise WorkspaceError("Workspace is not a directory.")
        discovered_root = Path(
            _run_git(worktree, ["rev-parse", "--show-toplevel"]).stdout.strip()
        ).resolve()
        if discovered_root != worktree.resolve():
            raise WorkspaceError("Workspace does not match the hosted repository.")

        status = _run_git(
            worktree,
            ["status", "--porcelain=v1", "-uall"],
        ).stdout
        if status:
            return worktree

        _run_git(worktree, ["fetch", "origin"], timeout=120)
        head = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"],
            cwd=worktree,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
            shell=False,
        )
        if head.returncode:
            remote_main = subprocess.run(
                ["git", "rev-parse", "--verify", "refs/remotes/origin/main"],
                cwd=worktree,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
                shell=False,
            )
            if remote_main.returncode == 0:
                _run_git(worktree, ["checkout", "-B", "main", "origin/main"])
            return worktree

        upstream = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
            cwd=worktree,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
            shell=False,
        )
        if upstream.returncode == 0:
            _run_git(worktree, ["merge", "--ff-only", upstream.stdout.strip()])
        return worktree
