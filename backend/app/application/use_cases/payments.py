"""Use cases de paiement Konnect, génération de ticket et commission plateforme."""
import secrets
from decimal import Decimal

from app.application.dto.dto import Actor, Page, PaymentInitView, PaymentPreview, PaymentView
from app.application.interfaces.services import KonnectInitRequest, KonnectPaymentDetails, PaymentGateway, UnitOfWork
from app.application.use_cases.common import AuditService, NotificationService, UserDirectory
from app.application.use_cases.rentals import RentalAccess
from app.core.clock import utcnow
from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationFailedError
from app.domain.entities import entities as e
from app.domain.entities.enums import NotificationType, PaymentStatus, PropertyStatus, RentalStatus
from app.domain.repositories import ports
from app.domain.services.payment_rules import (
    calculate_rental_payment_breakdown,
    generate_ticket_identifiers,
)


class PaymentViews:
    """Assemble la vue complète d'un paiement (logement, payeur, propriétaire, ticket)."""

    def __init__(
        self,
        props: ports.PropertyRepository,
        cities: ports.CityRepository,
        users: ports.UserRepository,
        requests: ports.RentalRequestRepository,
        groups: ports.GroupRepository,
        directory: UserDirectory,
    ) -> None:
        self.props, self.cities, self.users = props, cities, users
        self.requests, self.groups, self.directory = requests, groups, directory

    def build(self, payments: list[e.Payment]) -> list[PaymentView]:
        if not payments:
            return []
        city_names = {c.id: c.name for c in self.cities.list_all()}
        out: list[PaymentView] = []
        for p in payments:
            prop = self.props.get(p.property_id)
            payer = self.users.get(p.payer_id)
            owner = self.users.get(p.owner_id)
            req = self.requests.get(p.rental_request_id)
            is_group = bool(req and req.group_id)
            if req and req.group_id:
                g = self.groups.get(req.group_id)
                applicant_label = f"Groupe « {g.name} »" if g else "Groupe"
            else:
                applicant_label = self.directory.name_of(p.payer_id)
            out.append(PaymentView(
                payment=p,
                property_title=prop.title if prop else "",
                property_city=city_names.get(prop.city_id, "") if prop else "",
                property_address=prop.address if prop else None,
                payer_name=self.directory.name_of(p.payer_id),
                payer_email=payer.email if payer else "",
                owner_name=self.directory.name_of(p.owner_id),
                owner_email=owner.email if owner else "",
                applicant_label=applicant_label,
                is_group=is_group,
            ))
        return out


class PaymentAccess:
    """Vérifie qu'un utilisateur a le droit d'accéder à un paiement / ticket."""

    def __init__(
        self,
        payments: ports.PaymentRepository,
        requests: ports.RentalRequestRepository,
    ) -> None:
        self.payments, self.requests = payments, requests

    def load(self, actor: Actor, payment_id: int) -> e.Payment:
        p = self.payments.get(payment_id)
        if p is None:
            raise NotFoundError("Paiement introuvable.")
        if actor.is_admin or actor.id in (p.payer_id, p.owner_id):
            return p
        req = self.requests.get(p.rental_request_id)
        if req and actor.id in self.requests.participant_ids(req):
            return p
        raise NotFoundError("Paiement introuvable.")


class PreviewRentalPayment:
    """Calcule le détail financier avant paiement (0 frais locataire, 5 % commission propriétaire)."""

    def __init__(
        self,
        access: RentalAccess,
        cities: ports.CityRepository,
        gateway: PaymentGateway,
    ) -> None:
        self.access, self.cities, self.gateway = access, cities, gateway

    def execute(self, actor: Actor, rental_request_id: int) -> PaymentPreview:
        req, prop, _, _ = self.access.load(actor, rental_request_id)
        city_names = {c.id: c.name for c in self.cities.list_all()}
        breakdown = calculate_rental_payment_breakdown(
            prop.price,
            commission_rate=settings.platform_commission_rate,
        )
        return PaymentPreview(
            rental_request_id=req.id,  # type: ignore[arg-type]
            property_id=prop.id,  # type: ignore[arg-type]
            property_title=prop.title,
            property_city=city_names.get(prop.city_id, ""),
            rent_amount=breakdown.rent_amount,
            tenant_fee=breakdown.tenant_fee,
            total_amount=breakdown.total_amount,
            commission_rate=breakdown.commission_rate,
            platform_commission=breakdown.platform_commission,
            owner_net_amount=breakdown.owner_net_amount,
            currency="TND",
            konnect_simulation_mode=self.gateway.is_simulation_mode,
        )


