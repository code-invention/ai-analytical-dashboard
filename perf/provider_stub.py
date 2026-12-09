"""AI provider stub for the load test: an OpenAI-compatible chat endpoint with a fixed answer.

It keeps the chat load free of cost and of provider variance (REQ-072, REQ-081). The API under
test must point `OPENAI_BASE_URL` at this server. No prompt text is stored or logged.
Run: `python perf/provider_stub.py` (env: PERF_STUB_PORT, default 8099; PERF_STUB_DELAY_MS,
default 300).
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ANSWER = "Synthetic answer from the load-test stub."


def completion(model: str) -> dict[str, object]:
    return {
        "id": "stub-1",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": ANSWER},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110},
    }


def stream_frames(model: str) -> list[bytes]:
    base = {"id": "stub-1", "object": "chat.completion.chunk", "created": 0, "model": model}
    chunks = [
        {**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": ANSWER}}]},
        {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
    ]
    return [f"data: {json.dumps(c)}\n\n".encode() for c in chunks] + [b"data: [DONE]\n\n"]


class Handler(BaseHTTPRequestHandler):
    delay = float(os.environ.get("PERF_STUB_DELAY_MS", "300")) / 1000

    def do_POST(self) -> None:  # noqa: N802
        size = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            body = {}
        model = str(body.get("model", "stub-model"))
        time.sleep(self.delay)
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for frame in stream_frames(model):
                self.wfile.write(frame)
            return
        payload = json.dumps(completion(model)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


if __name__ == "__main__":
    port = int(os.environ.get("PERF_STUB_PORT", "8099"))
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()  # noqa: S104
