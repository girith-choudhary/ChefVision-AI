"""Request and response models for role and membership access management."""

from typing import Literal

from pydantic import BaseModel, Field


class PermissionOut(BaseModel):
    key: str
    domain: str
    description: str


class RoleOut(BaseModel):
    id: int
    name: str
    description: str
    active: bool
    permissions: list[str]
    member_count: int


class RoleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = ""
    permission_keys: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = None
    active: bool | None = None


class RolePermissionsUpdate(BaseModel):
    permission_keys: list[str]


class MemberOut(BaseModel):
    membership_id: int
    user_id: int
    username: str
    display_name: str
    active: bool
    role_ids: list[int]
    role_names: list[str]
    overrides: dict[str, Literal["allow", "deny"]]


class MemberRolesUpdate(BaseModel):
    role_ids: list[int]


class MemberPermissionOverride(BaseModel):
    permission_key: str
    effect: Literal["allow", "deny"]


class MemberPermissionsUpdate(BaseModel):
    overrides: list[MemberPermissionOverride]
