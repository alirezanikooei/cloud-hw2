"""A shared FIFO backed by one Redis list."""

from time import perf_counter

from redis import Redis
from redis.exceptions import RedisError

from app.queue import QueueUnavailable, validate_name


class RedisQueue:
    def __init__(self, client: Redis, key: str, duration):
        self.client = client
        self.key = key
        self.duration = duration

    def _run(self, operation, command, *args):
        started = perf_counter()
        outcome = "ok"
        try:
            return command(self.key, *args)
        except RedisError as error:
            outcome = "error"
            raise QueueUnavailable("Redis did not complete the operation") from error
        finally:
            self.duration.labels(operation, outcome).observe(perf_counter() - started)

    def join(self, name: str) -> int:
        # RPUSH appends and returns the new list length in one Redis command.
        return self._run("join", self.client.rpush, validate_name(name))

    def take(self) -> str:
        # LPOP removes and returns exactly one name in one Redis command.
        name = self._run("next", self.client.lpop)
        if name is None:
            raise LookupError("empty")
        return name

    def length(self) -> int:
        return self._run("length", self.client.llen)
