"""Generate five concurrent join batches and continuous safe probes on a test queue."""

import argparse
from pathlib import Path
import subprocess
import sys
from threading import Event, Thread
from time import monotonic

from check_redis_queue import request


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--interval", type=float, default=30)
    args = parser.parse_args()
    url = args.url.rstrip("/")
    stopped = Event()
    probe_errors = []

    def probes():
        while not stopped.is_set():
            try:
                if request(url, "/health", method="GET") != (200, "ok"):
                    probe_errors.append("health")
                if request(url, "/join", "") != (400, "invalid request"):
                    probe_errors.append("invalid join")
            except OSError as error:
                probe_errors.append(str(error))
            stopped.wait(1)

    worker = Thread(target=probes, daemon=True)
    worker.start()
    client = Path(__file__).with_name("concurrent_join.py")
    started = monotonic()
    try:
        for batch in range(5):
            deadline = started + batch * args.interval
            stopped.wait(max(0, deadline - monotonic()))
            print(f"Batch {batch + 1}: 200 parallel joins, then drain", flush=True)
            subprocess.run(
                [sys.executable, str(client), "--url", url, "--drain"], check=True
            )
        stopped.wait(max(0, started + 5 * args.interval - monotonic()))
    finally:
        stopped.set()
        worker.join()
    if probe_errors:
        raise SystemExit(f"Probe failures: {probe_errors}")


if __name__ == "__main__":
    main()
