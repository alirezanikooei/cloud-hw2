"""Run the queue using Redis and per-replica Prometheus metrics."""

import os

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.metrics import QueueMetrics
from app.redis_queue import RedisQueue
from app.server import serve


def main():
    metrics = QueueMetrics()
    with Redis(
        host=os.environ.get("REDIS_HOST", "db"),
        port=int(os.environ.get("REDIS_PORT", "6379")),
        password=os.environ["REDIS_PASSWORD"],
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
        # A lost response does not prove that a write failed.
        retry=Retry(NoBackoff(), 0),
    ) as client:
        backend = RedisQueue(client, "lab:queue", metrics.db_duration)
        metrics.track_queue(backend)
        serve(
            "0.0.0.0", int(os.environ.get("PORT", "8000")), "/data",
            backend=backend, metrics=metrics,
        )


if __name__ == "__main__":
    main()
