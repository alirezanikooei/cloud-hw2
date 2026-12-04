"""Prometheus metrics for one queue service replica."""

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

from app.queue import QueueUnavailable

LATENCY_BUCKETS = (.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5)
HTTP_LABELS = ("route", "method", "status")
ROUTES = {"/health", "/join", "/next", "/metrics"}
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


class QueueMetrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "http_requests_total", "HTTP responses", HTTP_LABELS, registry=self.registry
        )
        self.errors = Counter(
            "http_errors_total", "HTTP responses with 4xx or 5xx status",
            HTTP_LABELS, registry=self.registry,
        )
        self.http_duration = Histogram(
            "http_request_duration_seconds", "HTTP response duration in seconds",
            HTTP_LABELS, buckets=LATENCY_BUCKETS, registry=self.registry,
        )
        self.db_duration = Histogram(
            "db_operation_duration_seconds", "Redis command duration in seconds",
            ("operation", "result"), buckets=LATENCY_BUCKETS, registry=self.registry,
        )
        self.queue_length = Gauge(
            "queue_length", "Current length of the shared Redis queue",
            registry=self.registry,
        )

    def track_queue(self, backend):
        def current_length():
            try:
                return backend.length()
            except QueueUnavailable:
                return float("nan")

        self.queue_length.set_function(current_length)

    def observe_http(self, method, path, status, elapsed):
        route = path if path in ROUTES else "unmatched"
        method = method if method in METHODS else "OTHER"
        labels = (route, method, str(status))
        self.requests.labels(*labels).inc()
        self.http_duration.labels(*labels).observe(elapsed)
        if 400 <= status < 600:
            self.errors.labels(*labels).inc()

    def render(self):
        return generate_latest(self.registry), CONTENT_TYPE_LATEST
