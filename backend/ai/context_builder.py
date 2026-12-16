"""Bounded, path-safe repository context collection for DeckPilot."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import subprocess

MAX_ACTIVE_FILE_BYTES = 160_000
MAX_ACTIVE_FILE_CHARS = 16_000
MAX_TREE_CHARS = 8_000
MAX_STATUS_CHARS = 4_000
MAX_DIFF_CHARS = 12_000
MAX_STAGED_DIFF_CHARS = 16_000
MAX_CONTEXT_CHARS = 60_000
MAX_SELECTION_LINES = 300


@dataclass(frozen=True)
class RepositoryContext:
    active_file: str
    active_file_content: str
    tree: str
    status: str
    diff: str
    staged_diff: str


def _truncate(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[:limit] + "\n[truncated to fit the context limit]"


def _git(repository: Path, args: list[str], *, limit: int = 30) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repository,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=limit,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"[git {' '.join(args)} failed: {exc}]"
    output = result.stdout.strip()
    if result.returncode:
        detail = result.stderr.strip() or output or "Git command failed."
        return f"[git {' '.join(args)} failed: {detail}]"
    return output


def _safe_active_file(repository: Path, active_file: str) -> tuple[Path, str]:
    if (
        not active_file
        or "\x00" in active_file
        or "\\" in active_file
        or ":" in active_file
    ):
        raise ValueError("active_file must be a non-empty repository-relative path.")
    relative = PurePosixPath(active_file)
    if relative.is_absolute() or any(
        part in {"", ".", "..", ".git"} for part in relative.parts
    ):
        raise ValueError("active_file must stay inside the repository.")
    candidate = (repository / Path(*relative.parts)).resolve(strict=True)
    if not candidate.is_relative_to(repository) or not candidate.is_file():
        raise ValueError("active_file must identify a file inside the repository.")
    return candidate, relative.as_posix()


def _read_active_file(
    repository: Path,
    active_file: str | None,
    selection_start: int | None,
    selection_end: int | None,
) -> tuple[str, str]:
    if active_file is None:
        if selection_start is not None or selection_end is not None:
            raise ValueError("A file is required when selecting line ranges.")
        return "(not selected)", "[No active file was provided.]"

    path, display_path = _safe_active_file(repository, active_file)
    if (selection_start is None) != (selection_end is None):
        raise ValueError("Provide both selection_start and selection_end.")
    if selection_start is not None and selection_end is not None:
        if selection_start < 1 or selection_end < selection_start:
            raise ValueError("Selected lines must be a valid one-based range.")
        if selection_end - selection_start + 1 > MAX_SELECTION_LINES:
            raise ValueError(f"Selections are limited to {MAX_SELECTION_LINES} lines.")

    with path.open("rb") as source:
        raw = source.read(MAX_ACTIVE_FILE_BYTES + 1)
    if b"\0" in raw[:4096]:
        return display_path, "[Binary file content omitted.]"
    too_large = len(raw) > MAX_ACTIVE_FILE_BYTES
    text = raw[:MAX_ACTIVE_FILE_BYTES].decode("utf-8", errors="replace")
    lines = text.splitlines()

    if selection_start is not None and selection_end is not None:
        if selection_start > len(lines):
            raise ValueError("The selected line range is outside the file.")
        content = "\n".join(lines[selection_start - 1 : selection_end])
        content = f"Lines {selection_start}-{min(selection_end, len(lines))}:\n{content}"
    else:
        content = text[:MAX_ACTIVE_FILE_CHARS]
    if too_large or len(content) > MAX_ACTIVE_FILE_CHARS:
        content = _truncate(content, MAX_ACTIVE_FILE_CHARS)
    return display_path, content


def build_repository_context(
    repository: str | Path,
    *,
    active_file: str | None,
    selection_start: int | None = None,
    selection_end: int | None = None,
    client_staged_diff: str | None = None,
) -> RepositoryContext:
    root = Path(repository).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Repository workspace must be a directory.")
    is_worktree = _git(root, ["rev-parse", "--is-inside-work-tree"])
    if is_worktree != "true":
        raise ValueError("AI context requires a Git working tree.")

    file_name, file_content = _read_active_file(
        root, active_file, selection_start, selection_end
    )
    tree_result = _git(
        root, ["ls-files", "--cached", "--others", "--exclude-standard", "-z"]
    )
    tree = "\n".join(item for item in tree_result.split("\0") if item)
    if tree:
        tree = _truncate(tree, MAX_TREE_CHARS)
    else:
        tree = "[No tracked or non-ignored files.]"

    status = _truncate(
        _git(root, ["status", "--short", "--branch", "--untracked-files=all"]),
        MAX_STATUS_CHARS,
    )
    unstaged_diff = _truncate(
        _git(root, ["diff", "--no-ext-diff", "--unified=2"]), MAX_DIFF_CHARS
    )
    staged_diff = _git(
        root, ["diff", "--cached", "--no-ext-diff", "--unified=2"]
    )
    if not staged_diff and client_staged_diff:
        staged_diff = client_staged_diff
    staged_diff = _truncate(staged_diff, MAX_STAGED_DIFF_CHARS)

    context = RepositoryContext(
        active_file=file_name,
        active_file_content=file_content,
        tree=tree,
        status=status,
        diff=unstaged_diff,
        staged_diff=staged_diff,
    )
    if len(format_repository_context(context)) > MAX_CONTEXT_CHARS:
        raise ValueError("Repository context exceeded the configured character limit.")
    return context


def format_repository_context(context: RepositoryContext) -> str:
    return (
        f"Active file: {context.active_file}\n"
        f"Active file contents:\n{context.active_file_content}\n\n"
        f"Repository file tree:\n{context.tree}\n\n"
        f"Git status:\n{context.status}\n\n"
        f"Unstaged git diff:\n{context.diff or '[No unstaged changes.]'}\n\n"
        f"Staged git diff:\n{context.staged_diff or '[No staged changes.]'}"
    )
