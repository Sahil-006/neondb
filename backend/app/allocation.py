from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (Lead, LeadAssignment, Provider, ProviderService,
                        ProviderUsage, RotationState)

IST = timezone(timedelta(hours=5, minutes=30))
PROVIDERS_PER_LEAD = 3


def current_month() -> date:
    return datetime.now(IST).date().replace(day=1)


def allocate(db: Session, lead: Lead) -> None:
    """Assign a lead to 3 providers, or mark it pending. Caller owns the transaction."""
    # Lock all providers in a fixed order, so allocations run one at a time.
    providers = {
        p.id: p
        for p in db.scalars(select(Provider).order_by(Provider.id).with_for_update())
    }

    # Re-read after locking: a retry may have already assigned this lead.
    db.refresh(lead)
    if lead.status == "assigned":
        return

    month = current_month()
    usage = {
        u.provider_id: u
        for u in db.scalars(select(ProviderUsage).where(ProviderUsage.month == month))
    }

    def eligible(pid: int) -> bool:
        p = providers[pid]
        used = usage[pid].used if pid in usage else 0
        return p.is_active and used < p.monthly_quota

    links = db.scalars(
        select(ProviderService)
        .where(ProviderService.service_id == lead.service_id)
        .order_by(ProviderService.provider_id)
    ).all()
    mandatory = [link.provider_id for link in links if link.is_mandatory]
    pool = [link.provider_id for link in links if not link.is_mandatory]

    blocked = [pid for pid in mandatory if not eligible(pid)]
    if blocked:
        names = ", ".join(providers[pid].name for pid in blocked)
        lead.pending_reason = f"Mandatory provider inactive or out of quota: {names}"
        return

    # next_position holds the ID of the last provider picked by rotation.
    state = db.get(RotationState, lead.service_id, with_for_update=True)
    last = state.next_position
    ordered = [p for p in pool if p > last] + [p for p in pool if p <= last]
    needed = PROVIDERS_PER_LEAD - len(mandatory)
    rotating = [p for p in ordered if eligible(p)][:needed]
    if len(rotating) < needed:
        lead.pending_reason = "Not enough eligible providers for the rotating spots"
        return

    for pid in mandatory + rotating:
        if pid not in usage:
            usage[pid] = ProviderUsage(provider_id=pid, month=month, used=0)
            db.add(usage[pid])
        usage[pid].used += 1
        db.add(LeadAssignment(lead_id=lead.id, provider_id=pid))

    state.next_position = rotating[-1]
    lead.status = "assigned"
    lead.pending_reason = None