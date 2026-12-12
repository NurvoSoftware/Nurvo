"""Family emotion: JSE behaviour in a nurse sentence moves each relative's score.

The rules are pure functions; the reading (one small-model call) is faked here.
"""

import json
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from models.chat import ChatMessage, GameSession
from prompts.empathy_signal import (
    EMPATHY_SIGNAL_SYSTEM_PROMPT,
    FACTORS,
    JSE_INDICATORS,
    build_empathy_signal_user_message,
)
from prompts.family_conversation import current_family_prompt, emotion_level
from prompts.proactive_speech import build_proactive_decision_prompt
from prompts.scoring import SCORING_SYSTEM_PROMPT
from services import conversation_engine, family_emotion
from services.family_emotion import (
    NO_SIGNAL,
    apply_signal,
    initial_scores,
    interjection_gap,
    judge_nurse_message,
)


def _signal(**factors: str) -> dict[str, str]:
    return {**NO_SIGNAL, **factors}


class _FakeCompletions:
    def __init__(self, content: str | None = None, error: Exception | None = None) -> None:
        self._content = content
        self._error = error
        self.calls: list[dict[str, object]] = []

    async def create(self, **kwargs: object) -> object:
        self.calls.append(kwargs)
        if self._error:
            raise self._error
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self._content))],
        )


def _fake_client(completions: _FakeCompletions) -> SimpleNamespace:
    return SimpleNamespace(chat=SimpleNamespace(completions=completions))


def _message(sender: str, content: str) -> ChatMessage:
    return ChatMessage(
        id=f"{sender}-{content}",
        sender=sender,
        content=content,
        timestamp=datetime.now(timezone.utc),
        elapsed_seconds=0,
    )


def _session(scores: list[int] | None = None) -> GameSession:
    return GameSession(
        session_id="s1",
        scenario_data={"patient_profile": {"gender": "女"}, "family_members": []},
        start_time=datetime.now(timezone.utc),
        patient_system_prompt="patient prompt",
        family_system_prompts=["family 0", "family 1", "family 2"],
        family_emotion=scores or [],
    )


class StartScoreTest(unittest.TestCase):
    def test_start_score_follows_difficulty(self) -> None:
        self.assertEqual(initial_scores("easy", 3), [4, 4, 4])
        self.assertEqual(initial_scores("medium", 3), [6, 6, 6])
        self.assertEqual(initial_scores("hard", 3), [8, 8, 8])

    def test_unknown_difficulty_starts_as_medium(self) -> None:
        self.assertEqual(initial_scores("nightmare", 2), [6, 6])

    def test_every_two_points_is_one_level(self) -> None:
        levels = [emotion_level(score) for score in range(11)]
        self.assertEqual(levels, [1, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5])


class ApplySignalTest(unittest.TestCase):
    def test_one_positive_factor_calms_the_addressed_relative_by_one(self) -> None:
        scores = apply_signal([8, 8, 8], "family_1", _signal(compassionate_care="positive"))
        self.assertEqual(scores, [8, 7, 8])

    def test_each_positive_factor_counts(self) -> None:
        signal = _signal(perspective_taking="positive", standing_in_shoes="positive")
        self.assertEqual(apply_signal([8, 8, 8], "family_0", signal), [6, 8, 8])

    def test_all_three_factors_count(self) -> None:
        signal = {factor: "positive" for factor in FACTORS}
        self.assertEqual(apply_signal([8, 8, 8], "family_2", signal), [8, 8, 5])

    def test_negative_factor_upsets_the_addressed_relative(self) -> None:
        scores = apply_signal([6, 6, 6], "family_0", _signal(compassionate_care="negative"))
        self.assertEqual(scores, [7, 6, 6])

    def test_positive_and_negative_cancel(self) -> None:
        signal = _signal(compassionate_care="positive", perspective_taking="negative")
        self.assertEqual(apply_signal([6, 6, 6], "family_0", signal), [6, 6, 6])

    def test_coldness_to_the_patient_upsets_every_relative(self) -> None:
        signal = _signal(compassionate_care="negative", standing_in_shoes="negative")
        self.assertEqual(apply_signal([4, 6, 8], "patient", signal), [6, 8, 10])

    def test_empathy_to_the_patient_does_not_calm_relatives(self) -> None:
        signal = {factor: "positive" for factor in FACTORS}
        self.assertEqual(apply_signal([8, 8, 8], "patient", signal), [8, 8, 8])

    def test_no_signal_changes_nothing(self) -> None:
        self.assertEqual(apply_signal([8, 8, 8], "family_0", NO_SIGNAL), [8, 8, 8])

    def test_score_is_clamped(self) -> None:
        calm = {factor: "positive" for factor in FACTORS}
        cold = {factor: "negative" for factor in FACTORS}
        self.assertEqual(apply_signal([1, 5, 5], "family_0", calm), [0, 5, 5])
        self.assertEqual(apply_signal([9, 5, 5], "family_0", cold), [10, 5, 5])

    def test_input_list_is_not_mutated(self) -> None:
        scores = [8, 8, 8]
        apply_signal(scores, "family_0", _signal(compassionate_care="positive"))
        self.assertEqual(scores, [8, 8, 8])

    def test_unknown_family_index_changes_nothing(self) -> None:
        signal = _signal(compassionate_care="negative")
        self.assertEqual(apply_signal([8, 8], "family_2", signal), [8, 8])


