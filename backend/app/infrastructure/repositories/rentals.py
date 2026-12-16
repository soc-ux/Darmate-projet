from sqlalchemy import func, or_, select, update

from app.domain.entities import entities as e
from app.domain.entities.enums import PaymentStatus, RentalStatus
from app.domain.repositories import ports
from app.infrastructure.models.property import PropertyModel
from app.infrastructure.models.rental import PaymentModel, RentalRequestModel, ReviewModel, VisitModel, VisitSlotModel
from app.infrastructure.models.roommate import GroupMemberModel
from app.infrastructure.models.user import UserModel, UserProfileModel
from app.infrastructure.repositories.base import SqlRepository

_OPEN = (RentalStatus.PENDING, RentalStatus.ACCEPTED)


class SqlRentalRequestRepository(SqlRepository[e.RentalRequest], ports.RentalRequestRepository):
    model, entity = RentalRequestModel, e.RentalRequest

    def _user_group_ids(self, user_id: int) -> list[int]:
        try:
            stmt = select(GroupMemberModel.group_id).where(GroupMemberModel.user_id == user_id)
            return list(self.s.execute(stmt).scalars().all())
        except Exception:
            self.s.rollback()
            return []

    def list_sent(self, user_id: int):
        group_ids = self._user_group_ids(user_id)
        conds = [
            RentalRequestModel.applicant_user_id == user_id,
            RentalRequestModel.created_by_id == user_id,
        ]
        if group_ids:
            conds.append(RentalRequestModel.group_id.in_(group_ids))
        stmt = select(RentalRequestModel).where(or_(*conds)).order_by(RentalRequestModel.id.desc())
        return self._all(stmt)

    def list_received(self, owner_id, status):
        stmt = (select(RentalRequestModel).join(PropertyModel, PropertyModel.id == RentalRequestModel.property_id)
                .where(PropertyModel.owner_id == owner_id).order_by(RentalRequestModel.id.desc()))
        if status:
            stmt = stmt.where(RentalRequestModel.status == status)
        return self._all(stmt)

    def find_open(self, property_id, applicant_user_id, group_id):
        stmt = select(RentalRequestModel).where(
            RentalRequestModel.property_id == property_id, RentalRequestModel.status.in_(_OPEN))
        if group_id:
            stmt = stmt.where(RentalRequestModel.group_id == group_id)
        else:
            stmt = stmt.where(RentalRequestModel.applicant_user_id == applicant_user_id)
        return self._first(stmt)

    def participant_ids(self, request):
        if request.applicant_user_id:
            return [request.applicant_user_id]
        try:
            stmt = select(GroupMemberModel.user_id).where(GroupMemberModel.group_id == request.group_id)
            return list(self.s.execute(stmt).scalars().all())
        except Exception:
            self.s.rollback()
            return [request.created_by_id]

    def reject_other_pending(self, property_id, except_id):
        stmt = select(RentalRequestModel).where(
            RentalRequestModel.property_id == property_id, RentalRequestModel.id != except_id,
            RentalRequestModel.status.in_(_OPEN))
        objs = self.s.execute(stmt).scalars().all()
        for o in objs:
            o.status = RentalStatus.REJECTED
        self.s.flush()
        return self._many(objs)


class SqlVisitRepository(SqlRepository[e.Visit], ports.VisitRepository):
    model, entity = VisitModel, e.Visit

    def list_for_user(self, user_id):
        owned = select(PropertyModel.id).where(PropertyModel.owner_id == user_id)
        stmt = select(VisitModel).where(or_(VisitModel.requester_id == user_id, VisitModel.property_id.in_(owned))
                                        ).order_by(VisitModel.id.desc())
        return self._all(stmt)


class SqlVisitSlotRepository(SqlRepository[e.VisitSlot], ports.VisitSlotRepository):
    model, entity = VisitSlotModel, e.VisitSlot

    def list_for_visit(self, visit_id):
        return self._all(select(VisitSlotModel).where(VisitSlotModel.visit_id == visit_id).order_by(VisitSlotModel.starts_at))

    def list_for_visits(self, ids):
        out: dict[int, list[e.VisitSlot]] = {i: [] for i in ids}
        if ids:
            for s in self._all(select(VisitSlotModel).where(VisitSlotModel.visit_id.in_(ids)).order_by(VisitSlotModel.starts_at)):
                out[s.visit_id].append(s)
        return out


class SqlReviewRepository(SqlRepository[e.Review], ports.ReviewRepository):
    model, entity = ReviewModel, e.Review

    def find(self, rental_request_id, reviewer_id, target_type):
        return self._first(select(ReviewModel).where(
            ReviewModel.rental_request_id == rental_request_id, ReviewModel.reviewer_id == reviewer_id,
            ReviewModel.target_type == target_type))

    def list_for_user(self, user_id):
        return self._all(select(ReviewModel).where(ReviewModel.reviewee_id == user_id).order_by(ReviewModel.id.desc()))

    def list_for_property(self, property_id):
        from app.domain.entities.enums import ReviewTarget
        return self._all(select(ReviewModel).where(
            ReviewModel.property_id == property_id, ReviewModel.target_type == ReviewTarget.PROPERTY
        ).order_by(ReviewModel.id.desc()))


