"""Classes router — teachers create classes, students join by invite code."""

import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from db import get_pool
from routers.deps import require_role

router = APIRouter(prefix="/classes", tags=["classes"])

# No 0/O/1/I/L — invite codes get read off a screen and typed by hand.
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_CODE_LENGTH = 8


def _generate_invite_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))


class _CreateClass(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class _JoinClass(BaseModel):
    invite_code: str = Field(..., min_length=1, max_length=16)


def _class_row(row: object) -> dict:
    return {
        "id": str(row["id"]),
        "name": row["name"],
        "invite_code": row["invite_code"],
        "created_at": row["created_at"],
    }


@router.post("/")
async def create_class(
    body: _CreateClass,
    current_user: dict = Depends(require_role("teacher")),
) -> dict:
    """Create a class owned by the calling teacher, with a fresh invite code."""
    pool = get_pool()
    async with pool.acquire() as conn:
        # UNIQUE(invite_code) makes a collision a 23505; retry a few times. Two
        # random 8-char codes over a 31-char alphabet colliding is astronomically
        # unlikely, but the loop makes it impossible rather than merely improbable.
        for _ in range(5):
            try:
                row = await conn.fetchrow(
                    """
                    INSERT INTO public.classes (teacher_id, name, invite_code)
                    VALUES ($1, $2, $3)
                    RETURNING id, name, invite_code, created_at
                    """,
                    uuid.UUID(current_user["id"]),
                    body.name.strip(),
                    _generate_invite_code(),
                )
                return _class_row(row)
            except Exception as exc:  # asyncpg.UniqueViolationError
                if "invite_code" in str(exc):
                    continue
                raise
    raise HTTPException(status_code=500, detail="無法產生班級邀請碼，請重試")


@router.get("/")
async def list_classes(current_user: dict = Depends(require_role("teacher"))) -> list[dict]:
    """The calling teacher's own classes, each with its current member count."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT c.id, c.name, c.invite_code, c.created_at,
                   count(cm.user_id) AS member_count
            FROM public.classes c
            LEFT JOIN public.class_members cm ON cm.class_id = c.id
            WHERE c.teacher_id = $1
            GROUP BY c.id
            ORDER BY c.created_at DESC
            """,
            uuid.UUID(current_user["id"]),
        )
    return [{**_class_row(r), "member_count": r["member_count"]} for r in rows]


@router.post("/{class_id}/reset-invite")
async def reset_invite(
    class_id: uuid.UUID,
    current_user: dict = Depends(require_role("teacher")),
) -> dict:
    """Regenerate the invite code, invalidating the old one. Owner only."""
    pool = get_pool()
    async with pool.acquire() as conn:
        for _ in range(5):
            try:
                row = await conn.fetchrow(
                    """
                    UPDATE public.classes SET invite_code = $1
                    WHERE id = $2 AND teacher_id = $3
                    RETURNING id, name, invite_code, created_at
                    """,
                    _generate_invite_code(),
                    class_id,
                    uuid.UUID(current_user["id"]),
                )
                break
            except Exception as exc:
                if "invite_code" in str(exc):
                    continue
                raise
        else:
            raise HTTPException(status_code=500, detail="無法產生班級邀請碼，請重試")
    # 404, not 403: "this class exists but isn't yours" is a fact worth withholding.
    if row is None:
        raise HTTPException(status_code=404, detail="班級不存在")
    return _class_row(row)


@router.post("/join")
async def join_class(
    body: _JoinClass,
    current_user: dict = Depends(require_role("student")),
) -> dict:
    """Join by invite code. Idempotent: re-submitting keeps the original joined_at."""
    pool = get_pool()
    async with pool.acquire() as conn:
        cls = await conn.fetchrow(
            "SELECT id, name FROM public.classes WHERE invite_code = $1",
            body.invite_code.strip().upper(),
        )
        if cls is None:
            raise HTTPException(status_code=404, detail="邀請碼無效")

        await conn.execute(
            """
            INSERT INTO public.class_members (class_id, user_id)
            VALUES ($1, $2)
            ON CONFLICT (class_id, user_id) DO NOTHING
            """,
            cls["id"],
            uuid.UUID(current_user["id"]),
        )
    return {"id": str(cls["id"]), "name": cls["name"]}


@router.get("/mine")
async def my_classes(current_user: dict = Depends(require_role("student"))) -> list[dict]:
    """Classes the calling student has joined."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT c.id, c.name, cm.joined_at, u.name AS teacher_name
            FROM public.class_members cm
            JOIN public.classes c ON c.id = cm.class_id
            JOIN public.users u ON u.id = c.teacher_id
            WHERE cm.user_id = $1
            ORDER BY cm.joined_at DESC
            """,
            uuid.UUID(current_user["id"]),
        )
    return [
        {
            "id": str(r["id"]),
            "name": r["name"],
            "teacher_name": r["teacher_name"],
            "joined_at": r["joined_at"],
        }
        for r in rows
    ]
