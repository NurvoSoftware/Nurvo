"""Dual-track scoring: ISBAR (record, 5 x 0-20) and Jefferson empathy (dialogue, 3 x 1-5).

The rubric and output schema are the researcher's (1208 handbook). These tests lock
in what the study relies on: totals are the server's sum, never the model's; an
out-of-range score fails rather than being clamped into a fabricated data point;
fabrication flags survive; and the model sees the scenario, the dialogue and the
record as three labelled blocks.
"""

import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from models.chat import ChatMessage, GameSession
from prompts.scoring import SCORING_SYSTEM_PROMPT, build_scoring_user_message
from services import scoring_engine


def _isbar_item(score: int) -> dict:
    return {"score": score, "evidence_quotes": ["引述"], "missing_elements": [], "feedback": "回饋"}


def _jse_item(score: int) -> dict:
    return {"score": score, "positive_quotes": ["好"], "negative_quotes": [], "feedback": "回饋"}


def _payload(**overrides: object) -> dict:
    payload = {
        "isbar_evaluation": {
            "I": _isbar_item(16),
            "S": _isbar_item(16),
            "B": _isbar_item(13),
            "A": _isbar_item(14),
            "R": _isbar_item(11),
            "total_score": 99,  # wrong on purpose: the server must not trust it
            "hallucination_flags": [],
        },
        "jse_evaluation": {
            "perspective_taking": _jse_item(3),
            "compassionate_care": _jse_item(3),
            "standing_in_shoes": _jse_item(3),
            "total_score": 2,  # also wrong
        },
        "overall_coaching_summary": {
            "strengths": "有量測生命徵象並提供保暖",
            "actionable_improvements": "回應家屬對手術延期的擔憂",
        },
    }
    payload.update(overrides)
    return payload


def _completion(payload: dict) -> SimpleNamespace:
    message = SimpleNamespace(content=json.dumps(payload, ensure_ascii=False))
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _session() -> GameSession:
    now = datetime.now(timezone.utc)
    return GameSession(
        session_id="s-1",
        scenario_data={
            "patient_profile": {
                "name": "林美華",
                "age": 54,
                "gender": "女",
                "diagnosis": "急性膽囊炎",
                "medications": ["口服降血糖藥"],
                "medical_history": ["第二型糖尿病"],
                "allergies": [],
            },
            "pain_details": {"location": "右上腹", "severity": 7, "type": "絞痛"},
            "clinical_context": {
                "scenario_title": "術前急性發燒",
                "ward": "6A",
                "bed": "05-1",
                "hospital_day": "住院第 2 天",
                "event": "右上腹絞痛加劇伴隨畏寒發抖",
                "event_time": "20 分鐘前",
                "vital_signs": {
                    "temperature_c": 38.6,
                    "heart_rate": 104,
                    "respiratory_rate": 20,
                    "systolic_bp": 138,
                    "diastolic_bp": 84,
                    "spo2": 97,
                },
                "key_findings": ["床邊血糖 196 mg/dL"],
            },
            "family_members": [{"name": "林雅婷", "relationship": "女兒"}],
            "correct_answers": {},
            "patient_record": {"content": "6A 05-1 床林美華，54 歲女性。"},
        },
        conversation_history=[
            ChatMessage(id="m1", sender="nurse", content="林小姐你好", timestamp=now, elapsed_seconds=5),
            ChatMessage(id="m2", sender="patient", content="我好痛", timestamp=now, elapsed_seconds=9),
            ChatMessage(id="m3", sender="family_0", content="會不會不能開刀？", timestamp=now, elapsed_seconds=14),
        ],
        start_time=now,
    )


async def _evaluate(payload: dict) -> tuple[object, AsyncMock]:
    create = AsyncMock(return_value=_completion(payload))
    with patch.object(scoring_engine._client.chat.completions, "create", create):
        result = await scoring_engine.evaluate_session(_session())
    return result, create


