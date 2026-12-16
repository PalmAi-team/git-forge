"""FastAPI application for self-hosted REPO-DECK."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import base64
import binascii
import logging
import sqlite3
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth
from .config import Settings
from .database import initialize_database
from .git_http import GitBackendError, run_git_http_backend
from .repositories import (
    Repository,
    RepositoryInitializationError,
    create_repository,
    get_repository,
    list_repositories,
)
from backend.ai.config import AIConfig
from backend.ai.router import create_ai_router

logger = logging.getLogger("repo_deck.hosting")
settings = Settings.from_environment()
ai_config = AIConfig.from_environment()
STATIC_DIR = Path(__file__).parent / "static"


class Credentials(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=39,
        pattern=r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$",
    )
    password: str = Field(min_length=12, max_length=256)


class RepositoryCreate(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
    )
    description: str = Field(default="", max_length=500)
    visibility: Literal["private", "public"] = "private"


class PublicUser(BaseModel):
    username: str


class AuthResponse(BaseModel):
    token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: str
    user: PublicUser


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database(settings)
    yield


app = FastAPI(title="REPO-DECK", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        allow_credentials=False,
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path == "/" or request.url.path.startswith("/static/"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; connect-src 'self'; script-src 'self'; "
            "style-src 'self'; img-src 'self' data:; base-uri 'self'; "
            "form-action 'self'; frame-ancestors 'none'"
        )
    return response


def _unauthorized(detail: str = "Authentication required.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": 'Bearer realm="repo-deck"'},
    )


def _bearer_user(request: Request, *, optional: bool) -> auth.AuthenticatedUser | None:
    authorization = request.headers.get("authorization")
    if authorization is None:
        if optional:
            return None
        raise _unauthorized()
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.casefold() != "bearer" or not token.strip():
        raise _unauthorized("Invalid bearer credentials.")
    user = auth.authenticate_token(settings, token.strip())
    if user is None:
        raise _unauthorized("Invalid or expired credentials.")
    return user


def require_authenticated_user(request: Request) -> auth.AuthenticatedUser:
    user = _bearer_user(request, optional=False)
    if user is None:
        raise _unauthorized()
    return user


def _git_user(request: Request) -> auth.AuthenticatedUser | None:
    authorization = request.headers.get("authorization")
    if authorization is None:
        return None
    scheme, separator, credential = authorization.partition(" ")
    if not separator:
        raise _unauthorized("Invalid Git credentials.")
    if scheme.casefold() == "bearer":
        user = auth.authenticate_token(settings, credential.strip())
    elif scheme.casefold() == "basic":
        try:
            decoded = base64.b64decode(credential.strip(), validate=True)
            username, delimiter, token = decoded.partition(b":")
            if not delimiter:
                raise ValueError("Malformed credentials")
            user = auth.authenticate_git_token(
                settings,
                username.decode("utf-8"),
                token.decode("ascii"),
            )
        except (binascii.Error, UnicodeDecodeError, UnicodeEncodeError, ValueError):
            user = None
    else:
        user = None
    if user is None:
        raise _unauthorized("Invalid or expired Git credentials.")
    return user


def _repository_json(repository: Repository) -> dict[str, object]:
    return {
        "owner": repository.owner,
        "name": repository.name,
        "description": repository.description,
        "visibility": repository.visibility,
        "created_at": repository.created_at,
        "clone_url": f"/git/{repository.owner}/{repository.name}.git",
    }


def _visible_repository(
    owner: str, name: str, user: auth.AuthenticatedUser | None
) -> Repository:
    repository = get_repository(settings, owner, name)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")
    if repository.visibility == "private" and (
        user is None or user.id != repository.owner_id
    ):
        raise HTTPException(status_code=404, detail="Repository not found.")
    return repository


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/api/auth/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(credentials: Credentials) -> AuthResponse:
    try:
        user, token, expires_at = auth.register(
            settings, credentials.username, credentials.password
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail="Username is already in use.") from exc
    return AuthResponse(
        token=token,
        expires_at=expires_at,
        user=PublicUser(username=user.username),
    )


@app.post("/api/auth/login", response_model=AuthResponse)
def login(credentials: Credentials) -> AuthResponse:
    result = auth.login(settings, credentials.username, credentials.password)
    if result is None:
        raise _unauthorized("Username or password is incorrect.")
    user, token, expires_at = result
    return AuthResponse(
        token=token,
        expires_at=expires_at,
        user=PublicUser(username=user.username),
    )


@app.get("/api/me", response_model=PublicUser)
def current_user(user: auth.AuthenticatedUser = Depends(require_authenticated_user)) -> PublicUser:
    return PublicUser(username=user.username)


@app.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(user: auth.AuthenticatedUser = Depends(require_authenticated_user)) -> Response:
    auth.revoke_token(settings, user.token_hash)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/repos")
def repositories(request: Request) -> list[dict[str, object]]:
    user = _bearer_user(request, optional=True)
    found = list_repositories(settings, user.id if user else None)
    return [_repository_json(repository) for repository in found]


@app.post("/api/repos", status_code=status.HTTP_201_CREATED)
def create_repo(
    payload: RepositoryCreate,
    user: auth.AuthenticatedUser = Depends(require_authenticated_user),
) -> dict[str, object]:
    try:
        repository = create_repository(
            settings,
            user,
            payload.name,
            payload.description,
            payload.visibility,
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail="You already have a repository with that name."
        ) from exc
    except RepositoryInitializationError as exc:
        logger.exception("Could not initialize bare repository")
        raise HTTPException(
            status_code=500, detail="Could not initialize the Git repository."
        ) from exc
    return _repository_json(repository)


@app.get("/api/repos/{owner}/{name}")
def repository_details(
    owner: str, name: str, request: Request
) -> dict[str, object]:
    user = _bearer_user(request, optional=True)
    return _repository_json(_visible_repository(owner, name, user))


def _git_action(request: Request, git_path: str) -> str:
    if request.method == "GET" and git_path == "info/refs":
        service = request.query_params.get("service")
        if service == "git-upload-pack":
            return "read"
        if service == "git-receive-pack":
            return "write"
    elif request.method == "POST" and git_path == "git-upload-pack":
        return "read"
    elif request.method == "POST" and git_path == "git-receive-pack":
        return "write"
    raise HTTPException(status_code=404, detail="Unsupported Git HTTP operation.")


@app.api_route(
    "/git/{owner}/{name}.git/{git_path:path}",
    methods=["GET", "POST"],
    include_in_schema=False,
)
async def git_smart_http(
    owner: str, name: str, git_path: str, request: Request
) -> Response:
    action = _git_action(request, git_path)
    repository = get_repository(settings, owner, name)
    if repository is None:
        raise HTTPException(status_code=404, detail="Repository not found.")

    user = _git_user(request)
    if action == "read":
        if repository.visibility == "private" and (
            user is None or user.id != repository.owner_id
        ):
            raise HTTPException(status_code=404, detail="Repository not found.")
    elif user is None:
        raise _unauthorized("A repository token is required to push.")
    elif user.id != repository.owner_id:
        raise HTTPException(status_code=403, detail="Only the owner can push.")

    length = request.headers.get("content-length")
    if length:
        try:
            content_length = int(length)
            if content_length < 0:
                raise ValueError("Negative content length")
            if content_length > settings.max_git_request_bytes:
                raise HTTPException(status_code=413, detail="Git request is too large.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid content length.") from exc
    body_buffer = bytearray()
    async for chunk in request.stream():
        if len(body_buffer) + len(chunk) > settings.max_git_request_bytes:
            raise HTTPException(status_code=413, detail="Git request is too large.")
        body_buffer.extend(chunk)
    body = bytes(body_buffer)

    client = request.client.host if request.client else "unknown"
    server_name = request.url.hostname or "localhost"
    server_port = str(request.url.port or (443 if request.url.scheme == "https" else 80))
    try:
        result = await asyncio.to_thread(
            run_git_http_backend,
            settings,
            repository,
            git_path,
            request.method,
            request.scope["query_string"].decode("latin-1"),
            request.headers,
            body,
            client,
            server_name,
            server_port,
            user.username if user else None,
        )
    except GitBackendError as exc:
        logger.exception("Git HTTP backend failed")
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(
        content=result.body,
        status_code=result.status_code,
        headers=result.headers,
    )


app.include_router(
    create_ai_router(
        lambda: settings,
        lambda: ai_config,
        require_authenticated_user,
    )
)


def main() -> None:
    import uvicorn

    uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
