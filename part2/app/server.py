"""HTTP API for the lab queue."""

import json
import os
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter

from app.queue import QueueUnavailable, join, take


class QueueServer(ThreadingHTTPServer):
    request_queue_size = 256


def serve(host: str, port: int, data_dir: str, *, backend=None, metrics=None) -> None:
    """Serve queue requests, using a local file by default."""
    if backend is None:
        directory = Path(data_dir)
        directory.mkdir(parents=True, exist_ok=True)
        queue_path = directory / "queue.txt"
        enqueue = partial(join, queue_path)
        dequeue = partial(take, queue_path)
    else:
        enqueue = backend.join
        dequeue = backend.take

    class Handler(BaseHTTPRequestHandler):
        def handle_one_request(self) -> None:
            if metrics is None:
                super().handle_one_request()
                return
            self._status = None
            started = perf_counter()
            try:
                super().handle_one_request()
            finally:
                if self._status is not None:
                    metrics.observe_http(
                        getattr(self, "command", None), getattr(self, "path", None),
                        self._status, perf_counter() - started,
                    )

        def send_response(self, code, message=None):
            self._status = code
            super().send_response(code, message)

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _reply(self, status: int, text: str) -> None:
            self._send(status, text.encode("utf-8"), "text/plain; charset=utf-8")

        def do_GET(self) -> None:
            if self.path == "/health":
                self._reply(200, "ok")
            elif self.path == "/metrics" and metrics is not None:
                body, content_type = metrics.render()
                self._send(200, body, content_type)
            else:
                self._reply(404, "not found")

        def do_POST(self) -> None:
            if self.path == "/join":
                self._join()
            elif self.path == "/next":
                try:
                    name = dequeue()
                except LookupError:
                    self._reply(404, "empty")
                except QueueUnavailable:
                    self._reply(503, "queue unavailable")
                else:
                    self._reply(200, name)
            else:
                self._reply(404, "not found")

        def _join(self) -> None:
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError("invalid body length")
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("expected an object")
                ticket = enqueue(payload.get("name"))
            except ValueError:
                self._reply(400, "invalid request")
            except QueueUnavailable:
                self._reply(503, "queue unavailable")
            else:
                self._reply(200, str(ticket))

    with QueueServer((host, port), Handler) as server:
        server.serve_forever()


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR", "/data")
    serve("0.0.0.0", port, data_dir)


if __name__ == "__main__":
    main()
