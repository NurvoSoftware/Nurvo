"""Regression tests for session ownership persistence.

``save_completed_session`` used to write a literal ``None`` into
``game_sessions.user_id``, so a finished game was never linked to the nurse who
played (and paid 30 credits for) it. Every per-user query — score history, class
leaderboards, homework completion — joins on that column, so it silently returned
nothing. These tests lock in that the authenticated identity captured at
``/scenario/generate`` reaches the database as a real ``uuid.UUID``.

They also lock in that a persist failure is logged *with its traceback*: the bare
``log.error`` that used to sit in the ``except`` is what let the bug survive
unnoticed from the day the module was written.
"""

import logging
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

import persist
from main import app
from models.chat import GameSession
from models.scenario import (
    ClinicalContext,
    CorrectAnswers,
    FamilyMember,
    PainDetails,
    PatientProfile,
    Scenario,
    VitalSigns,
)
from models.score import DimensionScores, ScoreResult
from routers.deps import get_current_user

_GAME_SESSIONS_INSERT = "INSERT INTO public.game_sessions"


class _AsyncCtx:
    """Minimal async context manager standing in for asyncpg's acquire()/transaction()."""

    def __init__(self, value: object = None) -> None:
        self._value = value

    async def __aenter__(self) -> object:
        return self._value

    async def __aexit__(self, *exc: object) -> bool:
        return False


class _FakeConn:
    def __init__(self) -> None:
        self.calls: list[tuple[str, tuple]] = []

    def transaction(self) -> _AsyncCtx:
        return _AsyncCtx()

    async def execute(self, sql: str, *args: object) -> None:
        self.calls.append((sql, args))


class _FakePool:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    def acquire(self) -> _AsyncCtx:
        return _AsyncCtx(self._conn)


def _make_session(
    session_id: str, user_id: str | None, assignment_id: str | None = None
) -> GameSession:
    return GameSession(
        session_id=session_id,
        user_id=user_id,
        assignment_id=assignment_id,
        scenario_data={
            "time_limit_seconds": 480,
            "patient_profile": {
                "name": "王小明",
                "age": 68,
                "gender": "男",
                "diagnosis": "術後疼痛",
                "medications": [],
                "medical_history": [],
                "allergies": [],
            },
            "pain_details": {
                "location": "腹部",
                "severity": 7,
                "type": "刺痛",
                "duration": "2 小時",
                "onset": "手術後",
                "aggravating_factors": [],
                "relieving_factors": [],
                "associated_symptoms": [],
            },
            "communication_challenges": [],
            "correct_answers": {},
            "family_members": [],
        },
        start_time=datetime.now(timezone.utc),
        patient_system_prompt="patient prompt",
        family_system_prompts=[],
    )


def _make_score(session_id: str) -> ScoreResult:
    return ScoreResult(
        session_id=session_id,
        overall_score=80,
        level_label="良好",
        dimension_scores=DimensionScores(
            empathy=16,
            guided_questioning=16,
            family_calming=16,
            info_gathering=16,
            response_fluency=16,
        ),
        strengths=[],
        improvements=[],
        key_moments=[],
    )


class PersistUserIdTest(unittest.IsolatedAsyncioTestCase):
    def _game_sessions_args(self, conn: _FakeConn) -> tuple:
        for sql, args in conn.calls:
            if _GAME_SESSIONS_INSERT in sql:
                return args
        self.fail("no INSERT INTO public.game_sessions was executed")

    async def test_authenticated_user_id_is_written_as_uuid(self) -> None:
        session_id = str(uuid.uuid4())
        user_id = str(uuid.uuid4())
        conn = _FakeConn()

        with patch.object(persist, "get_pool", return_value=_FakePool(conn)):
            await persist.save_completed_session(
                _make_session(session_id, user_id), _make_score(session_id)
            )

        args = self._game_sessions_args(conn)
        # $2 is user_id — asyncpg will not coerce a str into a uuid column.
        self.assertEqual(args[1], uuid.UUID(user_id))
        self.assertIsInstance(args[1], uuid.UUID)

    async def test_session_without_user_id_still_persists_as_null(self) -> None:
        """Legacy in-memory sessions created before the fix carry no owner."""
        session_id = str(uuid.uuid4())
        conn = _FakeConn()

        with patch.object(persist, "get_pool", return_value=_FakePool(conn)):
            await persist.save_completed_session(
                _make_session(session_id, None), _make_score(session_id)
            )

        self.assertIsNone(self._game_sessions_args(conn)[1])

    async def test_assignment_id_is_written_as_uuid(self) -> None:
        session_id = str(uuid.uuid4())
        assignment_id = str(uuid.uuid4())
        conn = _FakeConn()

        with patch.object(persist, "get_pool", return_value=_FakePool(conn)):
            await persist.save_completed_session(
                _make_session(session_id, str(uuid.uuid4()), assignment_id),
                _make_score(session_id),
            )

        # $3 is assignment_id, right after id ($1) and user_id ($2).
        self.assertEqual(self._game_sessions_args(conn)[2], uuid.UUID(assignment_id))

    async def test_free_practice_has_null_assignment_id(self) -> None:
        session_id = str(uuid.uuid4())
        conn = _FakeConn()

        with patch.object(persist, "get_pool", return_value=_FakePool(conn)):
            await persist.save_completed_session(
                _make_session(session_id, str(uuid.uuid4())), _make_score(session_id)
            )

        self.assertIsNone(self._game_sessions_args(conn)[2])


