"""
Long AI work that must finish even if the server restarts (Render free plan sleeps and restarts; a deploy restarts).

Every long job (avatar video, short video, one-click film, the Animation module's video job) keeps its progress in
the database step by step: what was already made is saved as soon as it is made, and a video request sent to
OpenRouter is saved (its OpenRouter job id) BEFORE we wait for it. So after a restart nothing that was already paid
for is asked for again: a finished step is skipped, a video job already sent is only checked again and downloaded.

This module:
- runs each job at most once at a time in this server process (`run`, `launch`);
- `heartbeat(...)`: a job still working touches its row now and then (also while it waits for a video), so it is
  never mistaken for a dead one;
- `start_resumer()`: when the server starts, and every minute after, picks up jobs whose row says "working" but
  that nobody has touched for a while (their process died) and runs them again from where they stopped.
"""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

from sqlalchemy import update

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_running: set[str] = set()
_started = False

STALE_AFTER = timedelta(seconds=150)  # a working job not touched for this long belongs to a process that died
SCAN_EVERY = 60  # seconds


def _now() -> datetime:
    return datetime.now(timezone.utc)


def is_running(key: str) -> bool:
    with _lock:
        return key in _running


def run(key: str, target: Callable[..., None], *args) -> bool:
    """Run target(*args) here and now, unless the same job is already running in this process."""
    with _lock:
        if key in _running:
            return False
        _running.add(key)
    try:
        target(*args)
    except Exception:  # noqa: BLE001 - the job records its own failure; never take the server down
        logger.exception("Background job %s stopped with an error", key)
    finally:
        with _lock:
            _running.discard(key)
    return True


def launch(key: str, target: Callable[..., None], *args) -> bool:
    """Run target(*args) in a background thread, unless it is already running."""
    if is_running(key):
        return False
    thread = threading.Thread(target=run, args=(key, target, *args), name=f"job-{key}", daemon=True)
    thread.start()
    return True


def heartbeat(model, row_id: int, *, every: float = 30.0) -> Callable[[], None]:
    """A function that marks the row as alive (updated_at = now) at most every `every` seconds."""
    last = {"at": 0.0}

    def beat() -> None:
        if time.monotonic() - last["at"] < every:
            return
        last["at"] = time.monotonic()
        from app.database.session import SessionLocal

        db = SessionLocal()
        try:
            db.execute(update(model).where(model.id == row_id).values(updated_at=_now()))
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        finally:
            db.close()

    return beat


# ------------------------------------------------------------------ the jobs, each with its own database session
def run_quick_creation(item_id: int) -> None:
    from app.database.session import SessionLocal
    from app.models.quick_creation import QuickCreation
    from app.services.quick_create_service import QuickCreateService

    db = SessionLocal()
    try:
        item = db.get(QuickCreation, item_id)
        if item is None or item.status != "working":
            return
        service = QuickCreateService(db)
        if item.kind == "avatar_video":
            service.run_avatar_video(item_id)
        elif item.kind == "short_video":
            service.run_short_video(item_id)
    finally:
        db.close()


def run_film(film_id: int) -> None:
    from app.database.session import SessionLocal
    from app.services.one_click_service import OneClickService

    db = SessionLocal()
    try:
        OneClickService(db).run(film_id)
    finally:
        db.close()


def run_video_job(job_id: int) -> None:
    from app.database.session import SessionLocal
    from app.services.video_generation_service import VideoGenerationService

    db = SessionLocal()
    try:
        VideoGenerationService(db).run_job(job_id)
    finally:
        db.close()


def quick_key(item_id: int) -> str:
    return f"quick:{item_id}"


def film_key(film_id: int) -> str:
    return f"film:{film_id}"


def video_job_key(job_id: int) -> str:
    return f"videojob:{job_id}"


# ------------------------------------------------------------------ picking up jobs a dead process left behind
def _stale(updated_at) -> bool:
    if updated_at is None:
        return True
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    return _now() - updated_at > STALE_AFTER


def resume_stale() -> int:
    """Start again every job that should be running but is not. Returns how many were started."""
    from app.database.session import SessionLocal
    from app.models.one_click_film import OneClickFilm
    from app.models.quick_creation import QuickCreation
    from app.models.video_generation_job import VideoGenerationJob

    started = 0
    db = SessionLocal()
    try:
        items = (
            db.query(QuickCreation.id, QuickCreation.updated_at)
            .filter(QuickCreation.status == "working", QuickCreation.kind.in_(("avatar_video", "short_video")))
            .all()
        )
        for item_id, updated in items:
            if _stale(updated) and not is_running(quick_key(item_id)):
                started += launch(quick_key(item_id), run_quick_creation, item_id)

        films = db.query(OneClickFilm).filter(OneClickFilm.status.in_(("queued", "running"))).all()
        film_jobs = set()
        for film in films:
            job_id = (film.progress or {}).get("video_job_id") or getattr(film, "video_job_id", None)
            if job_id:
                film_jobs.add(int(job_id))
            if _stale(film.updated_at) and not is_running(film_key(film.id)):
                started += launch(film_key(film.id), run_film, film.id)

        jobs = (
            db.query(VideoGenerationJob.id, VideoGenerationJob.updated_at)
            .filter(VideoGenerationJob.status.in_(("queued", "planning", "generating", "assembling")))
            .all()
        )
        for job_id, updated in jobs:
            if job_id in film_jobs:
                continue  # its one-click film picks it up
            if _stale(updated) and not is_running(video_job_key(job_id)):
                started += launch(video_job_key(job_id), run_video_job, job_id)
    except Exception:  # noqa: BLE001 - try again on the next round
        db.rollback()
        logger.exception("Could not look for unfinished jobs")
    finally:
        db.close()
    if started:
        logger.info("Picked up %s unfinished job(s)", started)
    return started


def start_resumer() -> None:
    """Called once when the server starts: picks up unfinished jobs now and keeps watching."""
    global _started
    with _lock:
        if _started:
            return
        _started = True

    def loop() -> None:
        time.sleep(5)
        while True:
            resume_stale()
            time.sleep(SCAN_EVERY)

    threading.Thread(target=loop, name="job-resumer", daemon=True).start()