"""Family emotion: JSE behaviour in a nurse sentence moves each relative's score.

The rules are pure functions; the reading (one small-model call) is faked here.
"""

import asyncio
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
    apply_signal,
    initial_scores,
    interjection_gap,
    judge_nurse_message,
)


NO_SIGNAL = {factor: "none" for factor in FACTORS}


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

    async def test_model_error_is_a_failed_reading(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(_FakeCompletions(error=RuntimeError("timeout")))
        self.assertIsNone(signal)

    async def test_reading_is_not_retried(self) -> None:
        # The SDK retries timeouts twice by default, which would triple the wait.
        self.assertEqual(family_emotion._client.max_retries, 0)

    async def test_slow_reading_is_cut_off(self) -> None:
        class _Hanging:
            async def create(self, **_kwargs):
                await asyncio.sleep(5)

        original_client, original_timeout = family_emotion._client, family_emotion._JUDGE_TIMEOUT_SECONDS
        family_emotion._client = _fake_client(_Hanging())
        family_emotion._JUDGE_TIMEOUT_SECONDS = 0.05
        try:
            with self.assertLogs(family_emotion.logger, level="WARNING"):
                signal = await asyncio.wait_for(family_emotion.judge_nurse_message([], "嗯", "patient"), 2)
        finally:
            family_emotion._client = original_client
            family_emotion._JUDGE_TIMEOUT_SECONDS = original_timeout
        self.assertIsNone(signal)

    async def test_bad_json_is_a_failed_reading(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(_FakeCompletions("not json"))
        self.assertIsNone(signal)

    async def test_non_object_json_is_a_failed_reading(self) -> None:
        with self.assertLogs(family_emotion.logger, level="WARNING") as logs:
            signal = await self._judge(_FakeCompletions('["護理師說的話"]'))
        self.assertIsNone(signal)
        self.assertNotIn("護理師說的話", "\n".join(logs.output))

    async def test_label_that_is_not_text_counts_as_none(self) -> None:
        completions = _FakeCompletions(
            json.dumps(
                {
                    "perspective_taking": {"label": "positive"},
                    "compassionate_care": ["negative"],
                    "standing_in_shoes": "positive",
                }
            )
        )
        with self.assertLogs(family_emotion.logger, level="WARNING"):
            signal = await self._judge(completions)
        self.assertEqual(signal, _signal(standing_in_shoes="positive"))

    async def test_warning_never_repeats_what_the_model_wrote(self) -> None:
        # The model's output can echo the nurse's sentence, which must stay out of the log.
        completions = _FakeCompletions(json.dumps({"perspective_taking": "negative：護理師說的話"}))
        with self.assertLogs(family_emotion.logger, level="WARNING") as logs:
            await self._judge(completions)
        self.assertNotIn("護理師說的話", "\n".join(logs.output))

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

    async def test_calm_relative_is_passed_over_for_the_next_one(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([2, 8, 8])
        session.conversation_history = [_message("nurse", "a")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 1))
        self.assertEqual(len(completions.calls), 1)
        self.assertEqual(session.last_interjecting_family_index, 1)

    async def test_all_calm_relatives_make_no_model_call(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([2, 1, 0])
        session.conversation_history = [_message("nurse", c) for c in "abcd"]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("", False, -1))
        self.assertEqual(completions.calls, [])

    async def test_waiting_relative_does_not_hold_back_an_agitated_one(self) -> None:
        # family_0 (level 2) must wait three sentences; family_1 (level 5) only one.
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([4, 9, 9])
        session.last_interjecting_family_index = 2
        session.conversation_history = [_message("nurse", "a")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 1))
        self.assertIn("5/5", completions.calls[0]["messages"][0]["content"])

    async def test_only_agitated_relative_is_asked_every_sentence(self) -> None:
        completions = _FakeCompletions("NO")
        session = _session([2, 9, 2])
        asked: list[int] = []
        for content in "abc":
            session.conversation_history.append(_message("nurse", content))
            await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
            asked.append(session.last_interjecting_family_index)
        self.assertEqual(asked, [1, 1, 1])
        self.assertEqual(len(completions.calls), 3)

    async def test_agitated_candidate_may_interject_after_one_sentence(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([8, 8, 8])
        session.conversation_history = [_message("nurse", "a")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 0))
        self.assertIn("4/5", completions.calls[0]["messages"][0]["content"])

    async def test_level_two_candidate_waits_for_three_sentences(self) -> None:
        completions = _FakeCompletions("YES\n到底怎麼了")
        session = _session([4, 4, 4])
        session.conversation_history = [_message("nurse", "a"), _message("nurse", "b")]
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("", False, -1))
        self.assertEqual(completions.calls, [])
        self.assertEqual(session.last_interjecting_family_index, -1)

        session.conversation_history.append(_message("nurse", "c"))
        result = await self._run(lambda: conversation_engine.maybe_family_interjection(session), completions)
        self.assertEqual(result, ("到底怎麼了", True, 0))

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
