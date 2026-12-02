"""Document ingest Celery task.

Worker DB/S3 access reuses the API's async services via ``asyncio.run``.
Each task invocation gets a fresh event loop; do not call this from an
already-running loop (API request handlers should only enqueue).

Service imports stay inside the task body to avoid circular imports with
``app.services.document`` and keep extract/chunk dependencies out of callers.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Coroutine
from typing import Any, TypeVar

from app.core.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.document import DocumentStatus

logger = logging.getLogger(__name__)

T = TypeVar("T")

# PDF extract + embedding can be slow; soft limit lets us mark failed before kill.
_SOFT_TIME_LIMIT_SECONDS = 900
_HARD_TIME_LIMIT_SECONDS = 960
_MAX_RETRIES = 3


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Run an async coroutine inside a sync Celery worker process."""
    return asyncio.run(coro)


async def _ingest_document(document_id: uuid.UUID) -> None:
    from app.services.chunking import chunk_text
    from app.services.document import claim_document_for_ingest, update_document_status
    from app.services.document_chunk import replace_document_chunks
    from app.services.extraction import extract_content

    async with AsyncSessionLocal() as db:
        claimed = await claim_document_for_ingest(db, document_id)
        if claimed is None:
            logger.info(
                "Skipping ingest for %s (missing or already processing/ready)",
                document_id,
            )
            return

        try:
            text = await extract_content(claimed.storage_key, claimed.mime_type)
            chunks = chunk_text(text)
            await replace_document_chunks(db, document_id, chunks)
            await update_document_status(db, document_id, DocumentStatus.READY)
        except Exception:
            await update_document_status(db, document_id, DocumentStatus.FAILED)
            raise


@celery_app.task(
    bind=True,
    name="app.tasks.ingest.ingest_document",
    queue="ingest",
    acks_late=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=_MAX_RETRIES,
    soft_time_limit=_SOFT_TIME_LIMIT_SECONDS,
    time_limit=_HARD_TIME_LIMIT_SECONDS,
)
def ingest_document(self, document_id: str) -> None:
    run_async(_ingest_document(uuid.UUID(document_id)))


def enqueue_ingest(document_id: uuid.UUID | str) -> None:
    """Enqueue document ingest, decoupling callers from Celery's task API."""
    ingest_document.delay(str(document_id))
