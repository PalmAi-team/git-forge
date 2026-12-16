"""CGI bridge to Git's built-in Smart HTTP backend."""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
import subprocess
from collections.abc import Mapping

from .config import Settings
from .repositories import Repository, repository_path

CGI_RESPONSE_HEADERS = {
    "cache-control": "Cache-Control",
    "content-type": "Content-Type",
    "expires": "Expires",
    "pragma": "Pragma",
}


@dataclass(frozen=True)
class GitHttpResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes


class GitBackendError(RuntimeError):
    """Raised when git-http-backend fails or returns invalid CGI output."""


def _parse_cgi_response(output: bytes) -> GitHttpResponse:
    separator = b"\r\n\r\n"
    split_at = output.find(separator)
    if split_at < 0:
        separator = b"\n\n"
        split_at = output.find(separator)
    if split_at < 0:
        raise GitBackendError("Git returned an invalid HTTP response.")

    raw_headers = output[:split_at].decode("latin-1").splitlines()
    body = output[split_at + len(separator) :]
    status_code = 200
    response_headers: dict[str, str] = {}
    for line in raw_headers:
        name, delimiter, value = line.partition(":")
        if not delimiter:
            continue
        key = name.strip().lower()
        value = value.strip()
        if key == "status":
            match = re.match(r"(\d{3})\b", value)
            if match:
                status_code = int(match.group(1))
        elif key in CGI_RESPONSE_HEADERS:
            response_headers[CGI_RESPONSE_HEADERS[key]] = value
    return GitHttpResponse(status_code, response_headers, body)


def run_git_http_backend(
    settings: Settings,
    repository: Repository,
    git_path: str,
    method: str,
    query_string: str,
    headers: Mapping[str, str],
    body: bytes,
    remote_addr: str,
    server_name: str,
    server_port: str,
    remote_user: str | None,
) -> GitHttpResponse:
    service_home = settings.home_dir.resolve()
    environment = {
        "PATH": os.environ.get("PATH", os.defpath),
        "HOME": str(service_home),
        "XDG_CONFIG_HOME": str(service_home / ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_PROJECT_ROOT": str(settings.repositories_dir.resolve()),
        "GIT_HTTP_EXPORT_ALL": "1",
        "PATH_INFO": f"/{repository.id}.git/{git_path}",
        "QUERY_STRING": query_string,
        "REQUEST_METHOD": method,
        "CONTENT_TYPE": headers.get("content-type", ""),
        "CONTENT_LENGTH": str(len(body)),
        "SERVER_PROTOCOL": "HTTP/1.1",
        "SERVER_NAME": server_name,
        "SERVER_PORT": server_port,
        "REMOTE_ADDR": remote_addr,
    }
    git_protocol = headers.get("git-protocol")
    if git_protocol:
        environment["HTTP_GIT_PROTOCOL"] = git_protocol
    if remote_user:
        environment["REMOTE_USER"] = remote_user
    for name in ("SYSTEMROOT", "WINDIR", "PATHEXT"):
        if name in os.environ:
            environment[name] = os.environ[name]

    path = repository_path(settings, repository.id)
    if not path.is_dir():
        raise GitBackendError("The repository storage is unavailable.")
    try:
        result = subprocess.run(
            ["git", "http-backend"],
            cwd=settings.repositories_dir,
            env=environment,
            input=body,
            capture_output=True,
            timeout=300,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitBackendError("Git's HTTP backend could not complete the request.") from exc
    if result.returncode:
        raise GitBackendError("Git's HTTP backend failed.")
    return _parse_cgi_response(result.stdout)
