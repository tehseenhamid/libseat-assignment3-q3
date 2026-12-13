# LibSeat prototype

Requires Python 3.10 or newer. From this directory:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/docs for the interactive API.

Both endpoints accept JSON with string fields `student_id`, `seat_id`, and
`time_slot`. Time slots are opaque strings; use a consistent format.

```sh
curl -i http://127.0.0.1:8000/v1/bookings \
  -H 'Content-Type: application/json' \
  -d '{"student_id":"s1","seat_id":"A1","time_slot":"2026-12-14T09:00/10:00"}'

curl -i http://127.0.0.1:8000/v2/bookings \
  -H 'Content-Type: application/json' \
  -d '{"student_id":"s2","seat_id":"A2","time_slot":"2026-12-14T09:00/10:00"}'
```

- `/v1/bookings` reserves the seat, runs the simulated 300 ms confirmation
  inside the request, and returns HTTP 200 with `{"status":"confirmed"}`.
- `/v2/bookings` reserves the seat, enqueues the same confirmation function for
  a worker thread, and returns HTTP 202 with `{"status":"received"}` without
  waiting for confirmation. Acceptance does not mean confirmation has finished.
- Both variants share reservations. An exact `(seat_id, time_slot)` duplicate
  returns HTTP 409. A lock protects the check and insert together.

Reservations and queued work exist only in memory and are lost on restart.
Run exactly one server process: multiple workers would have independent state
and could accept conflicting bookings. FastAPI lifespan starts the worker and
gracefully drains its queue before stopping it. Abrupt termination can lose
pending work; there is no persistence, retry mechanism, or delivery guarantee.
The 300 ms delay is a simulation, not a measured benchmark result.

## Locust workload

Install the updated requirements and keep the FastAPI server running. In a
second terminal, activate the same virtual environment and run one variant:

```sh
BOOKING_ENDPOINT=/v1/bookings locust -f locustfile.py --host http://127.0.0.1:8000
# Or stop Locust and run v2:
BOOKING_ENDPOINT=/v2/bookings locust -f locustfile.py --host http://127.0.0.1:8000
```

Open http://localhost:8089 and select the user count and spawn rate. The endpoint
defaults to `/v1/bookings`; other endpoint values are rejected. Each simulated
student waits 1–3 seconds between actions and sends a fresh UUID seat ID on
every request. Requests have a stable name per endpoint for aggregated stats.
Only HTTP 200 for v1 or HTTP 202 for v2 counts as success; unexpected responses,
including conflicts, count as failures.

This workload compares successful booking endpoint performance and does not
test same-seat contention. v2 response time measures queue acceptance, not
confirmation completion. Its queue may build up under load. Use the same load
settings for each variant and restart the app between runs to clear reservations
and queued work (graceful shutdown first drains the queue). No benchmark results
are supplied.
