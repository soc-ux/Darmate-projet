from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.entities.enums import PaymentStatus, RentalStatus, ReviewTarget, VisitStatus
from app.infrastructure.database.base import PK, Base, created, pk


class RentalRequestModel(Base):
    __tablename__ = "rental_request"
    __table_args__ = (
        CheckConstraint("(applicant_user_id IS NOT NULL) <> (group_id IS NOT NULL)", name="ck_rental_single_applicant"),
    )
    id: Mapped[int] = pk()
    property_id: Mapped[int] = mapped_column(PK, ForeignKey("property.id", ondelete="RESTRICT"), index=True)
    created_by_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="RESTRICT"))
    applicant_user_id: Mapped[int | None] = mapped_column(PK, ForeignKey("user.id", ondelete="RESTRICT"), index=True)
    group_id: Mapped[int | None] = mapped_column(PK, ForeignKey("roommate_group.id", ondelete="RESTRICT"), index=True)
    message: Mapped[str | None] = mapped_column(Text)
    desired_move_in: Mapped[date | None] = mapped_column(Date)
    status: Mapped[RentalStatus] = mapped_column(Enum(RentalStatus, native_enum=False, length=20), default=RentalStatus.PENDING)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class VisitModel(Base):
    __tablename__ = "visit"
    id: Mapped[int] = pk()
    property_id: Mapped[int] = mapped_column(PK, ForeignKey("property.id", ondelete="CASCADE"), index=True)
    requester_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="CASCADE"), index=True)
    rental_request_id: Mapped[int | None] = mapped_column(PK, ForeignKey("rental_request.id", ondelete="SET NULL"))
    status: Mapped[VisitStatus] = mapped_column(Enum(VisitStatus, native_enum=False, length=20), default=VisitStatus.PROPOSED)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class VisitSlotModel(Base):
    __tablename__ = "visit_slot"
    id: Mapped[int] = pk()
    visit_id: Mapped[int] = mapped_column(PK, ForeignKey("visit.id", ondelete="CASCADE"), index=True)
    proposed_by_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="CASCADE"))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False)


class ReviewModel(Base):
    __tablename__ = "review"
    __table_args__ = (
        UniqueConstraint("rental_request_id", "reviewer_id", "target_type", "reviewee_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
    )
    id: Mapped[int] = pk()
    rental_request_id: Mapped[int] = mapped_column(PK, ForeignKey("rental_request.id", ondelete="CASCADE"))
    reviewer_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="CASCADE"))
    reviewee_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="CASCADE"), index=True)
    property_id: Mapped[int] = mapped_column(PK, ForeignKey("property.id", ondelete="CASCADE"), index=True)
    target_type: Mapped[ReviewTarget] = mapped_column(Enum(ReviewTarget, native_enum=False, length=20))
    rating: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created()


class PaymentModel(Base):
    __tablename__ = "payment"
    id: Mapped[int] = pk()
    rental_request_id: Mapped[int] = mapped_column(PK, ForeignKey("rental_request.id", ondelete="RESTRICT"), index=True)
    property_id: Mapped[int] = mapped_column(PK, ForeignKey("property.id", ondelete="RESTRICT"), index=True)
    payer_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="RESTRICT"), index=True)
    owner_id: Mapped[int] = mapped_column(PK, ForeignKey("user.id", ondelete="RESTRICT"), index=True)
    provider: Mapped[str] = mapped_column(String(30), default="KONNECT")
    konnect_payment_ref: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    pay_url: Mapped[str | None] = mapped_column(String(500))
    order_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    currency: Mapped[str] = mapped_column(String(10), default="TND")
    rent_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    tenant_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    commission_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.0500"))
    platform_commission: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    owner_net_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[PaymentStatus] = mapped_column(Enum(PaymentStatus, native_enum=False, length=20), default=PaymentStatus.PENDING, index=True)
    payment_method: Mapped[str | None] = mapped_column(String(40))
    ticket_number: Mapped[str | None] = mapped_column(String(50), unique=True)
    ticket_code: Mapped[str | None] = mapped_column(String(32))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = created()
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())
