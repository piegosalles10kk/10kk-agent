"""Background thread that fires due monitors every 60 seconds."""

import logging
import threading
import time
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

_thread: threading.Thread | None = None
_stop_event = threading.Event()


def _run_loop() -> None:
    from app.database import SessionLocal
    from app.monitors.models import Monitor, MonitorStatus
    from app.monitors.service import run_monitor

    while not _stop_event.wait(60):
        try:
            db = SessionLocal()
            try:
                now = datetime.now(timezone.utc)
                monitors = db.query(Monitor).filter(Monitor.status == MonitorStatus.active).all()
                for monitor in monitors:
                    if monitor.last_run_at is None:
                        due = True
                    else:
                        last = monitor.last_run_at
                        if last.tzinfo is None:
                            last = last.replace(tzinfo=timezone.utc)
                        elapsed = (now - last).total_seconds()
                        due = elapsed >= monitor.interval_seconds
                    if due:
                        try:
                            run_monitor(db, monitor)
                            logger.info("Monitor %s ran successfully", monitor.name)
                        except Exception as exc:
                            logger.warning("Monitor %s failed: %s", monitor.name, exc)
            finally:
                db.close()
        except Exception as exc:
            logger.warning("Monitor scheduler cycle error: %s", exc)


def start() -> None:
    global _thread
    _stop_event.clear()
    _thread = threading.Thread(target=_run_loop, daemon=True, name="monitor-scheduler")
    _thread.start()
    logger.info("Monitor scheduler started")


def stop() -> None:
    _stop_event.set()
