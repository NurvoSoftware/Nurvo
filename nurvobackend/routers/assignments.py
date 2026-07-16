"""Assignments router — a student's view of their assigned homework."""

import uuid

from fastapi import APIRouter, Depends

from db import get_pool
from routers.deps import require_role

router = APIRouter(prefix="/assignments", tags=["assignments"])


@router.get("/mine")
async def my_assignments(current_user: dict = Depends(require_role("student"))) -> list[dict]:
    """Assignments across every class the student is in, with their own progress.

    my_attempts / my_best_score are the student's completed plays of that
    assignment; 0 / null means not started.
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT a.id, a.title, a.topic, a.difficulty, a.due_at,
                   a.class_id, c.name AS class_name,
                   count(gs.id) FILTER (WHERE gs.status = 'completed') AS my_attempts,
                   max(sr.overall_score) AS my_best_score
            FROM public.class_members cm
            JOIN public.assignments a ON a.class_id = cm.class_id
            JOIN public.classes c ON c.id = a.class_id
            LEFT JOIN public.game_sessions gs
                ON gs.assignment_id = a.id AND gs.user_id = cm.user_id
            LEFT JOIN public.score_results sr ON sr.session_id = gs.id
            WHERE cm.user_id = $1
            GROUP BY a.id, c.name
            ORDER BY a.due_at ASC NULLS LAST, a.created_at DESC
            """,
            uuid.UUID(current_user["id"]),
        )
    return [
        {
            "id": str(r["id"]),
            "title": r["title"],
            "topic": r["topic"],
            "difficulty": r["difficulty"],
            "due_at": r["due_at"],
            "class_id": str(r["class_id"]),
            "class_name": r["class_name"],
            "my_attempts": r["my_attempts"],
            "my_best_score": r["my_best_score"],
        }
        for r in rows
    ]
