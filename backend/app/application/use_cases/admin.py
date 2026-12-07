from app.application.dto.dto import Actor, AdminPropertyView, AdminUserView, Page
from app.application.interfaces.services import UnitOfWork
from app.application.use_cases.common import AuditService, NotificationService, UserDirectory
from app.application.use_cases.properties import AlertNotifier
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationFailedError
from app.domain.entities import entities as e
from app.domain.entities.enums import NotificationType, PropertyStatus, RoleName, UserStatus
from app.domain.repositories import ports
from app.domain.repositories.ports import PropertySearchCriteria

SETTING_PREFIXES = ("compat_weight_", "site_")


def _require_admin(actor: Actor) -> None:
    if not actor.is_admin:
        raise ForbiddenError("Réservé aux administrateurs.")


class AdminUsers:
    def __init__(self, users: ports.UserRepository, profiles: ports.UserProfileRepository,
                 tokens: ports.RefreshTokenRepository, audit: AuditService, uow: UnitOfWork) -> None:
        self.users, self.profiles, self.tokens, self.audit, self.uow = users, profiles, tokens, audit, uow

    def list(self, actor: Actor, text: str | None, status: UserStatus | None, page: int, size: int,
             role: RoleName | None = None) -> Page:
        _require_admin(actor)
        rows, total = self.users.search(text, status, page, size, role.value if role else None)
        items = [AdminUserView(u, self.profiles.get_by_user(u.id), self.users.get_roles(u.id)) for u in rows]
        return Page(items, total, page, size)

    def set_status(self, actor: Actor, user_id: int, status: UserStatus) -> AdminUserView:
        _require_admin(actor)
        user = self.users.get(user_id)
        if user is None:
            raise NotFoundError("Utilisateur introuvable.")
        if user.id == actor.id:
            raise ConflictError("Vous ne pouvez pas modifier votre propre statut.")
        roles = self.users.get_roles(user_id)
        if RoleName.ADMIN.value in roles:
            raise ForbiddenError("Le statut d'un administrateur ne peut pas être modifié ici.")
        user.status = status
        self.users.update(user)
        if status in (UserStatus.SUSPENDED, UserStatus.BANNED):
            self.tokens.revoke_all_for_user(user.id)  # coupe les sessions ouvertes
        self.audit.log(actor.id, "admin.user_status", "user", user.id, status=status.value)
        self.uow.commit()
        return AdminUserView(user, self.profiles.get_by_user(user.id), roles)


class ReferenceData:
    """Régions, villes et catégories : lecture publique, écriture réservée aux administrateurs."""

    def __init__(self, regions: ports.RegionRepository, cities: ports.CityRepository,
                 categories: ports.CategoryRepository, audit: AuditService, uow: UnitOfWork) -> None:
        self.regions, self.cities, self.categories, self.audit, self.uow = regions, cities, categories, audit, uow

    def _name(self, name: str) -> str:
        name = name.strip()
        if not name:
            raise ValidationFailedError("Le nom est obligatoire.")
        return name

    def create_region(self, actor: Actor, name: str) -> e.Region:
        _require_admin(actor)
        r = self.regions.add(e.Region(name=self._name(name)))
        self.audit.log(actor.id, "admin.region_create", "region", r.id)
        self.uow.commit()
        return r

    def update_region(self, actor: Actor, id: int, name: str) -> e.Region:
        _require_admin(actor)
        r = self.regions.get(id) or self._missing()
        r.name = self._name(name)
        self.regions.update(r)
        self.uow.commit()
        return r

    def delete_region(self, actor: Actor, id: int) -> None:
        _require_admin(actor)
        self.regions.delete(id)  # IntegrityError -> 409 si des villes y sont rattachées
        self.audit.log(actor.id, "admin.region_delete", "region", id)
        self.uow.commit()

    def create_city(self, actor: Actor, region_id: int, name: str) -> e.City:
        _require_admin(actor)
        if not self.regions.get(region_id):
            raise ValidationFailedError("Région inconnue.")
        c = self.cities.add(e.City(region_id=region_id, name=self._name(name)))
        self.audit.log(actor.id, "admin.city_create", "city", c.id)
        self.uow.commit()
        return c

    def update_city(self, actor: Actor, id: int, name: str | None, region_id: int | None) -> e.City:
        _require_admin(actor)
        c = self.cities.get(id) or self._missing()
        if name is not None:
            c.name = self._name(name)
        if region_id is not None:
            if not self.regions.get(region_id):
                raise ValidationFailedError("Région inconnue.")
            c.region_id = region_id
        self.cities.update(c)
        self.uow.commit()
        return c

    def delete_city(self, actor: Actor, id: int) -> None:
        _require_admin(actor)
        self.cities.delete(id)
        self.audit.log(actor.id, "admin.city_delete", "city", id)
        self.uow.commit()

    def create_category(self, actor: Actor, name: str) -> e.PropertyCategory:
        _require_admin(actor)
        c = self.categories.add(e.PropertyCategory(name=self._name(name)))
        self.audit.log(actor.id, "admin.category_create", "category", c.id)
        self.uow.commit()
        return c

    def update_category(self, actor: Actor, id: int, name: str) -> e.PropertyCategory:
        _require_admin(actor)
        c = self.categories.get(id) or self._missing()
        c.name = self._name(name)
        self.categories.update(c)
        self.uow.commit()
        return c

    def delete_category(self, actor: Actor, id: int) -> None:
        _require_admin(actor)
        self.categories.delete(id)
        self.audit.log(actor.id, "admin.category_delete", "category", id)
        self.uow.commit()

    @staticmethod
    def _missing():
        raise NotFoundError("Élément introuvable.")

    # lecture publique
    def list_regions(self): return self.regions.list_all()
    def list_cities(self, region_id: int | None = None): return self.cities.list_all(region_id)
    def list_categories(self): return self.categories.list_all()


