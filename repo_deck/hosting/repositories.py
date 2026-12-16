"""Repository metadata and bare-repository lifecycle."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import sqlite3
import subprocess

from .auth import User
from .config import Settings
from .database import connect


@dataclass(frozen=True)
class Repository:
    id: int
    owner_id: int
    owner: str
    name: str
    description: str
    visibility: str
    created_at: str


class RepositoryInitializationError(RuntimeError):
    """Raised when a bare Git repository could not be initialized."""


def repository_path(settings: Settings, repository_id: int) -> Path:
    root = settings.repositories_dir.resolve()
    path = root / f"{repository_id}.git"
    if path.is_symlink() or path.resolve(strict=False).parent != root:
        raise ValueError("Invalid repository identifier")
    return path


def _from_row(row: sqlite3.Row) -> Repository:
    return Repository(
        id=row["id"],
        owner_id=row["owner_id"],
        owner=row["owner"],
        name=row["name"],
        description=row["description"],
        visibility=row["visibility"],
        created_at=row["created_at"],
    )


def list_repositories(settings: Settings, viewer_id: int | None) -> list[Repository]:
    with connect(settings.database_path) as connection:
        if viewer_id is None:
            rows = connection.execute(
                """
                SELECT repositories.*, users.username AS owner
                FROM repositories JOIN users ON users.id = repositories.owner_id
                WHERE repositories.visibility = 'public'
                ORDER BY repositories.created_at DESC, repositories.id DESC
                """
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT repositories.*, users.username AS owner
                FROM repositories JOIN users ON users.id = repositories.owner_id
                WHERE repositories.visibility = 'public' OR repositories.owner_id = ?
                ORDER BY repositories.created_at DESC, repositories.id DESC
                """,
                (viewer_id,),
            ).fetchall()
    return [_from_row(row) for row in rows]


def get_repository(
    settings: Settings, owner: str, name: str
) -> Repository | None:
    with connect(settings.database_path) as connection:
        row = connection.execute(
            """
            SELECT repositories.*, users.username AS owner
            FROM repositories JOIN users ON users.id = repositories.owner_id
            WHERE users.username = ? AND repositories.name = ?
            """,
            (owner, name),
        ).fetchone()
    return _from_row(row) if row is not None else None


def create_repository(
    settings: Settings,
    user: User,
    name: str,
    description: str,
    visibility: str,
) -> Repository:
    path: Path | None = None
    try:
        with connect(settings.database_path) as connection:
            cursor = connection.execute(
                """
                INSERT INTO repositories(owner_id, name, description, visibility, created_at)
                VALUES (?, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
                """,
                (user.id, name, description, visibility),
            )
            repository_id = cursor.lastrowid
            path = repository_path(settings, repository_id)
            result = subprocess.run(
                [
                    "git",
                    "init",
                    "--bare",
                    "--initial-branch=main",
                    f"--template={settings.templates_dir.resolve()}",
                    str(path),
                ],
                cwd=settings.repositories_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
                shell=False,
            )
            if result.returncode:
                raise RepositoryInitializationError(
                    result.stderr.strip() or "Git could not initialize the repository."
                )
            row = connection.execute(
                """
                SELECT repositories.*, users.username AS owner
                FROM repositories JOIN users ON users.id = repositories.owner_id
                WHERE repositories.id = ?
                """,
                (repository_id,),
            ).fetchone()
            return _from_row(row)
    except Exception:
        if path is not None and path.parent == settings.repositories_dir.resolve():
            shutil.rmtree(path, ignore_errors=True)
        raise
