"""Classes router — teachers create classes, students join by invite code."""

import asyncio
import secrets
import uuid
from datetime import datetime
from functools import partial
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

from db import get_pool
from routers.deps import require_role
from services.export_data import (
    completed_local,
    fetch_export_sessions,
    is_new_format,
    student_label,
)
from services.gradebook_export import build_gradebook
from services.handbook_export import build_handbook, build_transcripts

router = APIRouter(prefix="/classes", tags=["classes"])

# No 0/O/1/I/L — invite codes get read off a screen and typed by hand.
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_CODE_LENGTH = 8


def _generate_invite_code() -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))


class _CreateClass(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = Field(None, max_length=500)


class _JoinClass(BaseModel):
    invite_code: str = Field(..., min_length=1, max_length=16)


class _CreateAssignment(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    topic: str = Field(..., min_length=1)
    difficulty: Literal["easy", "medium", "hard"]
    due_at: datetime | None = None


_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

# A Word export is one page-heavy block per session and is built in memory; the
# handbook is meant for a handful of cases, so a cap costs nothing and bounds the work.
_MAX_WORD_SESSIONS = 30


class _ExportRequest(BaseModel):
    kind: Literal["gradebook", "transcripts", "handbook"]
    # Empty means "the whole class" — allowed for the gradebook only.
    session_ids: list[uuid.UUID] = Field(default_factory=list, max_length=1000)
    hide_ai: bool = False


def _class_row(row: object) -> dict:
    return {
        "id": str(row["id"]),
        "name": row["name"],
        "description": row["description"],
        "invite_code": row["invite_code"],
        "created_at": row["created_at"],
    }


@router.post("/")
async def create_class(
    body: _CreateClass,
    current_user: dict = Depends(require_role("teacher")),
) -> dict:
    """Create a class owned by the calling teacher, with a fresh invite code."""
    # Blank or whitespace-only is "no description": store NULL, not an empty string.
    description = (body.description or "").strip() or None
    pool = get_pool()
    async with pool.acquire() as conn:
        # UNIQUE(invite_code) makes a collision a 23505; retry a few times. Two
        # random 8-char codes over a 31-char alphabet colliding is astronomically
        # unlikely, but the loop makes it impossible rather than merely improbable.
        for _ in range(5):
            try:
                row = await conn.fetchrow(
                    """
                    INSERT INTO public.classes (teacher_id, name, description, invite_code)
                    VALUES ($1, $2, $3, $4)
                    RETURNING id, name, description, invite_code, created_at
                    """,
                    uuid.UUID(current_user["id"]),
                    body.name.strip(),
                    description,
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
            SELECT c.id, c.name, c.description, c.invite_code, c.created_at,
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
                    RETURNING id, name, description, invite_code, created_at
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


@router.get("/{class_id}/students")
async def class_roster(
    class_id: uuid.UUID,
    current_user: dict = Depends(require_role("teacher")),
) -> list[dict]:
    """Students in the teacher's class, each with their completed-session count.

    Only counts sessions from joined_at onward — the visibility boundary.
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        owns = await conn.fetchval(
            "SELECT 1 FROM public.classes WHERE id = $1 AND teacher_id = $2",
            class_id,
            uuid.UUID(current_user["id"]),
        )
        if owns is None:
            raise HTTPException(status_code=404, detail="班級不存在")

        rows = await conn.fetch(
            """
            SELECT u.id, u.name, u.email, cm.joined_at,
                   count(gs.id) FILTER (
                       WHERE gs.status = 'completed' AND gs.created_at >= cm.joined_at
                   ) AS completed_count
            FROM public.class_members cm
            JOIN public.users u ON u.id = cm.user_id
            LEFT JOIN public.game_sessions gs ON gs.user_id = cm.user_id
            WHERE cm.class_id = $1
            GROUP BY u.id, cm.joined_at
            ORDER BY u.name
            """,
            class_id,
        )
    return [
        {
            "id": str(r["id"]),
            "name": r["name"],
            "email": r["email"],
            "joined_at": r["joined_at"],
            "completed_count": r["completed_count"],
        }
        for r in rows
    ]


@router.get("/{class_id}/students/{student_id}/sessions")
async def student_sessions(
    class_id: uuid.UUID,
    student_id: uuid.UUID,
    current_user: dict = Depends(require_role("teacher")),
) -> list[dict]:
    """A student's completed sessions in this class, from joined_at onward.

    One query establishes ownership (class is the teacher's) and membership (the
    student is in it) by reading joined_at; a missing row is 404, so it doubles as
    the authorization check.
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        joined_at = await conn.fetchval(
            """
            SELECT cm.joined_at
            FROM public.class_members cm
            JOIN public.classes c ON c.id = cm.class_id
            WHERE c.id = $1 AND c.teacher_id = $2 AND cm.user_id = $3
            """,
            class_id,
            uuid.UUID(current_user["id"]),
            student_id,
        )
        if joined_at is None:
            raise HTTPException(status_code=404, detail="找不到該學生或班級")

        rows = await conn.fetch(
            """
            SELECT gs.id, gs.difficulty, gs.completed_at,
                   sr.overall_score, sr.level_label
            FROM public.game_sessions gs
            JOIN public.score_results sr ON sr.session_id = gs.id
            WHERE gs.user_id = $1 AND gs.status = 'completed' AND gs.created_at >= $2
            ORDER BY gs.completed_at DESC
            """,
            student_id,
            joined_at,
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


async def _assert_owns_class(conn, class_id: uuid.UUID, teacher_id: str) -> None:
    """404 unless the class exists and belongs to this teacher — the ownership gate
    shared by every teacher endpoint scoped to a class."""
    owns = await conn.fetchval(
        "SELECT 1 FROM public.classes WHERE id = $1 AND teacher_id = $2",
        class_id,
        uuid.UUID(teacher_id),
    )
    if owns is None:
        raise HTTPException(status_code=404, detail="班級不存在")


@router.post("/{class_id}/assignments")
async def create_assignment(
    class_id: uuid.UUID,
    body: _CreateAssignment,
    current_user: dict = Depends(require_role("teacher")),
) -> dict:
    """Create a topic assignment for the teacher's own class."""
    pool = get_pool()
    async with pool.acquire() as conn:
        await _assert_owns_class(conn, class_id, current_user["id"])
        row = await conn.fetchrow(
            """
            INSERT INTO public.assignments (class_id, title, topic, difficulty, due_at)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id, title, topic, difficulty, due_at, created_at
            """,
            class_id,
            body.title.strip(),
            body.topic.strip(),
            body.difficulty,
            body.due_at,
        )
    return {**dict(row), "id": str(row["id"])}


@router.get("/{class_id}/assignments")
async def list_assignments(
    class_id: uuid.UUID,
    current_user: dict = Depends(require_role("teacher")),
) -> list[dict]:
    """Assignments in the class, each with how many students have completed it."""
    pool = get_pool()
    async with pool.acquire() as conn:
        await _assert_owns_class(conn, class_id, current_user["id"])
        rows = await conn.fetch(
            """
            SELECT a.id, a.title, a.topic, a.difficulty, a.due_at, a.created_at,
                   count(DISTINCT gs.user_id) FILTER (WHERE gs.status = 'completed')
                       AS completed_by
            FROM public.assignments a
            LEFT JOIN public.game_sessions gs ON gs.assignment_id = a.id
            WHERE a.class_id = $1
            GROUP BY a.id
            ORDER BY a.created_at DESC
            """,
            class_id,
        )
    return [{**dict(r), "id": str(r["id"])} for r in rows]


@router.get("/{class_id}/assignments/{assignment_id}/completion")
async def assignment_completion(
    class_id: uuid.UUID,
    assignment_id: uuid.UUID,
    current_user: dict = Depends(require_role("teacher")),
) -> list[dict]:
    """Per-student completion for one assignment: attempts and best score."""
    pool = get_pool()
    async with pool.acquire() as conn:
        await _assert_owns_class(conn, class_id, current_user["id"])
        belongs = await conn.fetchval(
            "SELECT 1 FROM public.assignments WHERE id = $1 AND class_id = $2",
            assignment_id,
            class_id,
        )
        if belongs is None:
            raise HTTPException(status_code=404, detail="作業不存在")

        rows = await conn.fetch(
            """
            SELECT u.id, u.name, u.email,
                   count(gs.id) FILTER (WHERE gs.status = 'completed') AS attempts,
                   max(sr.overall_score) AS best_score
            FROM public.class_members cm
            JOIN public.users u ON u.id = cm.user_id
            LEFT JOIN public.game_sessions gs
                ON gs.user_id = cm.user_id AND gs.assignment_id = $2
            LEFT JOIN public.score_results sr ON sr.session_id = gs.id
            WHERE cm.class_id = $1
            GROUP BY u.id
            ORDER BY u.name
            """,
            class_id,
            assignment_id,
        )
    return [
        {
            "id": str(r["id"]),
            "name": r["name"],
            "email": r["email"],
            "attempts": r["attempts"],
            "best_score": r["best_score"],
        }
        for r in rows
    ]


@router.post("/{class_id}/export")
async def export_class(
    class_id: uuid.UUID,
    body: _ExportRequest,
    current_user: dict = Depends(require_role("teacher", "admin")),
) -> Response:
    """Download a class's sessions as a gradebook (.xlsx), transcripts or the expert
    handbook (.docx).

    A teacher exports their own class; an admin any class. Either way only sessions
    played after the student joined are reachable, and a request naming a session
    outside that set is refused whole (404) rather than quietly trimmed.
    """
    if body.kind != "gradebook":
        if not body.session_ids:
            raise HTTPException(status_code=400, detail="請先勾選要匯出的練習場次")
        if len(body.session_ids) > _MAX_WORD_SESSIONS:
            raise HTTPException(
                status_code=400, detail=f"Word 匯出一次最多 {_MAX_WORD_SESSIONS} 場，請減少勾選"
            )

    pool = get_pool()
    async with pool.acquire() as conn:
        if current_user["role"] == "admin":
            exists = await conn.fetchval("SELECT 1 FROM public.classes WHERE id = $1", class_id)
            if exists is None:
                raise HTTPException(status_code=404, detail="班級不存在")
        else:
            await _assert_owns_class(conn, class_id, current_user["id"])
        sessions = await fetch_export_sessions(conn, class_id, body.session_ids)

    if sessions is None:
        raise HTTPException(status_code=404, detail="找不到所選的練習場次")
    if not sessions:
        raise HTTPException(status_code=400, detail="這個班級還沒有可匯出的練習")

    if body.kind == "gradebook":
        build, media_type, filename = build_gradebook, _XLSX, "nurvo-gradebook.xlsx"
    elif body.kind == "transcripts":
        build, media_type, filename = build_transcripts, _DOCX, "nurvo-transcripts.docx"
    else:
        legacy = [s for s in sessions if not is_new_format(s)]
        if legacy:
            # Name them: the caller may already see these students, and "one of your
            # twenty ticks is wrong" would leave them to find it by trial and error.
            named = "、".join(
                f"{student_label(s)}（{completed_local(s):%m/%d %H:%M}）" for s in legacy[:5]
            )
            more = f" 等共 {len(legacy)} 場" if len(legacy) > 5 else ""
            raise HTTPException(
                status_code=400,
                detail="以下場次是舊版評分（沒有 ISBAR 與同理心分數），無法放進專家手冊，"
                f"請取消勾選：{named}{more}",
            )
        build = partial(build_handbook, hide_ai=body.hide_ai)
        media_type, filename = _DOCX, "nurvo-handbook.docx"

    # Building a document is CPU work; off the event loop so other requests keep moving.
    data = await asyncio.to_thread(build, sessions)

    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{class_id}/leaderboard")
async def class_leaderboard(
    class_id: uuid.UUID,
    current_user: dict = Depends(require_role("student")),
) -> dict:
    """The caller's own rank in the class — anonymized: no other student's name or
    score is returned, only my_rank / total_students / my_best_score.

    Score is each member's best over their post-join completed sessions (the same
    joined_at boundary as the teacher views). Members who never played rank last
    (NULLS LAST), tied. 404 if the caller isn't in the class — nothing about the
    class leaks to a non-member.
    """
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            WITH scores AS (
                SELECT cm.user_id, max(sr.overall_score) AS best
                FROM public.class_members cm
                LEFT JOIN public.game_sessions gs
                    ON gs.user_id = cm.user_id
                   AND gs.status = 'completed'
                   AND gs.created_at >= cm.joined_at
                LEFT JOIN public.score_results sr ON sr.session_id = gs.id
                WHERE cm.class_id = $1
                GROUP BY cm.user_id
            ),
            ranked AS (
                SELECT user_id, best,
                       rank() OVER (ORDER BY best DESC NULLS LAST) AS rk,
                       count(*) OVER () AS total
                FROM scores
            )
            SELECT rk, best, total FROM ranked WHERE user_id = $2
            """,
            class_id,
            uuid.UUID(current_user["id"]),
        )
    if row is None:
        raise HTTPException(status_code=404, detail="班級不存在")
    return {
        "my_rank": row["rk"],
        "total_students": row["total"],
        "my_best_score": row["best"],
    }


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