class SqlPaymentRepository(SqlRepository[e.Payment], ports.PaymentRepository):
    model, entity = PaymentModel, e.Payment

    def get_by_ref(self, payment_ref: str) -> e.Payment | None:
        return self._first(select(PaymentModel).where(PaymentModel.konnect_payment_ref == payment_ref))

    def get_by_order_id(self, order_id: str) -> e.Payment | None:
        return self._first(select(PaymentModel).where(PaymentModel.order_id == order_id))

    def get_paid_for_rental(self, rental_request_id: int) -> e.Payment | None:
        return self._first(
            select(PaymentModel).where(
                PaymentModel.rental_request_id == rental_request_id,
                PaymentModel.status == PaymentStatus.PAID,
            )
        )

    def list_for_rental(self, rental_request_id: int) -> list[e.Payment]:
        return self._all(
            select(PaymentModel)
            .where(PaymentModel.rental_request_id == rental_request_id)
            .order_by(PaymentModel.id.desc())
        )

    def list_for_rentals(self, rental_request_ids: list[int]) -> dict[int, list[e.Payment]]:
        out: dict[int, list[e.Payment]] = {rid: [] for rid in rental_request_ids}
        if not rental_request_ids:
            return out
        try:
            rows = self._all(
                select(PaymentModel)
                .where(PaymentModel.rental_request_id.in_(rental_request_ids))
                .order_by(PaymentModel.id.desc())
            )
        except Exception:
            self.s.rollback()
            try:
                PaymentModel.__table__.create(bind=self.s.get_bind(), checkfirst=True)
                self.s.commit()
            except Exception:
                self.s.rollback()
            return out
        for p in rows:
            out.setdefault(p.rental_request_id, []).append(p)
        return out

    def list_for_user_history(self, user_id: int, status: PaymentStatus | None = None) -> list[e.Payment]:
        try:
            group_ids = list(
                self.s.execute(
                    select(GroupMemberModel.group_id).where(GroupMemberModel.user_id == user_id)
                ).scalars().all()
            )
        except Exception:
            self.s.rollback()
            group_ids = []

        req_conds = [
            RentalRequestModel.applicant_user_id == user_id,
            RentalRequestModel.created_by_id == user_id,
        ]
        if group_ids:
            req_conds.append(RentalRequestModel.group_id.in_(group_ids))
        participant_reqs = select(RentalRequestModel.id).where(or_(*req_conds))
        stmt = select(PaymentModel).where(
            or_(
                PaymentModel.payer_id == user_id,
                PaymentModel.owner_id == user_id,
                PaymentModel.rental_request_id.in_(participant_reqs),
            )
        )
        if status is not None:
            stmt = stmt.where(PaymentModel.status == status)
        try:
            return self._all(stmt.order_by(PaymentModel.id.desc()))
        except Exception:
            self.s.rollback()
            return []

    def list_for_owner(self, owner_id: int, status: PaymentStatus | None = None) -> list[e.Payment]:
        stmt = select(PaymentModel).where(PaymentModel.owner_id == owner_id)
        if status is not None:
            stmt = stmt.where(PaymentModel.status == status)
        return self._all(stmt.order_by(PaymentModel.id.desc()))

    def list_all(self, status: PaymentStatus | None = None, page: int = 1, size: int = 20, query: str | None = None) -> tuple[list[e.Payment], int]:
        base = select(PaymentModel)
        if status is not None:
            base = base.where(PaymentModel.status == status)
        if query and query.strip():
            like = f"%{query.strip().lower()}%"
            matching_props = select(PropertyModel.id).where(func.lower(PropertyModel.title).like(like))
            matching_users = (
                select(UserModel.id)
                .outerjoin(UserProfileModel, UserProfileModel.user_id == UserModel.id)
                .where(
                    or_(
                        func.lower(UserModel.email).like(like),
                        func.lower(UserProfileModel.first_name).like(like),
                        func.lower(UserProfileModel.last_name).like(like),
                    )
                )
            )
            base = base.where(
                or_(
                    func.lower(PaymentModel.order_id).like(like),
                    func.lower(func.coalesce(PaymentModel.ticket_number, "")).like(like),
                    func.lower(func.coalesce(PaymentModel.konnect_payment_ref, "")).like(like),
                    PaymentModel.property_id.in_(matching_props),
                    PaymentModel.payer_id.in_(matching_users),
                    PaymentModel.owner_id.in_(matching_users),
                )
            )
        total = int(self.s.execute(select(func.count()).select_from(base.subquery())).scalar_one())
        rows = self._all(base.order_by(PaymentModel.id.desc()).offset((page - 1) * size).limit(size))
        return rows, total

    def cancel_pending_for_rental(self, rental_request_id: int, except_id: int | None = None) -> None:
        stmt = (
            update(PaymentModel)
            .where(PaymentModel.rental_request_id == rental_request_id, PaymentModel.status == PaymentStatus.PENDING)
            .values(status=PaymentStatus.CANCELLED)
        )
        if except_id is not None:
            stmt = stmt.where(PaymentModel.id != except_id)
        self.s.execute(stmt)
        self.s.flush()

    def cancel_pending_for_property(self, property_id: int, except_payment_id: int | None = None) -> None:
        stmt = (
            update(PaymentModel)
            .where(PaymentModel.property_id == property_id, PaymentModel.status == PaymentStatus.PENDING)
            .values(status=PaymentStatus.CANCELLED)
        )
        if except_payment_id is not None:
            stmt = stmt.where(PaymentModel.id != except_payment_id)
        self.s.execute(stmt)
        self.s.flush()
