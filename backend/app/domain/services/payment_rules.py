"""Règles métier de paiement, commission plateforme et génération de ticket."""
import secrets
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from app.core.exceptions import ValidationFailedError

DEFAULT_COMMISSION_RATE = Decimal("0.05")


@dataclass(frozen=True)
class PaymentBreakdown:
    """Détail financier d'un paiement de confirmation de location (1er mois de loyer)."""

    rent_amount: Decimal
    tenant_fee: Decimal
    total_amount: Decimal
    commission_rate: Decimal
    platform_commission: Decimal
    owner_net_amount: Decimal
    amount_millimes: int


def calculate_rental_payment_breakdown(
    monthly_rent: Decimal,
    commission_rate: Decimal = DEFAULT_COMMISSION_RATE,
) -> PaymentBreakdown:
    """Calcule le montant payé par le locataire (0 frais) et la commission propriétaire (5 %)."""
    if monthly_rent <= Decimal("0"):
        raise ValidationFailedError("Le montant du loyer doit être strictement positif.")
    if commission_rate < Decimal("0") or commission_rate >= Decimal("1"):
        raise ValidationFailedError("Le taux de commission doit être compris entre 0 et 1.")

    rent = monthly_rent.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    tenant_fee = Decimal("0.00")
    total_amount = rent
    platform_commission = (rent * commission_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    owner_net_amount = (rent - platform_commission).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount_millimes = int((total_amount * Decimal("1000")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    return PaymentBreakdown(
        rent_amount=rent,
        tenant_fee=tenant_fee,
        total_amount=total_amount,
        commission_rate=commission_rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP),
        platform_commission=platform_commission,
        owner_net_amount=owner_net_amount,
        amount_millimes=amount_millimes,
    )


def generate_ticket_identifiers(payment_id: int, paid_at: datetime) -> tuple[str, str]:
    """Génère un numéro de ticket unique et un code de vérification."""
    ticket_number = f"DM-{paid_at.strftime('%Y%m%d')}-{payment_id:06d}"
    ticket_code = secrets.token_hex(4).upper()
    return ticket_number, ticket_code
