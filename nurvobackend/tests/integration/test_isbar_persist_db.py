"""Integration test: an ISBAR/JSE-scored session round-trips through the real database.

persist.save_completed_session writes it (legacy score_* columns NULL, new JSONB
columns, the record text, the clinical context); the history and latest endpoints
read it back in the new shape. Needs migration 004; cascades the throwaway user
away; skips without a database.
"""

import unittest
import uuid

import db
import persist
from models.score import ScoreResult
from routers import history, score
from tests.test_persist_user_id import _make_session


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


def _score(session_id: str) -> ScoreResult:
    return ScoreResult.model_validate(
        {
            "session_id": session_id,
            "overall_score": 70,
            "level_label": "良好",
            "isbar_evaluation": {
                k: {"score": 14, "evidence_quotes": ["q"], "feedback": "f"} for k in "ISBAR"
            }
            | {"hallucination_flags": ["WBC 15,800"]},
            "jse_evaluation": {
                k: {"score": 3, "feedback": "f"}
                for k in ("perspective_taking", "compassionate_care", "standing_in_shoes")
            },
            "coaching_summary": {"strengths": "s", "actionable_improvements": "a"},
        }
    )


class IsbarPersistDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        async with self.pool.acquire() as conn:
            self.user = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1,'student') RETURNING id",
                f"_it_isbar_{uuid.uuid4()}@local",
            )
        self.sid = str(uuid.uuid4())
        session = _make_session(self.sid, str(self.user))
        session.scenario_data["patient_record"] = {"content": "7B 12-2 床王小明，68 歲男性。"}
        session.scenario_data["clinical_context"] = {"ward": "7B", "bed": "12-2"}
        await persist.save_completed_session(session, _score(self.sid))

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute("DELETE FROM public.users WHERE id = $1", self.user)
        await db.close_pool()

    async def test_row_holds_new_tracks_record_and_context(self) -> None:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT g.patient_record, sc.clinical_context, s.score_empathy,
                       s.isbar_evaluation, s.jse_evaluation, s.coaching_summary
                FROM public.game_sessions g
                JOIN public.scenarios sc ON sc.session_id = g.id
                JOIN public.score_results s ON s.session_id = g.id
                WHERE g.id = $1
                """,
                uuid.UUID(self.sid),
            )
        self.assertIsNotNone(row, "persist did not write the session")
        self.assertEqual(row["patient_record"], "7B 12-2 床王小明，68 歲男性。")
        self.assertEqual(row["clinical_context"]["bed"], "12-2")
        self.assertIsNone(row["score_empathy"])
        self.assertEqual(row["isbar_evaluation"]["total_score"], 70)
        self.assertEqual(row["jse_evaluation"]["total_score"], 9)
        self.assertEqual(row["coaching_summary"]["actionable_improvements"], "a")

    async def test_history_and_latest_return_the_new_shape(self) -> None:
        user = {"id": str(self.user)}

        items = await history.list_history(user)
        detail = await history.get_history_detail(self.sid, user)
        latest = await score.latest(user)

        self.assertEqual([(i.overall_score, i.jse_total) for i in items], [(70, 9)])
        self.assertIsNone(detail.score.dimension_scores)
        self.assertEqual(detail.score.isbar_evaluation.hallucination_flags, ["WBC 15,800"])
        self.assertEqual(latest.isbar_evaluation.total_score, 70)
        self.assertEqual(latest.coaching_summary.strengths, "s")


if __name__ == "__main__":
    unittest.main()
