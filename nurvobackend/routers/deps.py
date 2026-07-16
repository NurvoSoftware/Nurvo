"""FastAPI dependencies — JWT authentication and role authorization."""

import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, Header, HTTPException

from config import JWT_SECRET_KEY
from db import get_pool


async def get_current_user(authorization: str | None = Header(None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

    token = authorization.removeprefix("Bearer ")

    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, email, name, picture_url, credits, role FROM public.users WHERE id = $1",
            uuid.UUID(user_id),
        )

    if not row:
        raise HTTPException(status_code=401, detail="User not found")

    return {
        "id": str(row["id"]),
        "email": row["email"],
        "name": row["name"],
        "picture_url": row["picture_url"],
        "credits": row["credits"],
        "role": row["role"],
    }


def require_role(*allowed: str) -> Callable:
    """Dependency factory: 403 unless the authenticated user holds one of `allowed`.

    Replaces get_current_user rather than stacking with it — it returns the same
    user dict, so `Depends(require_role("admin"))` is a drop-in superset.

    The role is read from the database on every request (via get_current_user)
    rather than carried in the JWT: tokens live for JWT_EXPIRE_DAYS with no refresh
    or revocation mechanism, so a role claim could not be corrected for a week.
    """

    async def _require(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in allowed:
            raise HTTPException(status_code=403, detail="權限不足")
        return current_user

    return _require
