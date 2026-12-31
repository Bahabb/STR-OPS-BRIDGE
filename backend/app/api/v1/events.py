from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_db
from app.schemas.events import CanonicalEventIn, EventIngestionOut, WebhookEventOut
from app.services.event_ingestion import PropertyNotFoundError, ingest_event, list_events
from app.services.reconciler import ReservationNotFoundError

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("", response_model=list[WebhookEventOut], status_code=status.HTTP_200_OK)
async def get_events(
    tenant_id: Annotated[str, Query(min_length=1, max_length=64)],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[WebhookEventOut]:
    """List audited webhook events scoped strictly to tenant_id, newest-first."""
    events = await list_events(db, tenant_id=tenant_id, limit=limit)
    return [WebhookEventOut.model_validate(event) for event in events]


@router.post("", response_model=EventIngestionOut, status_code=status.HTTP_200_OK)
async def post_event(
    event: CanonicalEventIn,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EventIngestionOut:
    """Ingest a canonical webhook event with strict tenant isolation and idempotency."""
    try:
        return await ingest_event(db, event)
    except (PropertyNotFoundError, ReservationNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
