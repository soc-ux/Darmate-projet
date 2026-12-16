"""Ports des services externes et utilitaires (implémentés par l'infrastructure)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


class UnitOfWork(ABC):
    @abstractmethod
    def commit(self) -> None: ...
    @abstractmethod
    def rollback(self) -> None: ...


class PasswordHasher(ABC):
    @abstractmethod
    def hash(self, password: str) -> str: ...
    @abstractmethod
    def verify(self, password: str, password_hash: str) -> bool: ...


class TokenService(ABC):
    @abstractmethod
    def create_access_token(self, user_id: int, roles: list[str]) -> str: ...
    @abstractmethod
    def new_opaque_token(self) -> tuple[str, str]: ...
    @abstractmethod
    def hash_token(self, raw: str) -> str: ...


@dataclass
class UploadedFile:
    filename: str
    content_type: str
    data: bytes


class FileStorage(ABC):
    """Stockage de fichiers. `private=True` : jamais servi publiquement."""

    @abstractmethod
    def save(self, folder: str, file: UploadedFile, allowed_mimes: dict[str, str],
             max_bytes: int, private: bool) -> str: ...
    @abstractmethod
    def read(self, path: str) -> bytes: ...
    @abstractmethod
    def delete(self, path: str) -> None: ...


class EmailSender(ABC):
    @abstractmethod
    def send(self, to: str, subject: str, body: str) -> None: ...


class RealtimePublisher(ABC):
    @abstractmethod
    def publish_message(self, user_ids: list[int], payload: dict) -> None: ...


@dataclass(frozen=True)
class KonnectInitRequest:
    order_id: str
    rental_request_id: int
    amount_millimes: int
    description: str
    first_name: str
    last_name: str
    email: str
    phone: str | None
    success_url: str
    fail_url: str
    webhook_url: str | None = None
    accepted_payment_methods: tuple[str, ...] = ("wallet", "bank_card", "e-DINAR")


@dataclass(frozen=True)
class KonnectInitResult:
    payment_ref: str
    pay_url: str
    is_sandbox_simulation: bool = False


@dataclass(frozen=True)
class KonnectPaymentDetails:
    payment_ref: str
    status: str  # "completed" | "pending" | "failed"
    amount_millimes: int
    reached_amount_millimes: int
    payment_method: str | None = None
    order_id: str | None = None


class PaymentGateway(ABC):
    @abstractmethod
    def init_payment(self, request: KonnectInitRequest) -> KonnectInitResult: ...
    @abstractmethod
    def get_payment_details(self, payment_ref: str) -> KonnectPaymentDetails: ...
    @abstractmethod
    def simulate_payment(self, payment_ref: str, action: str, payment_method: str = "bank_card") -> None: ...
    @property
    @abstractmethod
    def is_simulation_mode(self) -> bool: ...
