"""Verify the queue HTTP contract on a dedicated, initially empty Redis stack."""

import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def request(base, path, data=None, method="POST"):
    body = None if data is None else json.dumps({"name": data}).encode()
    req = Request(
        base + path, data=body, method=method, headers={"Content-Type": "application/json"}
    )
    try:
        with urlopen(req, timeout=5) as response:
            return response.status, response.read().decode()
    except HTTPError as error:
        return error.code, error.read().decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    base = parser.parse_args().url.rstrip("/")
    checks = [
        ("/health", None, "GET", (200, "ok")),
        ("/next", None, "POST", (404, "empty")),
        ("/join", "   ", "POST", (400, "invalid request")),
        ("/join", "invalid\nname", "POST", (400, "invalid request")),
        ("/join", "x" * 41, "POST", (400, "invalid request")),
        ("/join", 17, "POST", (400, "invalid request")),
        ("/join", "  علی  ", "POST", (200, "1")),
        ("/join", "Sara", "POST", (200, "2")),
        ("/next", None, "POST", (200, "علی")),
        ("/join", "Sara", "POST", (200, "2")),
        ("/next", None, "POST", (200, "Sara")),
        ("/next", None, "POST", (200, "Sara")),
        ("/next", None, "POST", (404, "empty")),
        ("/unknown-path-one", None, "GET", (404, "not found")),
        ("/unknown-path-two", None, "GET", (404, "not found")),
    ]
    for path, data, method, expected in checks:
        actual = request(base, path, data, method)
        if actual != expected:
            raise SystemExit(f"{method} {path}: expected {expected}, got {actual}")
        print(f"{method} {path}: {actual[0]} {actual[1]}")
    print(f"All {len(checks)} Redis queue checks passed.")


if __name__ == "__main__":
    main()
