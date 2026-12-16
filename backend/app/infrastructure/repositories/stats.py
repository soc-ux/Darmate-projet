from datetime import timedelta

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.domain.entities.enums import PaymentStatus, PropertyStatus, RentalStatus, RoleName, UserStatus
from app.domain.repositories import ports
from app.infrastructure.models.messaging import MessageModel
from app.infrastructure.models.property import PropertyModel
from app.infrastructure.models.rental import PaymentModel, RentalRequestModel, VisitModel
from app.infrastructure.models.roommate import RoommateGroupModel
from app.infrastructure.models.user import RoleModel, UserModel, UserRoleModel


class SqlStatsRepository(ports.StatsRepository):
    def __init__(self, session: Session) -> None:
        self.s = session

    def _count(self, stmt) -> int:
        return self.s.execute(stmt).scalar_one()

    def _role_count(self, role: RoleName) -> int:
        return self._count(select(func.count(distinct(UserRoleModel.user_id))).join(
            RoleModel, RoleModel.id == UserRoleModel.role_id).where(RoleModel.name == role.value))

    def global_stats(self):
        since = utcnow() - timedelta(days=7)
        live = PropertyModel.deleted_at.is_(None)
        return {
            "users": self._count(select(func.count()).select_from(UserModel)),
            "active_users": self._count(select(func.count()).select_from(UserModel).where(UserModel.status == UserStatus.ACTIVE)),
            "suspended_users": self._count(select(func.count()).select_from(UserModel).where(UserModel.status == UserStatus.SUSPENDED)),
            "banned_users": self._count(select(func.count()).select_from(UserModel).where(UserModel.status == UserStatus.BANNED)),
            "seekers": self._role_count(RoleName.SEEKER),
            "owners": self._role_count(RoleName.OWNER),
            "properties": self._count(select(func.count()).select_from(PropertyModel).where(live)),
            "available_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.AVAILABLE)),
            "pending_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.PENDING)),
            "rejected_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.REJECTED)),
            "draft_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.DRAFT)),
            "suspended_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.SUSPENDED)),
            "rented_properties": self._count(select(func.count()).select_from(PropertyModel).where(
                live, PropertyModel.status == PropertyStatus.RENTED)),
            "total_views": int(self.s.execute(select(func.coalesce(func.sum(PropertyModel.view_count), 0)).where(live)).scalar_one()),
            "groups": self._count(select(func.count()).select_from(RoommateGroupModel)),
            "rental_requests": self._count(select(func.count()).select_from(RentalRequestModel)),
            "confirmed_rentals": self._count(select(func.count()).select_from(RentalRequestModel).where(
                RentalRequestModel.status == RentalStatus.CONFIRMED)),
            "visits": self._count(select(func.count()).select_from(VisitModel)),
            "new_users_7d": self._count(select(func.count()).select_from(UserModel).where(UserModel.created_at >= since)),
            "messages_7d": self._count(select(func.count()).select_from(MessageModel).where(MessageModel.created_at >= since)),
            "paid_payments": self._count(select(func.count()).select_from(PaymentModel).where(PaymentModel.status == PaymentStatus.PAID)),
            "gross_payment_volume": float(self.s.execute(
                select(func.coalesce(func.sum(PaymentModel.total_amount), 0)).where(PaymentModel.status == PaymentStatus.PAID)
            ).scalar_one()),
            "platform_commission_total": float(self.s.execute(
                select(func.coalesce(func.sum(PaymentModel.platform_commission), 0)).where(PaymentModel.status == PaymentStatus.PAID)
            ).scalar_one()),
        }
