"""Runtime settings for the REPO-DECK hosting service."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 8000
    max_git_request_bytes: int = 128 * 1024 * 1024
    repositories_root: Path | None = None
    cors_origins: tuple[str, ...] = ()

    @property
    def database_path(self) -> Path:
        return self.data_dir / "repo_deck.sqlite3"

    @property
    def repositories_dir(self) -> Path:
        root = self.repositories_root or (self.data_dir / "repositories")
        return root.resolve()

    @property
    def templates_dir(self) -> Path:
        return self.data_dir / "empty-git-template"

    @property
    def home_dir(self) -> Path:
        return self.data_dir / "service-home"

    @classmethod
    def from_environment(cls) -> Settings:
        default_data_dir = Path.home() / ".repo-deck"
        data_dir = Path(os.environ.get("REPO_DECK_DATA_DIR", default_data_dir))
        host = os.environ.get("HOST", os.environ.get("REPO_DECK_HOST", "127.0.0.1"))
        try:
            port = int(os.environ.get("PORT", os.environ.get("REPO_DECK_PORT", "8000")))
        except ValueError as exc:
            raise ValueError("PORT must be an integer") from exc
        try:
            max_git_request_bytes = int(
                os.environ.get("REPO_DECK_MAX_GIT_REQUEST_BYTES", str(128 * 1024 * 1024))
            )
        except ValueError as exc:
            raise ValueError("REPO_DECK_MAX_GIT_REQUEST_BYTES must be an integer") from exc
        if not 1 <= port <= 65535:
            raise ValueError("PORT must be between 1 and 65535")
        if max_git_request_bytes < 1:
            raise ValueError("REPO_DECK_MAX_GIT_REQUEST_BYTES must be positive")
        repositories_root = Path(
            os.environ.get("REPOS_ROOT_DIR", data_dir / "repositories")
        )
        cors_origins = tuple(
            origin.strip()
            for origin in os.environ.get("CORS_ORIGIN", "").split(",")
            if origin.strip()
        )
        return cls(
            data_dir=data_dir.expanduser().resolve(),
            host=host,
            port=port,
            max_git_request_bytes=max_git_request_bytes,
            repositories_root=repositories_root.expanduser().resolve(),
            cors_origins=cors_origins,
        )


def prepare_data_directories(settings: Settings) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    settings.repositories_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
    settings.templates_dir.mkdir(mode=0o700, exist_ok=True)
    settings.home_dir.mkdir(mode=0o700, exist_ok=True)
