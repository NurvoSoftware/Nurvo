"""Integration test for the teacher assignment queries, against a real database.

Covers the completed_by count on the list, and per-student attempts/best_score on
the completion view, including a student who never did the assignment (attempts 0,
best NULL) and one who did it twice (best = the higher score). Cascades throwaway
users away; skips without a database.
"""

import unittest
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

import db
from routers import classes


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


async def _insert_scored_session(
    conn, user_id: uuid.UUID, assignment_id: uuid.UUID | None, score: int
) -> uuid.UUID:
    sid = uuid.uuid4()
    now = datetime.now(timezone.utc)
    await conn.execute(
        """
        INSERT INTO public.game_sessions
            (id, user_id, assignment_id, difficulty, status, time_limit_seconds,
             started_at, completed_at, created_at, chat_messages)
        VALUES ($1,$2,$3,'medium','completed',480,$4,$4,$4,'[]')
        """,
        sid, user_id, assignment_id, now,
    )
    await conn.execute(
        """
        INSERT INTO public.score_results
            (id, session_id, overall_score, level_label,
             score_empathy, score_guided_questioning, score_family_calming,
             score_info_gathering, score_response_fluency,
             strengths, improvements, key_moments, evaluated_at)
        VALUES ($1,$2,$3,'良好',16,16,16,16,16,'[]','[]','[]',$4)
        """,
        uuid.uuid4(), sid, score, now,
    )
    return sid


class AssignmentsDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        async with self.pool.acquire() as conn:
            self.teacher_id = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'teacher') RETURNING id",
                f"_it_teacher_{uuid.uuid4()}@local",
            )
            self.s1 = await conn.fetchval(
                "INSERT INTO public.users (email, role, name) VALUES ($1,'student','甲') RETURNING id",
                f"_it_s1_{uuid.uuid4()}@local",
            )
            self.s2 = await conn.fetchval(
                "INSERT INTO public.users (email, role, name) VALUES ($1,'student','乙') RETURNING id",
                f"_it_s2_{uuid.uuid4()}@local",
            )
            self.class_id = await conn.fetchval(
                "INSERT INTO public.classes (teacher_id, name, invite_code) VALUES ($1,'班',$2) RETURNING id",
                self.teacher_id, f"AS{uuid.uuid4().hex[:6].upper()}",
            )
            for s in (self.s1, self.s2):
                await conn.execute(
                    "INSERT INTO public.class_members (class_id, user_id) VALUES ($1,$2)",
                    self.class_id, s,
                )
            self.assignment_id = await conn.fetchval(
                """INSERT INTO public.assignments (class_id, title, topic, difficulty)
                   VALUES ($1,'作業','術後疼痛','medium') RETURNING id""",
                self.class_id,
            )
            # s1 does it twice (70 then 85); s2 never does it.
            await _insert_scored_session(conn, self.s1, self.assignment_id, 70)
            await _insert_scored_session(conn, self.s1, self.assignment_id, 85)

        self.teacher = {"id": str(self.teacher_id)}

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM public.users WHERE id = ANY($1::uuid[])",
                [self.teacher_id, self.s1, self.s2],
            )
        await db.close_pool()

    async def test_list_counts_distinct_students_who_completed(self) -> None:
        rows = await classes.list_assignments(self.class_id, self.teacher)
        self.assertEqual(len(rows), 1)
        # s1 completed it (twice), s2 didn't — one distinct student.
        self.assertEqual(rows[0]["completed_by"], 1)

    async def test_completion_reports_attempts_and_best(self) -> None:
        rows = await classes.assignment_completion(
            self.class_id, self.assignment_id, self.teacher
        )
        by_name = {r["name"]: r for r in rows}
        self.assertEqual(by_name["甲"]["attempts"], 2)
        self.assertEqual(by_name["甲"]["best_score"], 85)  # higher of 70/85
        self.assertEqual(by_name["乙"]["attempts"], 0)
        self.assertIsNone(by_name["乙"]["best_score"])

    async def test_list_hidden_from_other_teacher(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.list_assignments(self.class_id, {"id": str(uuid.uuid4())})
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_completion_of_wrong_class_assignment_is_404(self) -> None:
        # An assignment id that isn't in this class → 404, even for the owning teacher.
        with self.assertRaises(HTTPException) as ctx:
            await classes.assignment_completion(self.class_id, uuid.uuid4(), self.teacher)
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
