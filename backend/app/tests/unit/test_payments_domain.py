from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from app.application.interfaces.services import KonnectInitRequest
from app.core.exceptions import ValidationFailedError
from app.domain.services.payment_rules import (
    calculate_rental_payment_breakdown,
    generate_ticket_identifiers,
)
from app.infrastructure.external_services.konnect import KonnectPaymentGateway


def test_payment_breakdown_zero_tenant_fee_and_5_percent_owner_commission():
    b = calculate_rental_payment_breakdown(Decimal("800.00"))
    assert b.rent_amount == Decimal("800.00")
    assert b.tenant_fee == Decimal("0.00")
    assert b.total_amount == Decimal("800.00")
    assert b.commission_rate == Decimal("0.0500")
    assert b.platform_commission == Decimal("40.00")
    assert b.owner_net_amount == Decimal("760.00")
    assert b.amount_millimes == 800000
    assert b.platform_commission + b.owner_net_amount == b.rent_amount


def test_payment_breakdown_rounding():
    b = calculate_rental_payment_breakdown(Decimal("655.50"))
    assert b.tenant_fee == Decimal("0.00")
    assert b.total_amount == Decimal("655.50")
    assert b.platform_commission == Decimal("32.78")
    assert b.owner_net_amount == Decimal("622.72")
    assert b.amount_millimes == 655500


def test_payment_breakdown_rejects_non_positive_rent():
    with pytest.raises(ValidationFailedError):
        calculate_rental_payment_breakdown(Decimal("0"))
    with pytest.raises(ValidationFailedError):
        calculate_rental_payment_breakdown(Decimal("-100"))


def test_ticket_identifier_format():
    dt = datetime(2026, 12, 14, 15, 30, tzinfo=timezone.utc)
    tkt, code = generate_ticket_identifiers(42, dt)
    assert tkt == "DM-20261214-000042"
    assert len(code) == 8


def test_konnect_gateway_http_init_and_verify():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url), request.headers.get("x-api-key")))
        if request.method == "POST":
            return httpx.Response(200, json={
                "payUrl": "https://api.sandbox.konnect.network/admin/pay?payment_ref=KREF123",
                "paymentRef": "KREF123",
            })
        return httpx.Response(200, json={
            "payment": {
                "id": "KREF123",
                "status": "completed",
                "amount": 650000,
                "reachedAmount": 650000,
                "orderId": "DM-1-ABCD",
                "transactions": [{"status": "success", "paymentMethod": "bank_card"}],
            }
        })

    client = httpx.Client(transport=httpx.MockTransport(handler))
    gw = KonnectPaymentGateway(
        api_key="test-key",
        wallet_id="wallet-1",
        base_url="https://api.sandbox.konnect.network/api/v2",
        http_client=client,
    )
    assert not gw.is_simulation_mode

    init_res = gw.init_payment(
        KonnectInitRequest(
            order_id="DM-1-ABCD",
            rental_request_id=1,
            amount_millimes=650000,
            description="Test",
            first_name="Amal",
            last_name="Ben",
            email="amal@test.tn",
            phone="22111222",
            success_url="http://localhost:4200/payments/callback",
            fail_url="http://localhost:4200/payments/callback",
        )
    )
    assert init_res.payment_ref == "KREF123"
    assert not init_res.is_sandbox_simulation

    details = gw.get_payment_details("KREF123")
    assert details.status == "completed"
    assert details.reached_amount_millimes == 650000
    assert details.payment_method == "bank_card"
    assert calls[0][2] == "test-key"


def test_konnect_sandbox_mock_works_in_production_when_allowed(monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "environment", "production")
    gw = KonnectPaymentGateway(api_key="", wallet_id="", allow_mock=True)
    res = gw.init_payment(
        KonnectInitRequest(
            order_id="DM-1-PROD",
            rental_request_id=1,
            amount_millimes=500000,
            description="Test",
            first_name="Amal",
            last_name="Ben",
            email="amal@test.tn",
            phone=None,
            success_url="http://alb/payments/callback",
            fail_url="http://alb/payments/callback",
        )
    )
    assert res.is_sandbox_simulation
    assert res.payment_ref.startswith("SIM-")
    gw.simulate_payment(res.payment_ref, "complete", "bank_card")
    assert gw.get_payment_details(res.payment_ref).status == "completed"

    gw_blocked = KonnectPaymentGateway(api_key="", wallet_id="", allow_mock=False)
    with pytest.raises(ValidationFailedError):
        gw_blocked.get_payment_details(res.payment_ref)
