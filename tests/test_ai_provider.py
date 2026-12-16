import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest

from backend.ai.config import AIConfig
from backend.ai.provider import check_provider, stream_chat


class MockOpenAIHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_GET(self) -> None:
        body = json.dumps({"data": [{"id": "test-coder"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        request_body = json.loads(self.rfile.read(length))
        if request_body.get("model") != "test-coder" or not request_body.get("stream"):
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for token in ("streamed ", "code response"):
            chunk = json.dumps({"choices": [{"delta": {"content": token}}]})
            self.wfile.write(f"data: {chunk}\n\n".encode())
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()

    def log_message(self, _format: str, *_args: object) -> None:
        return


class AIProviderTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.config = AIConfig(
            base_url=f"http://127.0.0.1:{self.server.server_port}/v1",
            api_key="test-key",
            model="test-coder",
        )

    async def asyncTearDown(self) -> None:
        await asyncio.to_thread(self.server.shutdown)
        self.server.server_close()
        self.thread.join(timeout=5)

    async def test_health_and_openai_compatible_sse_stream(self) -> None:
        health = await check_provider(self.config)
        self.assertEqual(health["status"], "online")
        self.assertTrue(health["model_available"])

        tokens = [
            token
            async for token in stream_chat(
                self.config,
                [{"role": "user", "content": "Explain this code."}],
            )
        ]
        self.assertEqual(tokens, ["streamed ", "code response"])


if __name__ == "__main__":
    unittest.main()
