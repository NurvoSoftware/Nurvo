"""Admin router — user role management."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from db import get_pool
from pydantic import BaseModel
from routers.deps import require_role

router = APIRouter(prefix="/admin", tags=["admin"])

_FIELDS = "id, email, name, picture_url, credits, role, created_at"


class _RoleUpdate(BaseModel):
    role: Literal["user", "student", "teacher", "admin"]


def _serialize(row: object) -> dict:
    return {**dict(row), "id": str(row["id"])}


@router.get("/users")
async def list_users(_: dict = Depends(require_role("admin"))) -> list[dict]:
    """Every user, newest first. No pagination — the table is small enough to
    filter client-side, and server-side paging can wait until it isn't."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(f"SELECT {_FIELDS} FROM public.users ORDER BY created_at DESC")
    return [_serialize(r) for r in rows]


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: uuid.UUID,
    body: _RoleUpdate,
    current_user: dict = Depends(require_role("admin")),
) -> dict:
    """Assign a role. Teachers are made here — that is the whole point of the page.

    user_id is typed as uuid.UUID rather than following scenario.py's `str` +
    manual uuid.UUID(...) convention: that pattern raises ValueError and 500s on a
    malformed id, while a typed path param gives a 422 for free.
    """
    # The last admin demoting themselves locks every human out of the system, with
    # raw SQL as the only way back in.
    if str(user_id) == current_user["id"]:
        raise HTTPException(status_code=400, detail="無法變更自己的角色")

    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            f"UPDATE public.users SET role = $1 WHERE id = $2 RETURNING {_FIELDS}",
            body.role,
            user_id,
        )
    if row is None:
        raise HTTPException(status_code=404, detail="使用者不存在")
    return _serialize(row)
