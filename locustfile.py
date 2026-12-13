"""Compare booking endpoint performance, not same-seat contention.

Every request uses a fresh UUID seat ID. v2 measures queue acceptance latency,
not the time until its background confirmation finishes.
"""

import os
from uuid import uuid4

from locust import HttpUser, between, task


BOOKING_ENDPOINT = os.environ.get("BOOKING_ENDPOINT", "/v1/bookings")
EXPECTED_STATUS = {"/v1/bookings": 200, "/v2/bookings": 202}
if BOOKING_ENDPOINT not in EXPECTED_STATUS:
    raise ValueError("BOOKING_ENDPOINT must be /v1/bookings or /v2/bookings")


class StudentUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.student_id = f"student-{uuid4().hex}"

    @task
    def book_seat(self):
        payload = {
            "student_id": self.student_id,
            "seat_id": f"seat-{uuid4().hex}",
            "time_slot": "2026-12-14T09:00/10:00",
        }
        with self.client.post(
            BOOKING_ENDPOINT,
            json=payload,
            name=BOOKING_ENDPOINT,
            catch_response=True,
            allow_redirects=False,
        ) as response:
            expected = EXPECTED_STATUS[BOOKING_ENDPOINT]
            if response.status_code != expected:
                response.failure(
                    f"Expected HTTP {expected}, got {response.status_code}"
                )
            else:
                response.success()
