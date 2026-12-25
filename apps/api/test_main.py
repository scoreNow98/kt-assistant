import asyncio
import gc

from fastapi.testclient import TestClient

from main import app


def test_health_answers_even_without_a_database(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"api": "ok", "db": "down", "pgvector": None}


def test_answer_slot_is_released_when_a_stream_is_dropped_unread():
    import threading

    import main

    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    response = main.holding_slot(iter(['{"delta": "x"}\n']), slots)
    assert not slots.acquire(blocking=False)  # still held while the response exists
    del response
    gc.collect()
    assert slots.acquire(blocking=False)


loops = []  # kept, so that closing them does not tidy up what the server should


def leave_half_way(response):
    """Reads two lines of a streamed response, then goes away, as a closed browser tab does.

    The event loop stays open and nothing is garbage-collected, as in a quiet server."""

    async def visit():
        left, lines = asyncio.Event(), []

        async def receive():
            await left.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message.get("body"):
                lines.append(message["body"])
            if len(lines) == 2:
                left.set()
                await asyncio.sleep(0.05)  # the server notices while the model is still writing

        await response({"type": "http", "asgi": {"spec_version": "2.3"}}, receive, send)

    gc.disable()
    try:
        loops.append(asyncio.new_event_loop())
        loops[-1].run_until_complete(visit())
    finally:
        gc.enable()


def test_answer_slot_is_released_at_once_when_the_person_leaves():
    import itertools
    import threading

    import main

    slots = threading.BoundedSemaphore(1)
    slots.acquire()
    response = main.holding_slot(('{"delta": "x"}\n' for _ in itertools.count()), slots)
    leave_half_way(response)
    assert slots.acquire(blocking=False)
