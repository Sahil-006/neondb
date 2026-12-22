import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.allocation import allocate
from app.database import SessionLocal
from app.models import Lead, LeadAssignment

log = logging.getLogger("uvicorn.error")


def create_enquiry(data: dict) -> dict:
    try:
        # One transaction: commits on success, rolls back on any error.
        with SessionLocal.begin() as db:
            lead = Lead(**data)
            db.add(lead)
            db.flush()  # the duplicate check happens here
            allocate(db, lead)
            result = {"id": lead.id, "status": lead.status,
                      "pending_reason": lead.pending_reason}
    except IntegrityError as e:
        if e.orig.diag.constraint_name == "uq_lead_mobile_service":
            raise HTTPException(409, "This number has already enquired about this service")
        raise
    return result


def send_email(provider_id: int, lead_id: int, fail: bool) -> None:
    """Simulated email: swap in a real provider here."""
    if fail:
        raise RuntimeError("Simulated email failure")
    log.info("Email sent to provider %s for lead %s", provider_id, lead_id)


def send_notifications(lead_id: int, fail: bool = False) -> dict:
    """Send what is still unsent. Never creates or removes assignments."""
    counts = {"sent": 0, "failed": 0}
    # Runs after the lead is committed, so a failure here cannot lose it.
    with SessionLocal.begin() as db:
        rows = db.scalars(
            select(LeadAssignment)
            .where(LeadAssignment.lead_id == lead_id,
                   LeadAssignment.notification_status != "sent")
            .with_for_update(skip_locked=True)  # no double send on parallel retries
        ).all()
        for row in rows:
            row.notification_attempts += 1
            try:
                send_email(row.provider_id, lead_id, fail)
                row.notification_status = "sent"
                row.notification_error = None
                counts["sent"] += 1
            except Exception as error:
                row.notification_status = "failed"
                row.notification_error = str(error)
                counts["failed"] += 1
    return counts