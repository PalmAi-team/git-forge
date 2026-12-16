"""Path-validated, explicit unified-diff application."""

from __future__ import annotations

from pathlib import Path, PurePosixPath
import re
import subprocess

MAX_PATCH_CHARS = 64_000
MAX_PATCH_FILES = 50


class PatchApplicationError(ValueError):
    """Raised when a proposed patch is unsafe or cannot be applied."""


def normalize_unified_diff(patch: str) -> str:
    blocks = re.findall(r"```diff[ \t]*\r?\n(.*?)\r?\n```", patch, re.DOTALL)
    if blocks:
        if len(blocks) != 1:
            raise PatchApplicationError("Provide exactly one fenced unified diff.")
        patch = blocks[0]
    return patch.strip() + "\n"


def _validate_relative_path(repository: Path, raw_path: str) -> str:
    if (
        not raw_path
        or raw_path.startswith('"')
        or "\\" in raw_path
        or "\x00" in raw_path
        or ":" in raw_path
    ):
        raise PatchApplicationError("Patch contains an unsupported file path.")
    relative = PurePosixPath(raw_path)
    if relative.is_absolute() or any(
        part in {"", ".", "..", ".git"} for part in raw_path.split("/")
    ):
        raise PatchApplicationError("Patch paths must stay inside the repository.")
    current = repository
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise PatchApplicationError("Patches may not follow symbolic links.")
    target = (repository / Path(*relative.parts)).resolve(strict=False)
    if not target.is_relative_to(repository):
        raise PatchApplicationError("Patch paths must stay inside the repository.")
    return relative.as_posix()


def _patch_files(repository: Path, patch: str) -> list[str]:
    if not patch.strip() or len(patch) > MAX_PATCH_CHARS:
        raise PatchApplicationError("Patch is empty or exceeds the size limit.")
    if "\x00" in patch:
        raise PatchApplicationError("Patch contains invalid binary data.")

    files: set[str] = set()
    saw_diff = False
    for line in patch.splitlines():
        if line.startswith(("new file mode 120000", "old mode 120000", "GIT binary patch")):
            raise PatchApplicationError("Binary and symbolic-link patches are not supported.")
        if line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            raise PatchApplicationError("Rename and copy patches are not supported.")
        if line.startswith("diff --git "):
            parts = line.split()
            if (
                len(parts) != 4
                or not parts[2].startswith("a/")
                or not parts[3].startswith("b/")
            ):
                raise PatchApplicationError(
                    "Patch paths containing whitespace or quoting are not supported."
                )
            old_path = _validate_relative_path(repository, parts[2][2:])
            new_path = _validate_relative_path(repository, parts[3][2:])
            if old_path != new_path:
                raise PatchApplicationError("Rename patches are not supported.")
            files.update((old_path, new_path))
            saw_diff = True
        elif line.startswith("--- ") or line.startswith("+++ "):
            raw_path = line[4:].split("\t", 1)[0]
            if raw_path == "/dev/null":
                continue
            prefix = raw_path[:2]
            if prefix not in {"a/", "b/"}:
                raise PatchApplicationError("Patch must use standard a/ and b/ paths.")
            files.add(_validate_relative_path(repository, raw_path[2:]))

    if not saw_diff or not files:
        raise PatchApplicationError("Expected a unified diff with file paths.")
    if len(files) > MAX_PATCH_FILES:
        raise PatchApplicationError(f"Patches are limited to {MAX_PATCH_FILES} files.")
    return sorted(files)


def apply_unified_diff(repository: str | Path, patch: str) -> list[str]:
    root = Path(repository).resolve(strict=True)
    if not root.is_dir():
        raise PatchApplicationError("Target repository must be a working directory.")
    files = _patch_files(root, patch)
    for file_name in files:
        target = (root / Path(*PurePosixPath(file_name).parts)).resolve(strict=False)
        if not target.is_relative_to(root):
            raise PatchApplicationError("Patch paths must stay inside the repository.")

    for args in (
        ["apply", "--check", "--whitespace=nowarn", "-"],
        ["apply", "--whitespace=nowarn", "-"],
    ):
        try:
            result = subprocess.run(
                ["git", *args],
                cwd=root,
                input=patch,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
                shell=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PatchApplicationError(f"Git could not validate the patch: {exc}") from exc
        if result.returncode:
            detail = result.stderr.strip() or result.stdout.strip()
            raise PatchApplicationError(detail or "Git rejected the patch.")
    return files