class InterjectionGapTest(unittest.TestCase):
    def test_gap_by_level(self) -> None:
        self.assertIsNone(interjection_gap(1))
        self.assertEqual(interjection_gap(2), 3)
        self.assertEqual(interjection_gap(3), 2)
        self.assertEqual(interjection_gap(4), 1)
        self.assertEqual(interjection_gap(5), 1)


class ReadingPromptTest(unittest.TestCase):
    def test_every_indicator_is_quoted_from_the_scoring_rubric(self) -> None:
        self.assertEqual(set(JSE_INDICATORS), set(FACTORS))
        for factor in FACTORS:
            positive, negative = JSE_INDICATORS[factor]
            self.assertIn(positive, SCORING_SYSTEM_PROMPT)
            self.assertIn(negative, SCORING_SYSTEM_PROMPT)
            self.assertIn(positive, EMPATHY_SIGNAL_SYSTEM_PROMPT)
            self.assertIn(negative, EMPATHY_SIGNAL_SYSTEM_PROMPT)

    def test_user_message_separates_context_from_the_sentence_being_read(self) -> None:
        history = [_message("nurse", "您好"), _message("family_1", "到底要等多久！")]
        text = build_empathy_signal_user_message(history, "我看得出來您很著急。", "family_1")
        self.assertIn("護理師：您好", text)
        self.assertIn("家屬2：到底要等多久！", text)
        self.assertIn("對象：家屬2", text)
        self.assertTrue(text.rstrip().endswith("我看得出來您很著急。"))

    def test_only_recent_history_is_sent(self) -> None:
        history = [_message("nurse", f"第{i}句") for i in range(10)]
        text = build_empathy_signal_user_message(history, "最新", "patient")
        self.assertNotIn("第3句", text)
        self.assertIn("第4句", text)
        self.assertIn("對象：病患", text)


