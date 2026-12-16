"""Intégration avec la passerelle de paiement Konnect (API v2) + simulateur sandbox local."""
import logging
import secrets
from threading import Lock

import httpx

from app.application.interfaces import services as ports
from app.core.config import settings
from app.core.exceptions import AppError, ConflictError, ValidationFailedError

logger = logging.getLogger("darmate.konnect")


class PaymentGatewayError(AppError):
    status_code = 502


class KonnectPaymentGateway(ports.PaymentGateway):
    """Client Konnect API v2 (https://api.sandbox.konnect.network/api/v2 ou production).

    Si KONNECT_API_KEY / KONNECT_WALLET_ID ne sont pas renseignés en développement
    et KONNECT_ALLOW_MOCK=true, bascule proprement sur un simulateur sandbox local
    pour permettre le test bout-en-bout du flux de paiement, ticket et commission.
    """

    def __init__(
        self,
        api_key: str | None = None,
        wallet_id: str | None = None,
        base_url: str | None = None,
        allow_mock: bool | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else settings.konnect_api_key).strip()
        self.wallet_id = (wallet_id if wallet_id is not None else settings.konnect_wallet_id).strip()
        self.base_url = (base_url or settings.konnect_base_url).rstrip("/")
        self.allow_mock = settings.konnect_allow_mock if allow_mock is None else allow_mock
        self._client = http_client
        self._mock_lock = Lock()
        self._mock_payments: dict[str, dict] = {}

    @property
    def is_simulation_mode(self) -> bool:
        return not (self.api_key and self.wallet_id)

    def _ensure_configured(self) -> None:
        if self.is_simulation_mode and (settings.is_production or not self.allow_mock):
            raise ValidationFailedError(
                "La passerelle Konnect n'est pas configurée (KONNECT_API_KEY et KONNECT_WALLET_ID requis)."
            )

    def init_payment(self, request: ports.KonnectInitRequest) -> ports.KonnectInitResult:
        self._ensure_configured()
        if self.is_simulation_mode:
            ref = f"SIM-{secrets.token_hex(8).upper()}"
            with self._mock_lock:
                self._mock_payments[ref] = {
                    "status": "pending",
                    "amount": request.amount_millimes,
                    "reachedAmount": 0,
                    "payment_method": None,
                    "orderId": request.order_id,
                }
            pay_url = (
                f"{settings.frontend_url.rstrip('/')}/payments/konnect-checkout"
                f"?payment_ref={ref}&rental_request_id={request.rental_request_id}"
            )
            return ports.KonnectInitResult(payment_ref=ref, pay_url=pay_url, is_sandbox_simulation=True)

        payload: dict = {
            "receiverWalletId": self.wallet_id,
            "token": "TND",
            "amount": request.amount_millimes,
            "type": "immediate",
            "description": request.description[:250],
            "acceptedPaymentMethods": list(request.accepted_payment_methods),
            "lifespan": 30,
            "checkoutForm": True,
            "addPaymentFeesToAmount": False,
            "firstName": request.first_name or "Client",
            "lastName": request.last_name or "DarMate",
            "email": request.email,
            "orderId": request.order_id,
            "successUrl": request.success_url,
            "failUrl": request.fail_url,
            "theme": "light",
        }
        if request.phone:
            payload["phoneNumber"] = request.phone
        if request.webhook_url:
            payload["webhook"] = request.webhook_url

        try:
            data = self._post("/payments/init-payment", payload)
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Erreur lors de l'initialisation Konnect")
            raise PaymentGatewayError("Impossible de contacter la passerelle de paiement Konnect.") from exc

        pay_url = data.get("payUrl")
        payment_ref = data.get("paymentRef")
        if not pay_url or not payment_ref:
            raise PaymentGatewayError("Réponse Konnect invalide lors de la création du paiement.")
        return ports.KonnectInitResult(payment_ref=str(payment_ref), pay_url=str(pay_url), is_sandbox_simulation=False)

    def get_payment_details(self, payment_ref: str) -> ports.KonnectPaymentDetails:
        self._ensure_configured()
        if payment_ref.startswith("SIM-") and self.is_simulation_mode:
            with self._mock_lock:
                state = self._mock_payments.get(payment_ref)
            if not state:
                # Si le serveur a redémarré entre init et verify en mode simulation, rester en pending sauf si simulé
                return ports.KonnectPaymentDetails(
                    payment_ref=payment_ref,
                    status="pending",
                    amount_millimes=0,
                    reached_amount_millimes=0,
                )
            return ports.KonnectPaymentDetails(
                payment_ref=payment_ref,
                status=state["status"],
                amount_millimes=int(state["amount"]),
                reached_amount_millimes=int(state["reachedAmount"]),
                payment_method=state.get("payment_method"),
                order_id=state.get("orderId"),
            )

        if self.is_simulation_mode:
            raise ValidationFailedError("Référence Konnect invalide en mode simulateur.")

        try:
            data = self._get(f"/payments/{payment_ref}")
        except AppError:
            raise
        except Exception as exc:
            logger.exception("Erreur lors de la vérification Konnect ref=%s", payment_ref)
            raise PaymentGatewayError("Impossible de vérifier le statut du paiement auprès de Konnect.") from exc

        payment = data.get("payment") or {}
        transactions = payment.get("transactions") or []
        method = None
        for tx in transactions:
            if isinstance(tx, dict) and tx.get("status") == "success":
                method = tx.get("paymentMethod") or tx.get("type")
                break

        return ports.KonnectPaymentDetails(
            payment_ref=str(payment.get("id") or payment_ref),
            status=str(payment.get("status") or "pending").lower(),
            amount_millimes=int(payment.get("amount") or 0),
            reached_amount_millimes=int(payment.get("reachedAmount") or 0),
            payment_method=method,
            order_id=payment.get("orderId"),
        )

    def simulate_payment(self, payment_ref: str, action: str, payment_method: str = "bank_card") -> None:
        if not self.is_simulation_mode or settings.is_production or not self.allow_mock:
            raise ConflictError("La simulation n'est disponible qu'en mode sandbox local.")
        if not payment_ref.startswith("SIM-"):
            raise ValidationFailedError("Seuls les paiements de simulation locale peuvent être simulés.")
        with self._mock_lock:
            state = self._mock_payments.setdefault(
                payment_ref,
                {"status": "pending", "amount": 0, "reachedAmount": 0, "payment_method": None, "orderId": None},
            )
            if action == "complete":
                state["status"] = "completed"
                state["reachedAmount"] = state["amount"]
                state["payment_method"] = payment_method
            elif action == "fail":
                state["status"] = "failed"
                state["reachedAmount"] = 0
                state["payment_method"] = payment_method
            else:
                raise ValidationFailedError("Action de simulation invalide.")

    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key, "Content-Type": "application/json"}

    def _post(self, path: str, payload: dict) -> dict:
        url = f"{self.base_url}{path}"
        if self._client is not None:
            resp = self._client.post(url, json=payload, headers=self._headers())
        else:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=payload, headers=self._headers())
        if resp.status_code >= 400:
            logger.warning("Konnect POST %s status=%s body=%s", path, resp.status_code, resp.text)
            raise PaymentGatewayError(f"Erreur Konnect ({resp.status_code}).")
        return resp.json()

    def _get(self, path: str) -> dict:
        url = f"{self.base_url}{path}"
        if self._client is not None:
            resp = self._client.get(url, headers={"x-api-key": self.api_key})
        else:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(url, headers={"x-api-key": self.api_key})
        if resp.status_code >= 400:
            logger.warning("Konnect GET %s status=%s body=%s", path, resp.status_code, resp.text)
            raise PaymentGatewayError(f"Erreur Konnect ({resp.status_code}).")
        return resp.json()
