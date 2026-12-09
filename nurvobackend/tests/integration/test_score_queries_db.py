"""Integration test for the score-viewing queries, against a real database.

The heart of it is the joined_at visibility boundary: a teacher sees a student's
sessions only from when they joined the class, and a transcript is visible to the
owner or to a teacher of the owner — but not for sessions played before joining,
and not to an unrelated teacher.

Builds a teacher, a student, and a second teacher, a class the student joins at a
known time, and two completed sessions — one before that time, one after — then
checks each endpoint. Cascades everything away via the users' FK; skips without a
database.
"""

import unittest
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

import db
from routers import classes, sessions


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


async def _insert_user(conn, role: str) -> uuid.UUID:
    return await conn.fetchval(
        "INSERT INTO public.users (email, role) VALUES ($1, $2) RETURNING id",
        f"_it_{role}_{uuid.uuid4()}@local",
        role,
    )


async def _insert_completed_session(
    conn, user_id: uuid.UUID, created_at: datetime, messages: list
) -> uuid.UUID:
    sid = uuid.uuid4()
    await conn.execute(
        """
        INSERT INTO public.game_sessions
            (id, user_id, difficulty, status, time_limit_seconds,
             started_at, completed_at, created_at, chat_messages)
        VALUES ($1, $2, 'medium', 'completed', 480, $3, $3, $3, $4)
        """,
        sid,
        user_id,
        created_at,
        messages,
    )
    await conn.execute(
        """
        INSERT INTO public.score_results
            (id, session_id, overall_score, level_label,
             score_empathy, score_guided_questioning, score_family_calming,
             score_info_gathering, score_response_fluency,
             strengths, improvements, key_moments, evaluated_at)
        VALUES ($1, $2, 80, '良好', 16, 16, 16, 16, 16, '[]', '[]', '[]', $3)
        """,
        uuid.uuid4(),
        sid,
        created_at,
    )
    return sid


class ScoreQueriesDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        now = datetime.now(timezone.utc)
        self.t_before = now - timedelta(days=2)
        self.t_join = now - timedelta(days=1)
        self.t_after = now

        async with self.pool.acquire() as conn:
            self.teacher_id = await _insert_user(conn, "teacher")
            self.student_id = await _insert_user(conn, "student")
            self.other_teacher_id = await _insert_user(conn, "teacher")

            self.class_id = await conn.fetchval(
                """
                INSERT INTO public.classes (teacher_id, name, invite_code)
                VALUES ($1, '成績查詢班', $2) RETURNING id
                """,
                self.teacher_id,
                f"IT{uuid.uuid4().hex[:6].upper()}",
            )
            await conn.execute(
                "INSERT INTO public.class_members (class_id, user_id, joined_at) VALUES ($1, $2, $3)",
                self.class_id,
                self.student_id,
                self.t_join,
            )

            self.session_before = await _insert_completed_session(
                conn, self.student_id, self.t_before, [{"sender": "nurse", "content": "before"}]
            )
            self.session_after = await _insert_completed_session(
                conn, self.student_id, self.t_after, [{"sender": "nurse", "content": "after"}]
            )

        self.teacher = {"id": str(self.teacher_id)}
        self.student = {"id": str(self.student_id)}
        self.other_teacher = {"id": str(self.other_teacher_id)}

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM public.users WHERE id = ANY($1::uuid[])",
                [self.teacher_id, self.student_id, self.other_teacher_id],
            )
        await db.close_pool()

    async def test_roster_counts_only_sessions_after_joining(self) -> None:
        roster = await classes.class_roster(self.class_id, self.teacher)
        self.assertEqual(len(roster), 1)
        # Two completed sessions exist, but only the one after joined_at counts.
        self.assertEqual(roster[0]["completed_count"], 1)

    async def test_student_sessions_excludes_pre_join_games(self) -> None:
        rows = await classes.student_sessions(self.class_id, self.student_id, self.teacher)
        ids = {r["id"] for r in rows}
        self.assertIn(str(self.session_after), ids)
        self.assertNotIn(str(self.session_before), ids)

    async def test_roster_hidden_from_other_teacher(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.class_roster(self.class_id, self.other_teacher)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_teacher_sees_transcript_of_post_join_session(self) -> None:
        result = await sessions.session_transcript(self.session_after, self.teacher)
        self.assertEqual(result["chat_messages"][0]["content"], "after")

    async def test_teacher_cannot_see_transcript_before_joining(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await sessions.session_transcript(self.session_before, self.teacher)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_unrelated_teacher_cannot_see_transcript(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await sessions.session_transcript(self.session_after, self.other_teacher)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_owner_sees_all_own_transcripts(self) -> None:
        # The student owns both, including the pre-join one the teacher cannot see.
        before = await sessions.session_transcript(self.session_before, self.student)
        self.assertEqual(before["chat_messages"][0]["content"], "before")

    async def test_my_sessions_returns_all_own_completed(self) -> None:
        mine = await sessions.my_sessions(self.student)
        ids = {r["id"] for r in mine}
        self.assertEqual(ids, {str(self.session_before), str(self.session_after)})


if __name__ == "__main__":
    unittest.main()
