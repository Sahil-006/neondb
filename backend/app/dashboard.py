from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, or_, select

from app.allocation import current_month
from app.database import SessionLocal
from app.models import (Lead, LeadAssignment, Provider, ProviderService,
                        ProviderUsage, Service)

router = APIRouter(prefix="/api/providers", tags=["dashboard"])


@router.get("")
def list_providers():
    with SessionLocal() as db:
        used = dict(db.execute(
            select(ProviderUsage.provider_id, ProviderUsage.used)
            .where(ProviderUsage.month == current_month())
        ).all())
        totals = dict(db.execute(
            select(LeadAssignment.provider_id, func.count())
            .group_by(LeadAssignment.provider_id)
        ).all())
        services: dict[int, list[str]] = {}
        for pid, name in db.execute(
            select(ProviderService.provider_id, Service.name)
            .join(Service, Service.id == ProviderService.service_id)
            .order_by(Service.id)
        ):
            services.setdefault(pid, []).append(name)

        return [
            {
                "id": p.id,
                "name": p.name,
                "is_active": p.is_active,
                "services": services.get(p.id, []),
                "monthly_quota": p.monthly_quota,
                "remaining_quota": p.monthly_quota - used.get(p.id, 0),
                "total_leads": totals.get(p.id, 0),
            }
            for p in db.scalars(select(Provider).order_by(Provider.id))
        ]


@router.get("/stamp")
def stamp():
    """Cheap check: changes when leads are assigned or a quota is reset."""
    with SessionLocal() as db:
        assigned = db.scalar(select(func.count()).select_from(LeadAssignment))
        used = db.scalar(select(func.coalesce(func.sum(ProviderUsage.used), 0))
                         .where(ProviderUsage.month == current_month()))
    return {"stamp": f"{assigned}-{used}"}


@router.get("/{provider_id}/leads")
def provider_leads(
    provider_id: int,
    search: str = "",
    service_id: int | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(5, ge=1, le=50),
):
    with SessionLocal() as db:
        if db.get(Provider, provider_id) is None:
            raise HTTPException(404, "Provider not found")

        query = (
            select(Lead, LeadAssignment.assigned_at, Service.name)
            .join(LeadAssignment, LeadAssignment.lead_id == Lead.id)
            .join(Service, Service.id == Lead.service_id)
            .where(LeadAssignment.provider_id == provider_id)
        )
        if service_id:
            query = query.where(Lead.service_id == service_id)
        if search.strip():
            term = search.strip()
            query = query.where(or_(*(
                column.icontains(term, autoescape=True)
                for column in (Lead.name, Lead.mobile, Lead.city, Lead.description)
            )))

        total = db.scalar(select(func.count()).select_from(query.subquery()))
        rows = db.execute(
            query.order_by(LeadAssignment.assigned_at.desc(), Lead.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": lead.id,
                    "name": lead.name,
                    "mobile": lead.mobile,
                    "city": lead.city,
                    "service": service,
                    "description": lead.description,
                    "received_at": received_at,
                }
                for lead, received_at, service in rows
            ],
        }
