import hashlib
import hmac
import json
import os
import uuid
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.allocation import current_month
from app.database import SessionLocal
from app.models import Payment, PaymentEvent, Provider, ProviderUsage

router = APIRouter(prefix="/api", tags=["payments"])

WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"].encode()
ADMIN_KEY = os.environ["ADMIN_KEY"].encode()


class SubscribeRequest(BaseModel):
    provider_id: int


class WebhookEvent(BaseModel):
    event_id: str
    payment_id: int
    type: Literal["payment.success", "payment.failed"]


class Simulation(BaseModel):
    payment_id: int
    scenario: Literal["success", "failed", "duplicate", "invalid_signature"]


def sign(raw: bytes) -> str:
    return hmac.new(WEBHOOK_SECRET, raw, hashlib.sha256).hexdigest()


def process_event(raw: bytes, signature: str) -> dict:
    # Verify the signature before trusting anything in the body.
    if not hmac.compare_digest(sign(raw).encode(), signature.encode()):
        raise HTTPException(401, "Invalid signature")
    try:
        event = WebhookEvent.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "Invalid event body")

    try:
        with SessionLocal.begin() as db:
            # Locking the payment makes repeated calls for it run one at a time.
            payment = db.get(Payment, event.payment_id, with_for_update=True)
            if payment is None:
                raise HTTPException(404, "Payment not found")
            seen = db.scalar(select(PaymentEvent.id)
                             .where(PaymentEvent.event_id == event.event_id))
            if seen:
                return {"result": "duplicate_ignored", "status": payment.status}

            db.add(PaymentEvent(event_id=event.event_id, payment_id=payment.id,
                                event_type=event.type))

            # A paid payment can never reset the quota or be changed again.
            if payment.status == "success":
                return {"result": "already_paid_ignored", "status": "success"}

            if event.type == "payment.failed":
                payment.status = "failed"
                return {"result": "recorded", "status": "failed"}

            # Same lock as allocation, so no lead is counted during the reset.
            db.get(Provider, payment.provider_id, with_for_update=True)
            db.execute(update(ProviderUsage)
                       .where(ProviderUsage.provider_id == payment.provider_id,
                              ProviderUsage.month == current_month())
                       .values(used=0))
            payment.status = "success"
            return {"result": "activated", "status": "success"}
    except IntegrityError:
        raise HTTPException(409, "This event was already recorded")


def require_admin(key: str) -> None:
    if not hmac.compare_digest(key.encode(), ADMIN_KEY):
        raise HTTPException(403, "Admin key required")


@router.post("/subscribe", status_code=201)
def subscribe(body: SubscribeRequest):
    with SessionLocal.begin() as db:
        if db.get(Provider, body.provider_id) is None:
            raise HTTPException(404, "Provider not found")
        payment = Payment(provider_id=body.provider_id)
        db.add(payment)
        db.flush()
        result = {"payment_id": payment.id, "status": payment.status}
    return result


@router.post("/webhook/payment-success")
async def webhook(request: Request, x_signature: str = Header("")):
    raw = await request.body()  # sign and verify the exact bytes received
    return await run_in_threadpool(process_event, raw, x_signature)


@router.post("/test/simulate-payment")
def simulate(body: Simulation, x_admin_key: str = Header("")):
    require_admin(x_admin_key)
    event_type = "payment.failed" if body.scenario == "failed" else "payment.success"
    raw = json.dumps({"event_id": str(uuid.uuid4()), "payment_id": body.payment_id,
                      "type": event_type}).encode()

    if body.scenario == "invalid_signature":
        return process_event(raw, "wrong-signature")
    first = process_event(raw, sign(raw))
    if body.scenario == "duplicate":
        return {"first_call": first, "second_call": process_event(raw, sign(raw))}
    return first


@router.get("/payments/{provider_id}")
def payment_history(provider_id: int, x_admin_key: str = Header("")):
    require_admin(x_admin_key)
    with SessionLocal() as db:
        payments = db.scalars(select(Payment)
                              .where(Payment.provider_id == provider_id)
                              .order_by(Payment.id.desc())).all()
        events = db.scalars(select(PaymentEvent)
                            .where(PaymentEvent.payment_id.in_([p.id for p in payments]))
                            .order_by(PaymentEvent.id)).all()
        return {
            "subscription_active": any(p.status == "success" for p in payments),
            "payments": [{"id": p.id, "status": p.status, "created_at": p.created_at}
                         for p in payments],
            "events": [{"event_id": e.event_id, "payment_id": e.payment_id,
                        "type": e.event_type, "received_at": e.received_at}
                       for e in events],
        }