class ScoreParsingTest(unittest.IsolatedAsyncioTestCase):
    async def test_totals_are_recomputed_by_the_server(self) -> None:
        result, _ = await _evaluate(_payload())

        self.assertEqual(result.isbar_evaluation.total_score, 70)
        self.assertEqual(result.jse_evaluation.total_score, 9)
        # overall_score is the ISBAR total, so class leaderboards keep working.
        self.assertEqual(result.overall_score, 70)
        self.assertEqual(result.level_label, "良好")

    async def test_items_quotes_and_coaching_reach_the_result(self) -> None:
        result, _ = await _evaluate(_payload())

        self.assertEqual(result.isbar_evaluation.B.score, 13)
        self.assertEqual(result.jse_evaluation.compassionate_care.positive_quotes, ["好"])
        self.assertEqual(result.coaching_summary.strengths, "有量測生命徵象並提供保暖")
        self.assertIsNone(result.dimension_scores)

    async def test_hallucination_flags_survive(self) -> None:
        payload = _payload()
        payload["isbar_evaluation"]["hallucination_flags"] = ["對 Aspirin 過敏（對話未提及）"]

        result, _ = await _evaluate(payload)

        self.assertEqual(result.isbar_evaluation.hallucination_flags, ["對 Aspirin 過敏（對話未提及）"])

    async def test_out_of_range_isbar_item_fails_instead_of_clamping(self) -> None:
        payload = _payload()
        payload["isbar_evaluation"]["A"] = _isbar_item(25)

        with self.assertRaises(HTTPException) as ctx:
            await _evaluate(payload)
        self.assertEqual(ctx.exception.status_code, 502)

    async def test_jse_item_below_one_fails(self) -> None:
        payload = _payload()
        payload["jse_evaluation"]["perspective_taking"] = _jse_item(0)

        with self.assertRaises(HTTPException):
            await _evaluate(payload)

    async def test_missing_track_fails(self) -> None:
        payload = _payload()
        del payload["jse_evaluation"]

        with self.assertRaises(HTTPException):
            await _evaluate(payload)

    async def test_call_uses_researcher_prompt_low_temperature_and_json_mode(self) -> None:
        _, create = await _evaluate(_payload())

        kwargs = create.call_args.kwargs
        self.assertEqual(kwargs["messages"][0], {"role": "system", "content": SCORING_SYSTEM_PROMPT})
        self.assertLessEqual(kwargs["temperature"], 0.2)
        self.assertEqual(kwargs["response_format"], {"type": "json_object"})


class ScoringPromptTest(unittest.TestCase):
    def test_system_prompt_is_the_researchers_rubric(self) -> None:
        for marker in (
            "# Critical Guardrails",
            "hallucination_flags",
            "### 1. I：Identification 身分確認（0–20 分）",
            "### 3. 設身處地 Standing in the Patient's Shoes（1–5 分）",
            '"overall_coaching_summary"',
        ):
            self.assertIn(marker, SCORING_SYSTEM_PROMPT)

    def test_user_message_has_three_labelled_blocks(self) -> None:
        msg = build_scoring_user_message(_session())

        scenario_at = msg.index("【情境設定】")
        dialogue_at = msg.index("【護病完整對話紀錄】")
        record_at = msg.index("【學習者提交之 ISBAR 交班紀錄】")
        self.assertLess(scenario_at, dialogue_at)
        self.assertLess(dialogue_at, record_at)

        # The scenario block is the anti-hallucination baseline: it must carry the facts.
        for fact in ("6A", "05-1", "38.6", "138/84", "第二型糖尿病", "20 分鐘前", "196 mg/dL"):
            self.assertIn(fact, msg[scenario_at:dialogue_at])
        # Speakers are named, so quotes in the report read naturally.
        self.assertIn("護理師：林小姐你好", msg)
        self.assertIn("林美華（病患）：我好痛", msg)
        self.assertIn("林雅婷（女兒）：會不會不能開刀？", msg)
        self.assertIn("6A 05-1 床林美華，54 歲女性。", msg[record_at:])

    def test_missing_record_is_stated_not_blank(self) -> None:
        session = _session()
        del session.scenario_data["patient_record"]

        msg = build_scoring_user_message(session)

        self.assertIn("（學習者未提交交班紀錄）", msg)


if __name__ == "__main__":
    unittest.main()
