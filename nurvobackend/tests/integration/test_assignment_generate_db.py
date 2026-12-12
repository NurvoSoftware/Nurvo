"""Integration test for assignment-driven generation, against a real database.

The security-relevant behaviour: an assignment's topic and difficulty are only used
after the server verifies the caller is a member of the assignment's class. Credits
are switched off (see feat/credits), so no play — free or assigned — touches
users.credits.

Mocks generate_scenario (so no OpenAI call) and create_session (so no in-memory
store), but runs the real membership check against a real database. Skips if none
is reachable.
"""

import unittest
import uuid
from unittest.mock import patch

from fastapi import HTTPException

import db
from models.scenario import (
    ClinicalContext,
    CorrectAnswers,
    FamilyMember,
    PainDetails,
    PatientProfile,
    Scenario,
    VitalSigns,
)
from routers import scenario as scenario_router


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


def _valid_scenario() -> Scenario:
    return Scenario(
        patient_profile=PatientProfile(
            name="王大明", age=68, gender="男", diagnosis="術後疼痛",
            medications=[], medical_history=[], allergies=[],
        ),
        pain_details=PainDetails(
            location="腹部", severity=7, type="刺痛", duration="2 小時", onset="手術後",
            aggravating_factors=[], relieving_factors=[], associated_symptoms=[],
        ),
        clinical_context=ClinicalContext(
            scenario_title="術後疼痛",
            ward="7B",
            bed="12-2",
            hospital_day="術後第 1 天",
            event="翻身後傷口疼痛加劇",
            event_time="20 分鐘前",
            vital_signs=VitalSigns(
                temperature_c=36.8,
                heart_rate=96,
                respiratory_rate=20,
                systolic_bp=132,
                diastolic_bp=80,
                spo2=97,
            ),
            key_findings=[],
        ),
        family_members=[
            FamilyMember(name="王小美", gender="女", relationship="女兒",
                         personality="焦慮", emotional_state="擔心", interjection_triggers=[]),
            FamilyMember(name="王志強", gender="男", relationship="兒子",
                         personality="理性", emotional_state="冷靜", interjection_triggers=[]),
            FamilyMember(name="李秀琴", gender="女", relationship="妻子",
                         personality="溫和", emotional_state="疲憊", interjection_triggers=[]),
        ],
        communication_challenges=[],
        correct_answers=CorrectAnswers(
            expected_info_gathered=[], ideal_empathy_phrases=[],
            ideal_questioning_sequence=[], family_calming_strategies=[],
        ),
    )


class AssignmentGenerateDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        async with self.pool.acquire() as conn:
            self.teacher_id = await conn.fetchval(
                "INSERT INTO public.users (email, role) VALUES ($1, 'teacher') RETURNING id",
                f"_it_teacher_{uuid.uuid4()}@local",
            )
            self.student_id = await conn.fetchval(
                "INSERT INTO public.users (email, role, credits) VALUES ($1, 'student', 80) RETURNING id",
                f"_it_student_{uuid.uuid4()}@local",
            )
            # class the student is in, with an assignment
            self.class_in = await conn.fetchval(
                "INSERT INTO public.classes (teacher_id, name, invite_code) VALUES ($1,'in',$2) RETURNING id",
                self.teacher_id, f"IN{uuid.uuid4().hex[:6].upper()}",
            )
            await conn.execute(
                "INSERT INTO public.class_members (class_id, user_id) VALUES ($1,$2)",
                self.class_in, self.student_id,
            )
            self.assignment_in = await conn.fetchval(
                """INSERT INTO public.assignments (class_id, title, topic, difficulty)
                   VALUES ($1,'作業','術後疼痛','hard') RETURNING id""",
                self.class_in,
            )
            # class the student is NOT in, with an assignment
            self.class_out = await conn.fetchval(
                "INSERT INTO public.classes (teacher_id, name, invite_code) VALUES ($1,'out',$2) RETURNING id",
                self.teacher_id, f"OUT{uuid.uuid4().hex[:5].upper()}",
            )
            self.assignment_out = await conn.fetchval(
                """INSERT INTO public.assignments (class_id, title, topic, difficulty)
                   VALUES ($1,'別班作業','癌症疼痛','medium') RETURNING id""",
                self.class_out,
            )

        self.captured: list = []
        self.gen_calls: list[tuple[str, str | None]] = []

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "DELETE FROM public.users WHERE id = ANY($1::uuid[])",
                [self.teacher_id, self.student_id],
            )
        await db.close_pool()

    async def _credits(self) -> int:
        async with self.pool.acquire() as conn:
            return await conn.fetchval(
                "SELECT credits FROM public.users WHERE id = $1", self.student_id
            )

    def _current_user(self) -> dict:
        return {"id": str(self.student_id), "credits": 80}

    async def _generate(self, body: scenario_router.GenerateScenarioRequest):
        async def _fake_gen(difficulty: str, topic: str | None = None):
            self.gen_calls.append((difficulty, topic))
            return str(uuid.uuid4()), _valid_scenario()

        with (
            patch("routers.scenario.generate_scenario", side_effect=_fake_gen),
            patch("routers.scenario.create_session", side_effect=self.captured.append),
        ):
            return await scenario_router.generate_scenario_endpoint(body, self._current_user())

    async def test_free_practice_does_not_deduct(self) -> None:
        body = scenario_router.GenerateScenarioRequest(difficulty="medium")
        result = await self._generate(body)
        self.assertEqual(await self._credits(), 80)  # credits are switched off
        self.assertNotIn("credits_remaining", result)
        self.assertIsNone(self.captured[-1].assignment_id)

    async def test_assignment_play_does_not_deduct(self) -> None:
        body = scenario_router.GenerateScenarioRequest(assignment_id=str(self.assignment_in))
        result = await self._generate(body)
        self.assertEqual(await self._credits(), 80)  # untouched
        self.assertNotIn("credits_remaining", result)
        self.assertEqual(self.captured[-1].assignment_id, str(self.assignment_in))

    async def test_assignment_drives_difficulty_and_topic(self) -> None:
        # assignment_in is 'hard' / '術後疼痛'; generation must use those, not the
        # request's default 'medium' and no topic.
        body = scenario_router.GenerateScenarioRequest(
            difficulty="medium", assignment_id=str(self.assignment_in)
        )
        await self._generate(body)
        self.assertEqual(self.gen_calls[-1], ("hard", "術後疼痛"))

    async def test_free_practice_passes_no_topic(self) -> None:
        body = scenario_router.GenerateScenarioRequest(difficulty="easy")
        await self._generate(body)
        self.assertEqual(self.gen_calls[-1], ("easy", None))

    async def test_assignment_of_class_youre_not_in_is_404(self) -> None:
        body = scenario_router.GenerateScenarioRequest(assignment_id=str(self.assignment_out))
        with self.assertRaises(HTTPException) as ctx:
            await self._generate(body)
        self.assertEqual(ctx.exception.status_code, 404)
        # And crucially: no credits were taken on the rejected path.
        self.assertEqual(await self._credits(), 80)


if __name__ == "__main__":
    unittest.main()
