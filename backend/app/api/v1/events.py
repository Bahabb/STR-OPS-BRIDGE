from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.events import CanonicalEventIn, EventIngestionOut
from app.services.event_ingestion import PropertyNotFoundError, ingest_event

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.post("", response_model=EventIngestionOut, status_code=status.HTTP_200_OK)
async def post_event(
    event: CanonicalEventIn,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventIngestionOut:
    """Ingest a canonical webhook event with strict tenant isolation and idempotency."""
    try:
        return await ingest_event(db, event)
    except PropertyNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