class InitiateRentalPayment:
    """Initialise une session Konnect pour payer le 1er mois de loyer et confirmer la location."""

    def __init__(
        self,
        access: RentalAccess,
        payments: ports.PaymentRepository,
        users: ports.UserRepository,
        profiles: ports.UserProfileRepository,
        gateway: PaymentGateway,
        views: PaymentViews,
        audit: AuditService,
        uow: UnitOfWork,
    ) -> None:
        self.access, self.payments, self.users, self.profiles = access, payments, users, profiles
        self.gateway, self.views, self.audit, self.uow = gateway, views, audit, uow

    def execute(
        self,
        actor: Actor,
        rental_request_id: int,
        accepted_methods: list[str] | None = None,
    ) -> PaymentInitView:
        req, prop, is_owner, is_participant = self.access.load(actor, rental_request_id)
        if is_owner or not is_participant:
            raise ForbiddenError("Seul le locataire demandeur peut effectuer le paiement.")
        if req.status == RentalStatus.CONFIRMED:
            raise ConflictError("Cette location est déjà confirmée.")
        if req.status != RentalStatus.ACCEPTED:
            raise ConflictError("La demande doit d'abord être acceptée par le propriétaire avant le paiement.")
        if prop.status != PropertyStatus.AVAILABLE:
            raise ConflictError("Ce logement n'est plus disponible.")
        if self.payments.get_paid_for_rental(req.id) is not None:  # type: ignore[arg-type]
            raise ConflictError("Un paiement confirmé existe déjà pour cette location.")

        breakdown = calculate_rental_payment_breakdown(
            prop.price,
            commission_rate=settings.platform_commission_rate,
        )

        payer = self.users.get(actor.id)
        profile = self.profiles.get_by_user(actor.id)
        order_id = f"DM-{req.id}-{secrets.token_hex(4).upper()}"
        callback_url = f"{settings.frontend_url.rstrip('/')}/payments/callback"

        methods = tuple(accepted_methods) if accepted_methods else ("wallet", "bank_card", "e-DINAR")
        init_res = self.gateway.init_payment(
            KonnectInitRequest(
                order_id=order_id,
                rental_request_id=req.id,  # type: ignore[arg-type]
                amount_millimes=breakdown.amount_millimes,
                description=f"Loyer 1er mois - {prop.title} (DarMate #{req.id})",
                first_name=(profile.first_name if profile and profile.first_name else "Locataire"),
                last_name=(profile.last_name if profile and profile.last_name else "DarMate"),
                email=(payer.email if payer else "client@darmate.tn"),
                phone=(profile.phone if profile else None),
                success_url=callback_url,
                fail_url=callback_url,
                webhook_url=settings.konnect_webhook_url.strip() or None,
                accepted_payment_methods=methods,
            )
        )

        # Annule d'éventuelles tentatives PENDING précédentes pour cette même demande
        self.payments.cancel_pending_for_rental(req.id)  # type: ignore[arg-type]

        payment = self.payments.add(
            e.Payment(
                rental_request_id=req.id,  # type: ignore[arg-type]
                property_id=prop.id,  # type: ignore[arg-type]
                payer_id=actor.id,
                owner_id=prop.owner_id,
                provider="KONNECT",
                konnect_payment_ref=init_res.payment_ref,
                pay_url=init_res.pay_url,
                order_id=order_id,
                currency="TND",
                rent_amount=breakdown.rent_amount,
                tenant_fee=breakdown.tenant_fee,
                total_amount=breakdown.total_amount,
                commission_rate=breakdown.commission_rate,
                platform_commission=breakdown.platform_commission,
                owner_net_amount=breakdown.owner_net_amount,
                status=PaymentStatus.PENDING,
            )
        )
        self.audit.log(actor.id, "payment.init", "payment", payment.id, rental_request_id=req.id, order_id=order_id)
        self.uow.commit()

        view = self.views.build([payment])[0]
        return PaymentInitView(
            view=view,
            pay_url=init_res.pay_url,
            payment_ref=init_res.payment_ref,
            is_sandbox_simulation=init_res.is_sandbox_simulation,
        )


