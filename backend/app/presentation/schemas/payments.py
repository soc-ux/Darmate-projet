from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.entities.enums import PaymentStatus


class PaymentPreviewOut(BaseModel):
    rental_request_id: int
    property_id: int
    property_title: str
    property_city: str
    rent_amount: Decimal
    tenant_fee: Decimal
    total_amount: Decimal
    commission_rate: Decimal
    platform_commission: Decimal
    owner_net_amount: Decimal
    currency: str = "TND"
    konnect_simulation_mode: bool = False


class PaymentInitIn(BaseModel):
    rental_request_id: int
    accepted_payment_methods: list[str] | None = None


class PaymentOut(BaseModel):
    id: int
    rental_request_id: int
    property_id: int
    property_title: str
    property_city: str
    property_address: str | None = None
    payer_id: int
    payer_name: str
    payer_email: str = ""
    owner_id: int
    owner_name: str
    owner_email: str = ""
    applicant_label: str
    is_group: bool = False
    provider: str
    konnect_payment_ref: str | None = None
    pay_url: str | None = None
    order_id: str
    currency: str
    rent_amount: Decimal
    tenant_fee: Decimal
    total_amount: Decimal
    commission_rate: Decimal
    platform_commission: Decimal
    owner_net_amount: Decimal
    status: PaymentStatus
    payment_method: str | None = None
    ticket_number: str | None = None
    ticket_code: str | None = None
    paid_at: datetime | None = None
    created_at: datetime | None = None


class PaymentInitOut(BaseModel):
    payment: PaymentOut
    pay_url: str
    payment_ref: str
    is_sandbox_simulation: bool = False


class PaymentVerifyIn(BaseModel):
    payment_ref: str = Field(min_length=3, max_length=120)
    failed: bool = False


class PaymentSimulateIn(BaseModel):
    payment_ref: str = Field(min_length=3, max_length=120)
    action: Literal["complete", "fail"]
    payment_method: str = Field(default="bank_card", max_length=40)


class PaymentTicketOut(BaseModel):
    ticket_number: str
    ticket_code: str
    payment_id: int
    rental_request_id: int
    order_id: str
    konnect_payment_ref: str | None = None
    provider: str
    payment_method: str | None = None
    status: PaymentStatus
    paid_at: datetime | None = None
    currency: str
    rent_amount: Decimal
    tenant_fee: Decimal
    total_amount: Decimal
    commission_rate: Decimal
    platform_commission: Decimal
    owner_net_amount: Decimal
    property_id: int
    property_title: str
    property_city: str
    property_address: str | None = None
    tenant_name: str
    tenant_email: str
    owner_name: str
    owner_email: str
    applicant_label: str
    is_group: bool = False
