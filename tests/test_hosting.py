import base64
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from repo_deck.hosting import server
from repo_deck.hosting.config import Settings
from repo_deck.hosting.repositories import get_repository
from backend.ai.workspaces import prepare_workspace
from backend.ai.config import AIConfig


class HostingApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous_settings = server.settings
        self.previous_ai_config = server.ai_config
        server.settings = Settings(data_dir=Path(self.temp_dir.name))
        self.client_context = TestClient(server.app)
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)
        server.settings = self.previous_settings
        server.ai_config = self.previous_ai_config
        self.temp_dir.cleanup()

    def register(self, username: str) -> tuple[str, str]:
        response = self.client.post(
            "/api/auth/register",
            json={"username": username, "password": "valid-test-password-2026"},
        )
        self.assertEqual(response.status_code, 201, response.text)
        payload = response.json()
        return payload["token"], payload["user"]["username"]

    @staticmethod
    def bearer(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def basic(username: str, token: str) -> dict[str, str]:
        credential = base64.b64encode(f"{username}:{token}".encode()).decode()
        return {"Authorization": f"Basic {credential}"}

    def create_repository(
        self, token: str, name: str, visibility: str = "private"
    ) -> dict[str, object]:
        response = self.client.post(
            "/api/repos",
            headers=self.bearer(token),
            json={"name": name, "visibility": visibility},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_registration_private_repository_and_owner_visibility(self) -> None:
        token, username = self.register("alice")
        repository = self.create_repository(token, "private-project")

        self.assertEqual(repository["visibility"], "private")
        self.assertEqual(repository["clone_url"], "/git/alice/private-project.git")
        self.assertEqual(
            subprocess.run(
                [
                    "git",
                    "--git-dir",
                    str(Path(self.temp_dir.name) / "repositories" / "1.git"),
                    "symbolic-ref",
                    "HEAD",
                ],
                check=True,
                capture_output=True,
                text=True,
            ).stdout.strip(),
            "refs/heads/main",
        )
        self.assertEqual(self.client.get("/api/repos").json(), [])
        self.assertEqual(
            self.client.get("/api/repos/alice/private-project").status_code, 404
        )
        owned = self.client.get(
            "/api/repos", headers=self.bearer(token)
        ).json()
        self.assertEqual([repo["name"] for repo in owned], ["private-project"])

        other_token, _ = self.register("bob")
        response = self.client.get(
            "/api/repos/alice/private-project",
            headers=self.bearer(other_token),
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(username, "alice")

    def test_public_git_read_and_owner_only_push_advertisement(self) -> None:
        token, username = self.register("alice")
        self.create_repository(token, "open-project", visibility="public")

        public_advertisement = self.client.get(
            "/git/alice/open-project.git/info/refs?service=git-upload-pack"
        )
        self.assertEqual(public_advertisement.status_code, 200, public_advertisement.text)
        self.assertIn("git-upload-pack", public_advertisement.text)

        anonymous_push = self.client.get(
            "/git/alice/open-project.git/info/refs?service=git-receive-pack"
        )
        self.assertEqual(anonymous_push.status_code, 401)

        owner_push = self.client.get(
            "/git/alice/open-project.git/info/refs?service=git-receive-pack",
            headers=self.basic(username, token),
        )
        self.assertEqual(owner_push.status_code, 200, owner_push.text)

        other_token, other_username = self.register("bob")
        other_push = self.client.get(
            "/git/alice/open-project.git/info/refs?service=git-receive-pack",
            headers=self.basic(other_username, other_token),
        )
        self.assertEqual(other_push.status_code, 403)

    def test_duplicate_account_and_repository_are_rejected(self) -> None:
        token, _ = self.register("alice")
        duplicate_user = self.client.post(
            "/api/auth/register",
            json={"username": "alice", "password": "valid-test-password-2026"},
        )
        self.assertEqual(duplicate_user.status_code, 409)

        self.create_repository(token, "project")
        duplicate_repo = self.client.post(
            "/api/repos",
            headers=self.bearer(token),
            json={"name": "PROJECT"},
        )
        self.assertEqual(duplicate_repo.status_code, 409)

    def test_logout_revokes_bearer_token(self) -> None:
        token, _ = self.register("alice")
        self.assertEqual(
            self.client.get("/api/me", headers=self.bearer(token)).status_code, 200
        )
        self.assertEqual(
            self.client.post("/api/auth/logout", headers=self.bearer(token)).status_code,
            204,
        )
        self.assertEqual(
            self.client.get("/api/me", headers=self.bearer(token)).status_code, 401
        )

    def test_chat_streams_provider_tokens_from_bounded_repository_context(self) -> None:
        token, _ = self.register("alice")
        self.create_repository(token, "assistant-project")
        repository = get_repository(
            server.settings, "alice", "assistant-project"
        )
        self.assertIsNotNone(repository)
        workspace = prepare_workspace(server.settings, repository)
        (workspace / "example.py").write_text(
            "def answer():\n    return 42\n", encoding="utf-8"
        )

        async def fake_stream(_config, messages):
            self.assertIn("def answer", messages[1]["content"])
            yield "The function returns "
            yield "42."

        from unittest.mock import patch

        with patch("backend.ai.router.stream_chat", fake_stream):
            response = self.client.post(
                "/api/ai/chat",
                headers=self.bearer(token),
                json={
                    "owner": "alice",
                    "repository": "assistant-project",
                    "mode": "explain",
                    "active_file": "example.py",
                    "selection_start": 1,
                    "selection_end": 2,
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn('"token": "The function returns "', response.text)
        self.assertIn('"token": "42."', response.text)
        self.assertIn("data: [DONE]", response.text)

    def test_apply_requires_explicit_safe_unified_diff(self) -> None:
        token, _ = self.register("alice")
        self.create_repository(token, "patch-project")
        repository = get_repository(server.settings, "alice", "patch-project")
        self.assertIsNotNone(repository)
        workspace = prepare_workspace(server.settings, repository)
        target = workspace / "example.py"
        target.write_text("answer = 1\n", encoding="utf-8")
        patch = (
            "diff --git a/example.py b/example.py\n"
            "--- a/example.py\n"
            "+++ b/example.py\n"
            "@@ -1 +1 @@\n"
            "-answer = 1\n"
            "+answer = 2\n"
        )

        response = self.client.post(
            "/api/ai/apply",
            headers=self.bearer(token),
            json={"owner": "alice", "repository": "patch-project", "patch": patch},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(target.read_text(encoding="utf-8"), "answer = 2\n")
        self.assertFalse(response.json()["committed"])
        self.assertIn("+answer = 2", response.json()["applied_patch"])

        traversal_patch = (
            "diff --git a/../escaped.txt b/../escaped.txt\n"
            "--- a/../escaped.txt\n"
            "+++ b/../escaped.txt\n"
            "@@ -1 +1 @@\n"
            "-old\n"
            "+new\n"
        )
        rejected = self.client.post(
            "/api/ai/apply",
            headers=self.bearer(token),
            json={
                "owner": "alice",
                "repository": "patch-project",
                "patch": traversal_patch,
            },
        )
        self.assertEqual(rejected.status_code, 422)
        self.assertFalse((workspace.parent / "escaped.txt").exists())

    def test_chat_rejects_paths_outside_the_repository(self) -> None:
        token, _ = self.register("alice")
        self.create_repository(token, "path-check")
        response = self.client.post(
            "/api/ai/chat",
            headers=self.bearer(token),
            json={
                "owner": "alice",
                "repository": "path-check",
                "mode": "explain",
                "active_file": "../../etc/passwd",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("inside the repository", response.json()["detail"])

    def test_commit_message_mode_uses_staged_git_diff(self) -> None:
        token, _ = self.register("alice")
        self.create_repository(token, "commit-context")
        repository = get_repository(server.settings, "alice", "commit-context")
        self.assertIsNotNone(repository)
        workspace = prepare_workspace(server.settings, repository)
        staged_file = workspace / "new_file.py"
        staged_file.write_text("answer = 42\n", encoding="utf-8")
        subprocess.run(["git", "add", "new_file.py"], cwd=workspace, check=True)

        async def fake_stream(_config, messages):
            self.assertIn("new_file.py", messages[1]["content"])
            yield "feat: add answer module"

        from unittest.mock import patch

        with patch("backend.ai.router.stream_chat", fake_stream):
            response = self.client.post(
                "/api/ai/chat",
                headers=self.bearer(token),
                json={
                    "owner": "alice",
                    "repository": "commit-context",
                    "mode": "commit-msg",
                },
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn("feat: add answer module", response.text)

    def test_ai_health_reports_unreachable_provider_setup(self) -> None:
        server.ai_config = AIConfig(
            base_url="http://127.0.0.1:1/v1",
            api_key="test-key",
            model="test-model",
        )
        response = self.client.get("/api/ai/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "offline")
        self.assertEqual(response.json()["model"], "test-model")
        self.assertIn("ollama serve", response.json()["setup_instructions"])


if __name__ == "__main__":
    unittest.main()
