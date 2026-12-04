"""Check concurrent removal on a dedicated empty lab queue."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--count", type=int, default=200)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    base = args.url.rstrip("/")

    def post(route, data=b""):
        request = Request(base + route, data=data, method="POST",
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=60) as response:
                return response.status, response.read().decode("utf-8")
        except HTTPError as error:
            return error.code, error.read().decode("utf-8")
        except OSError as error:
            return 0, str(error)

    names = [f"next-{i:03d}" for i in range(args.count)]
    for ticket, name in enumerate(names, 1):
        outcome = post("/join", json.dumps({"name": name}).encode("utf-8"))
        if outcome != (200, str(ticket)):
            raise SystemExit(f"Expected a dedicated empty queue. Join returned {outcome!r}")

    start = Event()

    def take():
        start.wait()
        return post("/next")

    with ThreadPoolExecutor(max_workers=min(32, args.count)) as executor:
        futures = [executor.submit(take) for _ in names]
        start.set()
        replies = [future.result() for future in futures]

    actual = Counter(body for status, body in replies if status == 200)
    expected = Counter(names)
    failed = [(status, body) for status, body in replies if status != 200]
    final = post("/next")
    passed = actual == expected and not failed and final == (404, "empty")
    print(json.dumps({
        "sent": args.count,
        "successful": actual.total(),
        "missing_names": list((expected - actual).elements()),
        "extra_names": list((actual - expected).elements()),
        "errors": failed,
        "final_next": {"status": final[0], "body": final[1]},
        "passed": passed,
    }, indent=2, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