class VerifyAndConfirmPayment:
    """Vérifie le statut auprès de Konnect, génère le ticket et confirme la location."""

    def __init__(
        self,
        payments: ports.PaymentRepository,
        requests: ports.RentalRequestRepository,
        props: ports.PropertyRepository,
        gateway: PaymentGateway,
        views: PaymentViews,
        notifications: NotificationService,
        audit: AuditService,
        uow: UnitOfWork,
    ) -> None:
        self.payments, self.requests, self.props = payments, requests, props
        self.gateway, self.views, self.notifications, self.audit, self.uow = (
            gateway, views, notifications, audit, uow
        )

    def _load_by_ref(self, payment_ref: str) -> e.Payment:
        p = self.payments.get_by_ref(payment_ref)
        if p is None:
            raise NotFoundError("Paiement introuvable pour cette référence Konnect.")
        return p

    def _check_access(self, actor: Actor, p: e.Payment) -> None:
        if actor.is_admin or actor.id in (p.payer_id, p.owner_id):
            return
        req = self.requests.get(p.rental_request_id)
        if req and actor.id in self.requests.participant_ids(req):
            return
        raise NotFoundError("Paiement introuvable.")

    def execute(self, actor: Actor, payment_ref: str, failed_hint: bool = False) -> PaymentView:
        p = self._load_by_ref(payment_ref)
        self._check_access(actor, p)
        return self._verify_and_finalize(p, actor_id=actor.id, failed_hint=failed_hint)

    def execute_webhook(self, payment_ref: str) -> PaymentView:
        """Traitement serveur-à-serveur du webhook Konnect (vérifié via GET /payments/{ref})."""
        p = self._load_by_ref(payment_ref)
        return self._verify_and_finalize(p, actor_id=p.payer_id, failed_hint=False)

    def _verify_and_finalize(self, p: e.Payment, actor_id: int, failed_hint: bool) -> PaymentView:
        if p.status == PaymentStatus.PAID:
            return self.views.build([p])[0]
        if p.status == PaymentStatus.CANCELLED:
            raise ConflictError("Cette session de paiement a été remplacée ou annulée.")
        if not p.konnect_payment_ref:
            raise ValidationFailedError("Référence Konnect manquante.")

        details = self.gateway.get_payment_details(p.konnect_payment_ref)
        expected_millimes = int((p.total_amount * Decimal("1000")).quantize(Decimal("1")))

        # Repli partagé via RDS si simulate et verify atteignent des instances EC2 différentes derrière l'ALB
        if (
            p.konnect_payment_ref.startswith("SIM-")
            and details.status == "pending"
            and p.ticket_code in ("__sim_complete__", "__sim_fail__")
        ):
            sim_completed = p.ticket_code == "__sim_complete__"
            details = KonnectPaymentDetails(
                payment_ref=p.konnect_payment_ref,
                status="completed" if sim_completed else "failed",
                amount_millimes=expected_millimes,
                reached_amount_millimes=expected_millimes if sim_completed else 0,
                payment_method=p.payment_method,
                order_id=p.order_id,
            )

        if details.status != "completed":
            if details.status == "failed" or failed_hint:
                p.status = PaymentStatus.FAILED
                p.payment_method = details.payment_method or p.payment_method
                if p.ticket_code and p.ticket_code.startswith("__sim_"):
                    p.ticket_code = None
                self.payments.update(p)
                self.audit.log(actor_id, "payment.failed", "payment", p.id, ref=p.konnect_payment_ref)
                self.uow.commit()
            return self.views.build([p])[0]

        if details.reached_amount_millimes < expected_millimes:
            raise ConflictError("Le montant payé sur Konnect est inférieur au loyer attendu.")

        req = self.requests.get(p.rental_request_id)
        prop = self.props.get(p.property_id)
        if req is None or prop is None:
            raise NotFoundError("Demande de location ou logement introuvable.")

        if req.status != RentalStatus.ACCEPTED or prop.status != PropertyStatus.AVAILABLE:
            raise ConflictError("Ce logement a déjà été loué ou la demande n'est plus active.")

        now = utcnow()
        ticket_number, ticket_code = generate_ticket_identifiers(p.id, now)  # type: ignore[arg-type]

        try:
            p.status = PaymentStatus.PAID
            p.paid_at = now
            p.payment_method = details.payment_method or "konnect"
            p.ticket_number = ticket_number
            p.ticket_code = ticket_code
            self.payments.update(p)

            req.status = RentalStatus.CONFIRMED
            self.requests.update(req)

            prop.status = PropertyStatus.RENTED
            self.props.update(prop)

            self.payments.cancel_pending_for_property(prop.id, except_payment_id=p.id)  # type: ignore[arg-type]

            for other in self.requests.reject_other_pending(prop.id, req.id):  # type: ignore[arg-type]
                for uid in self.requests.participant_ids(other):
                    self.notifications.notify(
                        uid,
                        NotificationType.RENTAL_RESPONSE,
                        "Demande de location refusée",
                        f"« {prop.title} » a été loué.",
                        f"/rental-requests/{other.id}",
                    )

            for uid in self.requests.participant_ids(req):
                self.notifications.notify(
                    uid,
                    NotificationType.PAYMENT,
                    "Paiement confirmé & location validée",
                    f"Paiement de {p.total_amount:.2f} DT validé (ticket {ticket_number}). Votre location de « {prop.title} » est confirmée.",
                    f"/payments/{p.id}/ticket",
                )

            self.notifications.notify(
                prop.owner_id,
                NotificationType.PAYMENT,
                "Location confirmée et payée",
                (
                    f"Le loyer de {p.rent_amount:.2f} DT pour « {prop.title} » a été payé via Konnect. "
                    f"Commission DarMate (5 %) : {p.platform_commission:.2f} DT — Net propriétaire : {p.owner_net_amount:.2f} DT."
                ),
                "/payments",
            )

            self.audit.log(
                actor_id,
                "payment.paid",
                "payment",
                p.id,
                rental_request_id=req.id,
                ticket_number=ticket_number,
                total_amount=str(p.total_amount),
                platform_commission=str(p.platform_commission),
            )
            self.audit.log(actor_id, "rental.confirm", "rental_request", req.id, payment_id=p.id)
            self.uow.commit()
        except Exception:
            self.uow.rollback()
            raise

        return self.views.build([p])[0]


