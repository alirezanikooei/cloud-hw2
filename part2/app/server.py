"""HTTP API for the lab queue."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from app.queue import join, take


class QueueServer(ThreadingHTTPServer):
    request_queue_size = 256


def serve(host: str, port: int, data_dir: str) -> None:
    """Serve queue requests until stopped."""
    directory = Path(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    queue_path = directory / "queue.txt"

    class Handler(BaseHTTPRequestHandler):
        def _reply(self, status: int, text: str) -> None:
            body = text.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/health":
                self._reply(200, "ok")
            else:
                self._reply(404, "not found")

        def do_POST(self) -> None:
            if self.path == "/join":
                self._join()
            elif self.path == "/next":
                try:
                    name = take(queue_path)
                except LookupError:
                    self._reply(404, "empty")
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
                ticket = join(queue_path, payload.get("name"))
            except ValueError:
                self._reply(400, "invalid request")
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
