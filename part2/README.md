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
