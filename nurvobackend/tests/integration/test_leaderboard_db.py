"""Integration test for the anonymized leaderboard and a student's assignment list.

The leaderboard must rank by best post-join score, place never-played members last,
return only the caller's own row (no other name or score), and 404 a non-member.
The assignment list must aggregate a student's own progress across their classes.
Cascades throwaway users; skips without a database.
"""

import unittest
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

import db
from routers import assignments, classes


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


async def _scored_session(conn, user_id, assignment_id, score) -> None:
    sid = uuid.uuid4()
    now = datetime.now(timezone.utc)
    await conn.execute(
        """INSERT INTO public.game_sessions
           (id, user_id, assignment_id, difficulty, status, time_limit_seconds,
            started_at, completed_at, created_at, chat_messages)
           VALUES ($1,$2,$3,'medium','completed',480,$4,$4,$4,'[]')""",
        sid, user_id, assignment_id, now,
    )
    await conn.execute(
        """INSERT INTO public.score_results
           (id, session_id, overall_score, level_label, score_empathy,
            score_guided_questioning, score_family_calming, score_info_gathering,
            score_response_fluency, strengths, improvements, key_moments, evaluated_at)
           VALUES ($1,$2,$3,'良好',16,16,16,16,16,'[]','[]','[]',$4)""",
        uuid.uuid4(), sid, score, now,
    )


class LeaderboardDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        async with self.pool.acquire() as conn:
            self.teacher = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'teacher') RETURNING id",
                f"_it_t_{uuid.uuid4()}@local",
            )
            self.s1 = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'student') RETURNING id",
                f"_it_s1_{uuid.uuid4()}@local",
            )
            self.s2 = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'student') RETURNING id",
                f"_it_s2_{uuid.uuid4()}@local",
            )
            self.s3 = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'student') RETURNING id",
                f"_it_s3_{uuid.uuid4()}@local",
            )
            self.class_id = await conn.fetchval(
                "INSERT INTO public.classes (teacher_id, name, invite_code) VALUES ($1,'班',$2) RETURNING id",
                self.teacher, f"LB{uuid.uuid4().hex[:6].upper()}",
            )
            for s in (self.s1, self.s2, self.s3):
                await conn.execute(
                    "INSERT INTO public.class_members (class_id, user_id) VALUES ($1,$2)",
                    self.class_id, s,
                )
            self.assignment = await conn.fetchval(
                """INSERT INTO public.assignments (class_id, title, topic, difficulty)
                   VALUES ($1,'作業','術後','medium') RETURNING id""",
                self.class_id,
            )
            # s1 best 90 (two plays), s2 best 80, s3 never plays.
            await _scored_session(conn, self.s1, self.assignment, 75)
            await _scored_session(conn, self.s1, self.assignment, 90)
            await _scored_session(conn, self.s2, self.assignment, 80)

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM public.users WHERE id = ANY($1::uuid[])",
                [self.teacher, self.s1, self.s2, self.s3],
            )
        await db.close_pool()

    async def test_top_student_is_rank_1(self) -> None:
        lb = await classes.class_leaderboard(self.class_id, {"id": str(self.s1)})
        self.assertEqual(lb["my_rank"], 1)
        self.assertEqual(lb["total_students"], 3)
        self.assertEqual(lb["my_best_score"], 90)

    async def test_second_student_is_rank_2(self) -> None:
        lb = await classes.class_leaderboard(self.class_id, {"id": str(self.s2)})
        self.assertEqual(lb["my_rank"], 2)
        self.assertEqual(lb["my_best_score"], 80)

    async def test_never_played_ranks_last_with_null_score(self) -> None:
        lb = await classes.class_leaderboard(self.class_id, {"id": str(self.s3)})
        self.assertEqual(lb["my_rank"], 3)
        self.assertIsNone(lb["my_best_score"])

    async def test_leaderboard_returns_only_own_row(self) -> None:
        # Anonymity: the payload carries no other student's name or score.
        lb = await classes.class_leaderboard(self.class_id, {"id": str(self.s1)})
        self.assertEqual(set(lb.keys()), {"my_rank", "total_students", "my_best_score"})

    async def test_non_member_gets_404(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.class_leaderboard(self.class_id, {"id": str(uuid.uuid4())})
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_my_assignments_reports_own_progress(self) -> None:
        rows = await assignments.my_assignments({"id": str(self.s1)})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["my_attempts"], 2)
        self.assertEqual(rows[0]["my_best_score"], 90)
        self.assertEqual(rows[0]["class_name"], "班")

    async def test_my_assignments_empty_for_non_member(self) -> None:
        rows = await assignments.my_assignments({"id": str(uuid.uuid4())})
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
