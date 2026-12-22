import secrets
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from app.allocation import allocate
from app.database import SessionLocal
from app.leads import create_enquiry, send_notifications
from app.models import Lead, LeadAssignment
from app.payments import require_admin


def admin_only(x_admin_key: str = Header("")):
    require_admin(x_admin_key)


router = APIRouter(prefix="/api/test", tags=["test tools"],
                   dependencies=[Depends(admin_only)])


class Generate(BaseModel):
    count: Literal[1, 10, 20] = 1
    service_id: Literal[1, 2, 3] | None = None  # empty means mixed
    fail_notifications: bool = False


@router.post("/generate-leads")
def generate_leads(body: Generate):
    def one(i: int) -> dict:
        data = {
            "name": f"Test Customer {i + 1}",
            "mobile": "9" + f"{secrets.randbelow(10**9):09d}",
            "city": "Ahmedabad",
            "service_id": body.service_id or i % 3 + 1,
            "description": "Generated test lead",
        }
        try:
            result = create_enquiry(data)
            send_notifications(result["id"], body.fail_notifications)
            return result
        except HTTPException as error:
            return {"error": error.detail}
        except Exception as error:
            return {"error": str(error)}

    with ThreadPoolExecutor(max_workers=body.count) as pool:
        results = list(pool.map(one, range(body.count)))

    return {
        "assigned": sum(r.get("status") == "assigned" for r in results),
        "pending": sum(r.get("status") == "pending" for r in results),
        "errors": sum("error" in r for r in results),
        "results": results,
    }


@router.get("/pending")
def pending():
    with SessionLocal() as db:
        leads = db.scalars(select(Lead).where(Lead.status == "pending")
                           .order_by(Lead.id)).all()
        unsent = db.scalars(select(LeadAssignment)
                            .where(LeadAssignment.notification_status != "sent")
                            .order_by(LeadAssignment.lead_id)).all()
        return {
            "pending_allocations": [
                {"lead_id": l.id, "service_id": l.service_id, "reason": l.pending_reason}
                for l in leads],
            "unsent_notifications": [
                {"lead_id": a.lead_id, "provider_id": a.provider_id,
                 "status": a.notification_status, "attempts": a.notification_attempts,
                 "error": a.notification_error}
                for a in unsent],
        }


@router.post("/retry-allocations")
def retry_allocations():
    with SessionLocal() as db:
        ids = db.scalars(select(Lead.id).where(Lead.status == "pending")
                         .order_by(Lead.id)).all()
    assigned = 0
    for lead_id in ids:
        with SessionLocal.begin() as db:
            lead = db.get(Lead, lead_id)
            allocate(db, lead)
            done = lead.status == "assigned"
        if done:
            send_notifications(lead_id)
            assigned += 1
    return {"retried": len(ids), "assigned": assigned, "still_pending": len(ids) - assigned}


@router.post("/retry-notifications")
def retry_notifications():
    with SessionLocal() as db:
        ids = db.scalars(select(LeadAssignment.lead_id)
                         .where(LeadAssignment.notification_status != "sent")
                         .distinct()).all()
    total = {"sent": 0, "failed": 0}
    for lead_id in ids:
        for key, value in send_notifications(lead_id).items():
            total[key] += value
    return total