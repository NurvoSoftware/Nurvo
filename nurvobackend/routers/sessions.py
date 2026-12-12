"""Sessions router — a user's own game history and per-session transcripts."""

import uuid

from fastapi import APIRouter, Depends, HTTPException

from db import get_pool
from routers.deps import get_current_user

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/mine")
async def my_sessions(current_user: dict = Depends(get_current_user)) -> list[dict]:
    """The caller's own completed sessions with scores. No role gate — reading your
    own history needs authentication, not a particular role."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT gs.id, gs.difficulty, gs.completed_at,
                   sr.overall_score, sr.level_label
            FROM public.game_sessions gs
            JOIN public.score_results sr ON sr.session_id = gs.id
            WHERE gs.user_id = $1 AND gs.status = 'completed'
            ORDER BY gs.completed_at DESC
            """,
            uuid.UUID(current_user["id"]),
        )
    return [
        {
            "id": str(r["id"]),
            "difficulty": r["difficulty"],
            "completed_at": r["completed_at"],
            "overall_score": r["overall_score"],
            "level_label": r["level_label"],
        }
        for r in rows
    ]


@router.get("/{session_id}/transcript")
async def session_transcript(
    session_id: uuid.UUID,
    current_user: dict = Depends(get_current_user),
) -> dict:
    """The chat transcript for a session, if the caller owns it or teaches its owner.

    A single WHERE settles both paths: the caller is the session's owner, or the
    caller is a teacher of a class the owner joined before the session was played
    (created_at >= joined_at — the visibility boundary). Anything else is 404: a
    transcript the caller may not see is indistinguishable from one that does not
    exist.
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT gs.chat_messages
            FROM public.game_sessions gs
            WHERE gs.id = $1
              AND (
                gs.user_id = $2
                OR EXISTS (
                    SELECT 1
                    FROM public.class_members cm
                    JOIN public.classes c ON c.id = cm.class_id
                    WHERE cm.user_id = gs.user_id
                      AND c.teacher_id = $2
                      AND gs.created_at >= cm.joined_at
                )
              )
            """,
            session_id,
            uuid.UUID(current_user["id"]),
        )
    if row is None:
        raise HTTPException(status_code=404, detail="找不到對話紀錄")
    return {"session_id": str(session_id), "chat_messages": row["chat_messages"]}
