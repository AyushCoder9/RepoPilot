"""GitHub webhook receiver.

Contract: verify HMAC signature, record the delivery in the idempotency
ledger, enqueue processing, return 202 immediately. All real work happens
in the worker — this handler must stay fast and side-effect-minimal.
"""

import json

import structlog
from fastapi import APIRouter, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from repopilot_api.deps import DbSession, Queue
from repopilot_core.db import WebhookDelivery
from repopilot_core.db.models import WebhookDeliveryStatus
from repopilot_core.settings import get_settings
from repopilot_github.webhooks import payload_hash, verify_signature

logger = structlog.get_logger()

router = APIRouter(prefix="/webhooks", tags=["webhooks"])

# Events we act on; everything else is acknowledged and skipped.
HANDLED_EVENTS = {
    "installation",
    "installation_repositories",
    "issues",
}


@router.post("/github", status_code=status.HTTP_202_ACCEPTED)
async def github_webhook(
    request: Request,
    db: DbSession,
    queue: Queue,
    x_github_event: str = Header(...),
    x_github_delivery: str = Header(...),
    x_hub_signature_256: str | None = Header(None),
) -> Response:
    body = await request.body()
    secret = get_settings().github_webhook_secret.get_secret_value()
    if not verify_signature(secret, body, x_hub_signature_256):
        raise HTTPException(status_code=401, detail="invalid signature")

    if x_github_event not in HANDLED_EVENTS:
        return Response(status_code=status.HTTP_202_ACCEPTED)

    delivery = WebhookDelivery(
        github_delivery_id=x_github_delivery,
        event_type=x_github_event,
        payload_hash=payload_hash(body),
        payload=json.loads(body),
        status=WebhookDeliveryStatus.RECEIVED,
    )
    db.add(delivery)
    try:
        await db.commit()
    except IntegrityError:
        # Duplicate delivery (GitHub redelivery or retry) — already ledgered.
        await db.rollback()
        existing = await db.scalar(
            select(WebhookDelivery).where(WebhookDelivery.github_delivery_id == x_github_delivery)
        )
        logger.info(
            "webhook.duplicate",
            delivery_id=x_github_delivery,
            status=existing.status if existing else None,
        )
        return Response(status_code=status.HTTP_202_ACCEPTED)

    await queue.enqueue_job("process_webhook", delivery.id)
    delivery.status = WebhookDeliveryStatus.ENQUEUED
    await db.commit()
    logger.info("webhook.enqueued", delivery_id=x_github_delivery, event_type=x_github_event)
    return Response(status_code=status.HTTP_202_ACCEPTED)