class _FakeCreditsConn:
    """Stands in for the credits UPDATE ... RETURNING credits in /scenario/generate."""

    async def fetchrow(self, sql: str, *args: object) -> dict:
        return {"credits": 50}


class _FakeCreditsPool:
    def acquire(self) -> _AsyncCtx:
        return _AsyncCtx(_FakeCreditsConn())


def _valid_scenario() -> Scenario:
    """Satisfies the Scenario validators: exactly 3 family members, at least one
    sharing the patient's surname, and gendered names matching their relationship."""
    return Scenario(
        patient_profile=PatientProfile(
            name="王大明",
            age=68,
            gender="男",
            diagnosis="術後疼痛",
            medications=[],
            medical_history=[],
            allergies=[],
        ),
        pain_details=PainDetails(
            location="腹部",
            severity=7,
            type="刺痛",
            duration="2 小時",
            onset="手術後",
            aggravating_factors=[],
            relieving_factors=[],
            associated_symptoms=[],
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
            FamilyMember(
                name="王小美",
                gender="女",
                relationship="女兒",
                personality="焦慮",
                emotional_state="擔心",
                interjection_triggers=[],
            ),
            FamilyMember(
                name="王志強",
                gender="男",
                relationship="兒子",
                personality="理性",
                emotional_state="冷靜",
                interjection_triggers=[],
            ),
            FamilyMember(
                name="李秀琴",
                gender="女",
                relationship="妻子",
                personality="溫和",
                emotional_state="疲憊",
                interjection_triggers=[],
            ),
        ],
        communication_challenges=[],
        correct_answers=CorrectAnswers(
            expected_info_gathered=[],
            ideal_empathy_phrases=[],
            ideal_questioning_sequence=[],
            family_calming_strategies=[],
        ),
    )


class ScenarioGenerateBindsOwnerTest(unittest.TestCase):
    """The seam: /scenario/generate knows who paid, and must hand that identity to
    the GameSession so it survives all the way to persist."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_generate_stores_authenticated_user_on_session(self) -> None:
        user_id = str(uuid.uuid4())
        session_id = str(uuid.uuid4())
        captured: list[GameSession] = []

        app.dependency_overrides[get_current_user] = lambda: {
            "id": user_id,
            "email": "nurse@example.com",
            "name": "測試護理師",
            "picture_url": None,
            "credits": 80,
        }

        async def _fake_generate(difficulty: str, topic: str | None = None) -> tuple[str, Scenario]:
            return session_id, _valid_scenario()

        with (
            patch("routers.scenario.get_pool", return_value=_FakeCreditsPool()),
            patch("routers.scenario.generate_scenario", side_effect=_fake_generate),
            patch("routers.scenario.create_session", side_effect=captured.append),
        ):
            response = TestClient(app).post(
                "/api/scenario/generate", json={"difficulty": "medium"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].user_id, user_id)


class PersistFailureLoggingTest(unittest.IsolatedAsyncioTestCase):
    async def test_failure_is_logged_with_traceback(self) -> None:
        session_id = str(uuid.uuid4())

        def _boom() -> None:
            raise RuntimeError("pool exploded")

        with patch.object(persist, "get_pool", side_effect=_boom):
            with self.assertLogs(persist.log, level=logging.ERROR) as captured:
                await persist.save_completed_session(
                    _make_session(session_id, str(uuid.uuid4())), _make_score(session_id)
                )

        # log.exception attaches exc_info; log.error does not. Without the traceback
        # a persist failure is invisible, which is how the user_id bug survived.
        self.assertIsNotNone(captured.records[0].exc_info)


if __name__ == "__main__":
    unittest.main()