class AppSettings:
    def __init__(self, repo: ports.SettingRepository, audit: AuditService, uow: UnitOfWork) -> None:
        self.repo, self.audit, self.uow = repo, audit, uow

    def get(self, actor: Actor) -> dict[str, str]:
        _require_admin(actor)
        return self.repo.all_as_dict()

    def update(self, actor: Actor, values: dict[str, str]) -> dict[str, str]:
        _require_admin(actor)
        for key, value in values.items():
            if not key.startswith(SETTING_PREFIXES):
                raise ValidationFailedError(f"Paramètre inconnu : {key}.")
            if key.startswith("compat_weight_"):
                try:
                    if float(value) < 0:
                        raise ValueError
                except ValueError:
                    raise ValidationFailedError(f"« {key} » doit être un nombre positif.")
            existing = self.repo.get_by_key(key)
            if existing:
                existing.value = str(value)
                self.repo.update(existing)
            else:
                self.repo.add(e.ApplicationSetting(key=key, value=str(value)))
        self.audit.log(actor.id, "admin.settings_update", "setting", None, keys=list(values))
        self.uow.commit()
        return self.repo.all_as_dict()


class AdminStats:
    def __init__(self, stats: ports.StatsRepository) -> None:
        self.stats = stats

    def execute(self, actor: Actor) -> dict[str, int]:
        _require_admin(actor)
        return self.stats.global_stats()


class AdminProperties:
    ALLOWED_DECISIONS = {PropertyStatus.AVAILABLE, PropertyStatus.REJECTED, PropertyStatus.SUSPENDED}

    def __init__(self, props: ports.PropertyRepository, images: ports.PropertyImageRepository,
                 cities: ports.CityRepository, categories: ports.CategoryRepository,
                 users: ports.UserRepository, directory: UserDirectory, audits: ports.AuditLogRepository,
                 alerts: AlertNotifier, notifications: NotificationService, audit: AuditService,
                 uow: UnitOfWork) -> None:
        self.props, self.images, self.cities, self.categories = props, images, cities, categories
        self.users, self.directory, self.audits = users, directory, audits
        self.alerts, self.notifications, self.audit, self.uow = alerts, notifications, audit, uow

    def _build_views(self, rows: list[e.Property]) -> list[AdminPropertyView]:
        ids = [p.id for p in rows if p.id is not None]
        imgs = self.images.list_for_properties(ids)
        city_names = {c.id: c.name for c in self.cities.list_all()}
        cat_names = {c.id: c.name for c in self.categories.list_all()}
        mod_logs = self.audits.latest_for_entities("property", ids, "admin.property_moderation")
        views = []
        for p in rows:
            owner = self.users.get(p.owner_id)
            log = mod_logs.get(p.id)
            reason = (log.details or {}).get("reason") if p.status == PropertyStatus.REJECTED and log else None
            views.append(AdminPropertyView(
                property=p,
                owner_name=self.directory.name_of(p.owner_id),
                owner_email=owner.email if owner else "",
                city_name=city_names.get(p.city_id, ""),
                category_name=cat_names.get(p.category_id, ""),
                images=imgs.get(p.id, []),
                rejection_reason=reason,
            ))
        return views

    def list(self, actor: Actor, text: str | None, status: PropertyStatus | None, page: int, size: int) -> Page:
        _require_admin(actor)
        criteria = PropertySearchCriteria(text=text, status=status, available_only=False)
        rows, total = self.props.search(criteria, page, size)
        return Page(self._build_views(rows), total, page, size)

    def moderate(self, actor: Actor, property_id: int, status: PropertyStatus, reason: str | None = None) -> AdminPropertyView:
        _require_admin(actor)
        if status not in self.ALLOWED_DECISIONS:
            raise ValidationFailedError("Décision de modération invalide.")
        prop = self.props.get(property_id)
        if prop is None or prop.deleted_at is not None:
            raise NotFoundError("Annonce introuvable.")
        if prop.status == PropertyStatus.RENTED:
            raise ConflictError("Une annonce déjà louée ne peut pas être modérée.")
        clean_reason = (reason or "").strip() or None
        if status == PropertyStatus.REJECTED and not clean_reason:
            raise ValidationFailedError("Veuillez préciser le motif du rejet.")

        was_available = prop.status == PropertyStatus.AVAILABLE
        prop.status = status
        self.props.update(prop)

        if status == PropertyStatus.AVAILABLE and not was_available:
            self.alerts.new_property(prop)

        if status == PropertyStatus.AVAILABLE:
            self.notifications.notify(
                prop.owner_id,
                NotificationType.PROPERTY_MODERATION,
                "Annonce validée et publiée",
                f"Votre annonce « {prop.title} » est désormais visible par les chercheurs.",
                f"/properties/{prop.id}",
            )
        elif status == PropertyStatus.REJECTED:
            self.notifications.notify(
                prop.owner_id,
                NotificationType.PROPERTY_MODERATION,
                "Annonce rejetée",
                f"Votre annonce « {prop.title} » a été refusée : {clean_reason}",
                "/properties/mine",
            )
        elif status == PropertyStatus.SUSPENDED:
            self.notifications.notify(
                prop.owner_id,
                NotificationType.PROPERTY_MODERATION,
                "Annonce suspendue par l'administration",
                clean_reason or f"Votre annonce « {prop.title} » a été suspendue.",
                "/properties/mine",
            )

        self.audit.log(actor.id, "admin.property_moderation", "property", prop.id, status=status.value, reason=clean_reason)
        self.uow.commit()
        return self._build_views([prop])[0]
