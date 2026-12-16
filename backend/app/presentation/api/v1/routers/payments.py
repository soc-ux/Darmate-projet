import html

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse

from app.application.dto.dto import Actor
from app.application.use_cases import payments as uc
from app.domain.entities.enums import PaymentStatus
from app.presentation import mappers
from app.presentation.dependencies.security import get_current_actor, provide, require_seeker
from app.presentation.schemas import payments as s

router = APIRouter(prefix="/payments", tags=["Paiements & Tickets"])


@router.get("/preview/{rental_request_id}", response_model=s.PaymentPreviewOut)
def preview(
    rental_request_id: int,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.PreviewRentalPayment = Depends(provide(uc.PreviewRentalPayment)),
):
    p = usecase.execute(actor, rental_request_id)
    return s.PaymentPreviewOut(**p.__dict__)


@router.post("/init", response_model=s.PaymentInitOut, status_code=201, dependencies=[Depends(require_seeker)])
def init_payment(
    body: s.PaymentInitIn,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.InitiateRentalPayment = Depends(provide(uc.InitiateRentalPayment)),
):
    res = usecase.execute(actor, body.rental_request_id, body.accepted_payment_methods)
    return s.PaymentInitOut(
        payment=mappers.payment_out(res.view),
        pay_url=res.pay_url,
        payment_ref=res.payment_ref,
        is_sandbox_simulation=res.is_sandbox_simulation,
    )


@router.post("/verify", response_model=s.PaymentOut)
def verify_payment(
    body: s.PaymentVerifyIn,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.VerifyAndConfirmPayment = Depends(provide(uc.VerifyAndConfirmPayment)),
):
    return mappers.payment_out(usecase.execute(actor, body.payment_ref, failed_hint=body.failed))


@router.get("/konnect/webhook", response_model=s.PaymentOut)
def konnect_webhook(
    payment_ref: str = Query(..., min_length=3, max_length=120),
    usecase: uc.VerifyAndConfirmPayment = Depends(provide(uc.VerifyAndConfirmPayment)),
):
    """Webhook appelé par Konnect (GET ?payment_ref=...). Vérifié serveur-à-serveur auprès de Konnect."""
    return mappers.payment_out(usecase.execute_webhook(payment_ref))


@router.post("/sandbox/simulate", status_code=204, dependencies=[Depends(require_seeker)])
def simulate_sandbox(
    body: s.PaymentSimulateIn,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.SimulateSandboxPayment = Depends(provide(uc.SimulateSandboxPayment)),
):
    usecase.execute(actor, body.payment_ref, body.action, body.payment_method)


@router.get("", response_model=list[s.PaymentOut])
def list_payments(
    status: PaymentStatus | None = None,
    scope: str = Query("mine", pattern="^(mine|owner)$"),
    actor: Actor = Depends(get_current_actor),
    usecase: uc.ListPayments = Depends(provide(uc.ListPayments)),
):
    return [mappers.payment_out(v) for v in usecase.execute(actor, status=status, scope=scope)]


@router.get("/{payment_id}", response_model=s.PaymentOut)
def get_payment(
    payment_id: int,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.GetPayment = Depends(provide(uc.GetPayment)),
):
    return mappers.payment_out(usecase.execute(actor, payment_id))


@router.get("/{payment_id}/ticket", response_model=s.PaymentTicketOut)
def get_ticket(
    payment_id: int,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.GetPaymentTicket = Depends(provide(uc.GetPaymentTicket)),
):
    return mappers.ticket_out(usecase.execute(actor, payment_id))


@router.get("/{payment_id}/ticket/html", response_class=HTMLResponse)
def download_ticket_html(
    payment_id: int,
    actor: Actor = Depends(get_current_actor),
    usecase: uc.GetPaymentTicket = Depends(provide(uc.GetPaymentTicket)),
):
    v = usecase.execute(actor, payment_id)
    t = mappers.ticket_out(v)
    e = html.escape
    paid_str = t.paid_at.strftime("%d/%m/%Y à %H:%M UTC") if t.paid_at else "—"
    commission_row = ""
    if actor.is_admin or actor.id == v.payment.owner_id:
        commission_row = f"""
        <tr><td>Commission plateforme DarMate (5 %)</td><td style="text-align:right;color:#be123c">-{t.platform_commission:.2f} {e(t.currency)}</td></tr>
        <tr><td><strong>Net propriétaire reversé</strong></td><td style="text-align:right"><strong>{t.owner_net_amount:.2f} {e(t.currency)}</strong></td></tr>
        """
    doc = f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <title>Ticket {e(t.ticket_number)} - DarMate</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background:#f3f6fb; color:#0f172a; margin:0; padding:24px; }}
    .ticket {{ max-width:680px; margin:0 auto; background:#fff; border:1px solid #e2e8f0; border-radius:16px; padding:28px; }}
    .head {{ display:flex; justify-content:space-between; align-items:flex-start; border-bottom:2px dashed #cbd5e1; padding-bottom:16px; margin-bottom:20px; }}
    .badge {{ background:#0f766e; color:#fff; padding:4px 12px; border-radius:999px; font-size:12px; font-weight:700; }}
    h1 {{ margin:0; font-family:Georgia, serif; font-size:24px; color:#0f766e; }}
    table {{ width:100%; border-collapse:collapse; margin-top:14px; }}
    td {{ padding:8px 0; border-bottom:1px solid #f1f5f9; font-size:14px; }}
    .total td {{ border-top:2px solid #0f172a; border-bottom:0; font-size:16px; font-weight:700; padding-top:12px; }}
    .meta {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; background:#f8fafc; padding:14px; border-radius:10px; font-size:13px; }}
  </style>
</head>
<body>
  <article class="ticket">
    <div class="head">
      <div>
        <h1>DarMate — Ticket de paiement</h1>
        <p style="margin:4px 0 0;color:#64748b">Confirmation de location • {e(t.provider)}</p>
      </div>
      <span class="badge">PAYÉ • {e(t.ticket_number)}</span>
    </div>
    <div class="meta">
      <div><strong>Ticket N° :</strong> {e(t.ticket_number)}<br/><strong>Code vérif. :</strong> {e(t.ticket_code)}</div>
      <div><strong>Date :</strong> {e(paid_str)}<br/><strong>Réf. Konnect :</strong> {e(t.konnect_payment_ref or '—')}</div>
      <div><strong>Logement :</strong> {e(t.property_title)}<br/><strong>Ville :</strong> {e(t.property_city)}</div>
      <div><strong>Locataire :</strong> {e(t.applicant_label)}<br/><strong>Propriétaire :</strong> {e(t.owner_name)}</div>
    </div>
    <table>
      <tr><td>Loyer (1er mois)</td><td style="text-align:right">{t.rent_amount:.2f} {e(t.currency)}</td></tr>
      <tr><td>Frais supplémentaires locataire</td><td style="text-align:right;color:#0f766e">0.00 {e(t.currency)}</td></tr>
      <tr class="total"><td>Total payé par le locataire</td><td style="text-align:right">{t.total_amount:.2f} {e(t.currency)}</td></tr>
      {commission_row}
    </table>
  </article>
</body>
</html>"""
    return HTMLResponse(
        content=doc,
        headers={"Content-Disposition": f'inline; filename="ticket-{t.ticket_number}.html"'},
    )
