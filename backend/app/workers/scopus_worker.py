"""
ANVESHAN Scheduled Weekly Scopus Synchronization Worker.

Follows VYASAᴺ background worker conventions and executes `run_due_weekly_syncs`
without making Scopus requests on researcher login or page load.
"""
import logging
import threading
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.modules.anveshan.services.scopus_client import ElsevierScopusClient
from app.modules.anveshan.services.scopus_service import AnveshanScopusService

logger = logging.getLogger("vyasa.anveshan.scopus.worker")


class ScopusWeeklySyncWorker:
    """Periodic worker for due weekly Scopus profile & publication refreshes."""

    def __init__(
        self,
        db_factory: Optional[Callable[[], Session]] = None,
        client_factory: Optional[Callable[[], ElsevierScopusClient]] = None,
        poll_interval_seconds: Optional[float] = None,
    ):
        self.db_factory = db_factory or SessionLocal
        self.client_factory = client_factory or ElsevierScopusClient
        self.poll_interval = (
            poll_interval_seconds
            if poll_interval_seconds is not None
            else float(settings.SCOPUS_SYNC_POLL_INTERVAL_SECONDS)
        )
        self._stop_event = threading.Event()

    def run_once(self) -> Dict[str, Any]:
        if not settings.SCOPUS_SYNC_ENABLED:
            return {"status": "DISABLED", "processed": 0}
        client = self.client_factory()
        if not client.is_configured:
            return {"status": "SKIPPED", "reason": "ELSEVIER_API_KEY not configured", "processed": 0}
        with self.db_factory() as db:
            return AnveshanScopusService.run_due_weekly_syncs(db, client=client)

    def stop(self) -> None:
        self._stop_event.set()
