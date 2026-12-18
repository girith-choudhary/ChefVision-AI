"""HTTP surface for managing roles, permission bundles, and member access."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_request_context
from app.core.context import RequestContext
from app.core.db import get_session
from app.core.route_policies import catalog_for_app
from app.services.access import service
from app.services.access.schemas import (
    MemberOut,
    MemberPermissionsUpdate,
    MemberRolesUpdate,
    PermissionOut,
    RoleCreate,
    RoleOut,
    RolePermissionsUpdate,
    RoleUpdate,
)

router = APIRouter(tags=["access"])


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(request: Request) -> list[PermissionOut]:
    catalog = catalog_for_app(request.app)
    return [
        PermissionOut(key=item.key, domain=item.domain, description=item.description)
        for item in sorted(catalog.values(), key=lambda item: item.key)
    ]


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> list[RoleOut]:
    return await service.list_roles(session, context.restaurant_id)


@router.post("/roles", response_model=RoleOut, status_code=status.HTTP_201_CREATED)
async def create_role(
    payload: RoleCreate,
    request: Request,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> RoleOut:
    return await service.create_role(
        session, context, catalog_for_app(request.app), payload
    )


@router.patch("/roles/{role_id}", response_model=RoleOut)
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> RoleOut:
    return await service.update_role(session, context, role_id, payload)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_role(
    role_id: int,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> Response:
    await service.delete_role(session, context, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
async def replace_role_permissions(
    role_id: int,
    payload: RolePermissionsUpdate,
    request: Request,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> RoleOut:
    return await service.replace_role_permissions(
        session, context, catalog_for_app(request.app), role_id, payload.permission_keys
    )


@router.get("/members", response_model=list[MemberOut])
async def list_members(
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> list[MemberOut]:
    return await service.list_members(session, context.restaurant_id)


@router.put("/members/{membership_id}/roles", response_model=MemberOut)
async def replace_member_roles(
    membership_id: int,
    payload: MemberRolesUpdate,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> MemberOut:
    return await service.replace_member_roles(
        session, context, membership_id, payload.role_ids
    )


@router.put("/members/{membership_id}/permissions", response_model=MemberOut)
async def replace_member_permissions(
    membership_id: int,
    payload: MemberPermissionsUpdate,
    request: Request,
    context: RequestContext = Depends(get_request_context),
    session: AsyncSession = Depends(get_session),
) -> MemberOut:
    return await service.replace_member_permissions(
        session,
        context,
        catalog_for_app(request.app),
        membership_id,
        payload.overrides,
    )
