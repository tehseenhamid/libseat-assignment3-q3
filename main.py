"""LibSeat prototype: reservations and queued work are lost on restart.

Run one Uvicorn process only: in-memory state is not shared across processes.
"""

import asyncio
from contextlib import asynccontextmanager
import logging
from queue import Queue
from threading import Lock, Thread
import time

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field


logger = logging.getLogger(__name__)


class Booking(BaseModel):
    student_id: str = Field(min_length=1)
    seat_id: str = Field(min_length=1)
    time_slot: str = Field(min_length=1)


def confirm_booking(booking: Booking) -> None:
    """Simulate sending a confirmation; used by both API variants."""
    time.sleep(0.300)
    logger.info("Confirmed booking: %s", booking.model_dump())


def process_confirmations(queue: Queue) -> None:
    while True:
        booking = queue.get()
        try:
            if booking is None:  # Shutdown sentinel follows pending work.
                return
            try:
                confirm_booking(booking)
            except Exception:
                logger.exception("Confirmation failed; this prototype has no retries")
        finally:
            queue.task_done()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.reservations = set()
    app.state.reservation_lock = Lock()
    app.state.confirmation_queue = Queue()
    worker = Thread(
        target=process_confirmations,
        args=(app.state.confirmation_queue,),
        name="libseat-confirmations",
    )
    worker.start()
    try:
        yield
    finally:
        # Graceful shutdown drains pending confirmations before stopping.
        app.state.confirmation_queue.put(None)
        await asyncio.to_thread(worker.join)


app = FastAPI(
    title="LibSeat",
    description=(
        "In-memory prototype. Reservations and queued work are lost on restart. "
        "Use a single server process."
    ),
    lifespan=lifespan,
)


def reserve(booking: Booking, request: Request) -> None:
    key = (booking.seat_id, booking.time_slot)
    with request.app.state.reservation_lock:
        if key in request.app.state.reservations:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Seat is already reserved for this time slot",
            )
        request.app.state.reservations.add(key)


@app.post("/v1/bookings")
def book_v1(booking: Booking, request: Request):
    reserve(booking, request)
    confirm_booking(booking)
    return {"status": "confirmed"}


@app.post("/v2/bookings", status_code=status.HTTP_202_ACCEPTED)
def book_v2(booking: Booking, request: Request):
    reserve(booking, request)
    request.app.state.confirmation_queue.put(booking)
    return {"status": "received"}