class JudgeTest(unittest.IsolatedAsyncioTestCase):
    async def _judge(self, completions: _FakeCompletions) -> dict[str, str]:
        original = family_emotion._client
        family_emotion._client = _fake_client(completions)
        try:
            return await judge_nurse_message([], "我看得出來您很著急。", "family_0")
        finally:
            family_emotion._client = original

    async def test_reads_the_three_factors(self) -> None:
        completions = _FakeCompletions(
            json.dumps(
                {
                    "perspective_taking": "none",
                    "compassionate_care": "positive",
                    "standing_in_shoes": "negative",
                }
            )
        )
        signal = await self._judge(completions)
        self.assertEqual(
            signal,
            {
                "perspective_taking": "none",
                "compassionate_care": "positive",
                "standing_in_shoes": "negative",
            },
        )

    async def test_call_is_deterministic_json_on_the_small_model(self) -> None:
        completions = _FakeCompletions(json.dumps(NO_SIGNAL))
        await self._judge(completions)
        call = completions.calls[0]
        self.assertEqual(call["model"], family_emotion.OPENAI_CONVERSATION_MODEL)
        self.assertEqual(call["temperature"], 0)
        self.assertEqual(call["response_format"], {"type": "json_object"})
        self.assertEqual(call["messages"][0], {"role": "system", "content": EMPATHY_SIGNAL_SYSTEM_PROMPT})
        self.assertIn("我看得出來您很著急。", call["messages"][1]["content"])

    async def test_model_error_is_no_signal(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(_FakeCompletions(error=RuntimeError("timeout")))
        self.assertEqual(signal, NO_SIGNAL)

    async def test_bad_json_is_no_signal(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(_FakeCompletions("not json"))
        self.assertEqual(signal, NO_SIGNAL)

    async def test_non_object_json_is_no_signal(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(_FakeCompletions('["positive"]'))
        self.assertEqual(signal, NO_SIGNAL)

    async def test_unknown_label_counts_as_none_and_is_logged(self) -> None:
        completions = _FakeCompletions(
            json.dumps({"perspective_taking": "very positive", "compassionate_care": "positive"})
        )
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(completions)
        self.assertEqual(signal, _signal(compassionate_care="positive"))


class FamilyPromptTest(unittest.TestCase):
    def test_level_is_appended_to_the_stored_prompt(self) -> None:
        prompt = current_family_prompt(_session([8, 2, 10]), 0)
        self.assertTrue(prompt.startswith("family 0"))
        self.assertIn("4/5", prompt)
        self.assertIn("1/5", current_family_prompt(_session([8, 2, 10]), 1))
        self.assertIn("5/5", current_family_prompt(_session([8, 2, 10]), 2))

    def test_without_emotion_state_the_prompt_is_unchanged(self) -> None:
        self.assertEqual(current_family_prompt(_session(), 1), "family 1")

    def test_idle_speech_prompt_carries_the_level(self) -> None:
        self.assertIn("4/5", build_proactive_decision_prompt(_session([8, 8, 8]), 0))
        self.assertNotIn("/5", build_proactive_decision_prompt(_session(), 0))


class EngineUsesLevelTest(unittest.IsolatedAsyncioTestCase):
    async def _run(self, coro_factory, completions: _FakeCompletions):
        original = conversation_engine._client
        conversation_engine._client = _fake_client(completions)
        try:
            return await coro_factory()
        finally:
            conversation_engine._client = original

    async def test_family_reply_is_generated_with_the_level(self) -> None:
        completions = _FakeCompletions("好，謝謝你")
        session = _session([2, 8, 8])
        await self._run(
            lambda: conversation_engine.get_npc_response(session, "您辛苦了", "family_0"), completions
        )
        self.assertIn("1/5", completions.calls[0]["messages"][0]["content"])

    async def test_calm_candidate_is_skipped_without_a_model_call(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([2, 8, 8])
        session.conversation_history = [_message("nurse", "a"), _message("nurse", "b")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("", False, -1))
        self.assertEqual(completions.calls, [])
        # The turn still passes, or a calm relative would block the others for good.
        self.assertEqual(session.last_interjecting_family_index, 0)

    async def test_agitated_candidate_may_interject_after_one_sentence(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([8, 8, 8])
        session.conversation_history = [_message("nurse", "a")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 0))
        self.assertIn("4/5", completions.calls[0]["messages"][0]["content"])

    async def test_level_two_candidate_waits_for_three_sentences(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([4, 8, 8])
        session.conversation_history = [_message("nurse", "a"), _message("nurse", "b")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("", False, -1))
        self.assertEqual(session.last_interjecting_family_index, -1)

    async def test_without_emotion_state_the_gap_stays_two(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session()
        session.conversation_history = [_message("nurse", "a")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("", False, -1))
        self.assertEqual(completions.calls, [])
        self.assertEqual(session.last_interjecting_family_index, -1)

        session.conversation_history.append(_message("nurse", "b"))
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 0))
        self.assertEqual(completions.calls[0]["messages"][0]["content"], "family 0")


if __name__ == "__main__":
    unittest.main()
