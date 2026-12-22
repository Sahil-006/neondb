from datetime import date, datetime
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

class Base(DeclarativeBase):
    pass

def now_column():
    return mapped_column(DateTime(timezone=True), server_default=func.now())

class Service(Base):
    __tablename__ = "services"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(unique=True)

class Provider(Base):
    __tablename__ = "providers"
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(unique=True)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    monthly_quota: Mapped[int] = mapped_column(server_default=text("10"))

class ProviderService(Base):
    __tablename__ = "provider_services"
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), primary_key=True)
    is_mandatory: Mapped[bool]

class ProviderUsage(Base):
    __tablename__ = "provider_usage"
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    month: Mapped[date] = mapped_column(primary_key=True)
    used: Mapped[int] = mapped_column(server_default=text("0"))
    __table_args__ = (CheckConstraint("used BETWEEN 0 AND 10", name="ck_usage_quota"),)

class RotationState(Base):
    __tablename__ = "rotation_state"
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"), primary_key=True)
    next_position: Mapped[int] = mapped_column(server_default=text("0"))

class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    mobile: Mapped[str]
    city: Mapped[str]
    service_id: Mapped[int] = mapped_column(ForeignKey("services.id"))
    description: Mapped[str]
    status: Mapped[str] = mapped_column(server_default="pending")
    pending_reason: Mapped[str | None]
    created_at: Mapped[datetime] = now_column()
    __table_args__ = (
        UniqueConstraint("mobile", "service_id", name="uq_lead_mobile_service"),
        CheckConstraint("status IN ('pending','assigned')", name="ck_lead_status"),
    )

class LeadAssignment(Base):
    __tablename__ = "lead_assignments"
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"), primary_key=True)
    assigned_at: Mapped[datetime] = now_column()
    notification_status: Mapped[str] = mapped_column(server_default="pending")
    notification_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    notification_error: Mapped[str | None]

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey("providers.id"))
    status: Mapped[str] = mapped_column(server_default="pending")
    created_at: Mapped[datetime] = now_column()

class PaymentEvent(Base):
    __tablename__ = "payment_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(unique=True)
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"))
    event_type: Mapped[str]
    received_at: Mapped[datetime] = now_column()