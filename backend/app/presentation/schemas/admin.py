from decimal import Decimal

from pydantic import BaseModel, Field

from app.domain.entities.enums import PropertyStatus, UserStatus
from app.presentation.schemas.common import ORM
from app.presentation.schemas.properties import ImageOut


class NameIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CityIn(BaseModel):
    region_id: int
    name: str = Field(min_length=1, max_length=100)


class CityUpdateIn(BaseModel):
    region_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=100)


class RegionOut(ORM):
    id: int
    name: str


class CityOut(ORM):
    id: int
    region_id: int
    name: str


class CategoryOut(ORM):
    id: int
    name: str


class AdminUserOut(BaseModel):
    id: int
    email: str
    first_name: str | None = None
    last_name: str | None = None
    status: UserStatus
    roles: list[str]
    created_at: str | None = None
    last_login_at: str | None = None


class UserStatusIn(BaseModel):
    status: UserStatus


class AdminPropertyOut(BaseModel):
    id: int
    owner_id: int
    owner_name: str
    owner_email: str
    title: str
    description: str
    price: Decimal
    rooms: int
    surface_m2: int | None
    address: str | None
    city_id: int
    city_name: str
    category_id: int
    category_name: str
    coliving_allowed: bool
    max_roommates: int
    status: PropertyStatus
    view_count: int
    images: list[ImageOut]
    rejection_reason: str | None = None
    created_at: str | None = None


class PropertyModerationIn(BaseModel):
    status: PropertyStatus
    reason: str | None = Field(default=None, max_length=500)
