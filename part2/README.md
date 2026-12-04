# Lab queue

From the repository root, run the original tests:

```sh
cd part2
python -m pip install -r requirements-dev.txt
pytest
```

The runtime uses the Python standard library. To run three app replicas behind nginx:

```sh
cp .env.example .env
docker compose up -d --build --scale app=3
docker compose ps
curl -fsS http://localhost:8000/health
```

Run these commands from `part2/`. Set `APP_PORT` in `.env` if port 8000 is busy and update `baseUrl` in the provided Postman collection. Only nginx publishes a host port. Its logs show the upstream address of each request.

`GET /health` returns `ok`. `POST /join` takes JSON such as `{"name":"Ali"}` and returns the current ticket number. `POST /next` removes the first name and returns it, or responds with `404 empty`.

Use a separate Compose project and an empty queue for load tests. The `--drain` option consumes all entries in that queue.

```sh
python tools/concurrent_join.py --url http://localhost:8000 --drain
docker compose logs proxy
docker compose down
```

Compose keeps the named volume after `down`. Every replica uses `/data/queue.lock` to coordinate changes to `/data/queue.txt`. The historical tags `lab-single` and `lab-unlocked` identify the earlier lab stages.

## Bonus stack: Redis and Prometheus

The default `compose.yaml` and original test command still use the file backend.
The separate `compose.bonus.yaml` runs the same HTTP API on Redis with three
replicas, a Redis exporter, and Prometheus. Stop the base stack first or use a
different `APP_PORT` in the ignored `.env` file.

```sh
cp -n .env.example .env
# Generate a value with: openssl rand -hex 24
# Put it in REDIS_PASSWORD in .env. Use only one REDIS_PASSWORD line.
docker compose -f compose.bonus.yaml up -d --build --scale app=3
docker compose -f compose.bonus.yaml ps
```

Redis listens on `db:6379` inside Compose. Redis and its exporter have no
published ports. Prometheus is available at http://127.0.0.1:9090. It discovers
the three application containers directly, so each process has its own scrape
target. Use `prometheus-queries.txt` for the metrics and graphs.

Run the following against a separate, initially empty test stack. The scripts
change and drain that stack's queue.

```sh
python tools/check_redis_queue.py
python tools/concurrent_join.py --drain
python tools/concurrent_next.py
python tools/monitor_load.py
```

Redis persists its append-only file on `redis-data` with `appendfsync everysec`.
A normal shutdown flushes pending writes. A sudden crash can lose about one
second of acknowledged writes. To recreate only the database container, run:

```sh
docker compose -f compose.bonus.yaml stop db
docker compose -f compose.bonus.yaml rm -f db
docker compose -f compose.bonus.yaml up -d --wait db
```

The application returns `503 queue unavailable` when Redis cannot complete a
command. The `/health` endpoint still checks the running HTTP service. In
Prometheus, `up{job="db"}` tells whether the exporter was scraped and
`redis_up{job="db"}` tells whether Redis responded to the exporter.