class SimulateSandboxPayment:
    """Permet au simulateur Konnect sandbox de valider ou échouer un paiement."""

    def __init__(
        self,
        payments: ports.PaymentRepository,
        requests: ports.RentalRequestRepository,
        gateway: PaymentGateway,
        uow: UnitOfWork,
    ) -> None:
        self.payments, self.requests, self.gateway, self.uow = payments, requests, gateway, uow

    def execute(self, actor: Actor, payment_ref: str, action: str, payment_method: str = "bank_card") -> None:
        p = self.payments.get_by_ref(payment_ref)
        if p is None:
            raise NotFoundError("Paiement introuvable.")
        req = self.requests.get(p.rental_request_id)
        is_participant = req is not None and actor.id in self.requests.participant_ids(req)
        if not (actor.is_admin or actor.id == p.payer_id or is_participant):
            raise NotFoundError("Paiement introuvable.")
        if p.status != PaymentStatus.PENDING:
            raise ConflictError("Ce paiement n'est plus en attente.")
        self.gateway.simulate_payment(payment_ref, action, payment_method)
        # Persiste l'état simulé en base pour le rendre visible à toutes les instances Backend
        if payment_ref.startswith("SIM-"):
            p.payment_method = payment_method
            p.ticket_code = f"__sim_{action}__"
            self.payments.update(p)
            self.uow.commit()


class ListPayments:
    """Historique des paiements pour locataire, propriétaire ou administrateur."""

    def __init__(self, payments: ports.PaymentRepository, views: PaymentViews) -> None:
        self.payments, self.views = payments, views

    def execute(self, actor: Actor, status: PaymentStatus | None = None, scope: str = "mine") -> list[PaymentView]:
        if scope == "owner":
            rows = self.payments.list_for_owner(actor.id, status)
        else:
            rows = self.payments.list_for_user_history(actor.id, status)
        return self.views.build(rows)

    def list_admin(self, actor: Actor, status: PaymentStatus | None, page: int, size: int, query: str | None = None) -> Page:
        if not actor.is_admin:
            raise ForbiddenError("Réservé aux administrateurs.")
        rows, total = self.payments.list_all(status, page, size, query=query)
        return Page(self.views.build(rows), total, page, size)


class GetPayment:
    def __init__(self, access: PaymentAccess, views: PaymentViews) -> None:
        self.access, self.views = access, views

    def execute(self, actor: Actor, payment_id: int) -> PaymentView:
        return self.views.build([self.access.load(actor, payment_id)])[0]


class GetPaymentTicket:
    def __init__(self, access: PaymentAccess, views: PaymentViews) -> None:
        self.access, self.views = access, views

    def execute(self, actor: Actor, payment_id: int) -> PaymentView:
        p = self.access.load(actor, payment_id)
        if p.status != PaymentStatus.PAID or not p.ticket_number:
            raise ConflictError("Le ticket n'est disponible qu'après validation du paiement.")
        return self.views.build([p])[0]
