"""Family emotion at the edges: start scores at generation, updates in the chat socket."""

import asyncio
import json
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from main import app
from models.chat import GameSession
from routers import chat as chat_router
from routers import scenario as scenario_router
from routers.deps import get_current_user
from session_store import create_session, delete_session, get_session
from tests.test_family_emotion import NO_SIGNAL
from tests.test_no_credits import _scenario

_COLD = {**NO_SIGNAL, "compassionate_care": "negative"}
_WARM = {**NO_SIGNAL, "compassionate_care": "positive", "perspective_taking": "positive"}


class StartScoresAtGenerationTest(unittest.TestCase):
    def setUp(self) -> None:
        app.dependency_overrides[get_current_user] = lambda: {"id": str(uuid.uuid4())}
        self.client = TestClient(app)
        self.session_id = f"emotion-{uuid.uuid4()}"

    def tearDown(self) -> None:
        app.dependency_overrides.clear()
        delete_session(self.session_id)

    def _generate(self, difficulty: str) -> dict:
        generate = AsyncMock(return_value=(self.session_id, _scenario()))
        with patch.object(scenario_router, "generate_scenario", generate):
            res = self.client.post("/api/scenario/generate", json={"difficulty": difficulty})
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_hard_scenario_starts_every_relative_at_eight(self) -> None:
        self._generate("hard")
        self.assertEqual(get_session(self.session_id).family_emotion, [8, 8, 8])

    def test_easy_scenario_starts_every_relative_at_four(self) -> None:
        self._generate("easy")
        self.assertEqual(get_session(self.session_id).family_emotion, [4, 4, 4])

    def test_scores_are_not_sent_to_the_client(self) -> None:
        body = self._generate("hard")
        self.assertNotIn("family_emotion", json.dumps(body))

    def test_switch_off_leaves_the_session_without_scores(self) -> None:
        with patch.object(scenario_router, "FAMILY_EMOTION_ENABLED", False):
            self._generate("hard")
        self.assertEqual(get_session(self.session_id).family_emotion, [])


class _ChatSessionCase(unittest.TestCase):
    """A live session with scores; no tests of its own."""

    def setUp(self) -> None:
        self.client = TestClient(app)
        self.session_id = f"emotion-chat-{uuid.uuid4()}"

    def tearDown(self) -> None:
        delete_session(self.session_id)

    def _create(self, scores: list[int]) -> None:
        create_session(
            GameSession(
                session_id=self.session_id,
                scenario_data={"patient_profile": {"gender": "女"}, "family_members": []},
                start_time=datetime.now(timezone.utc),
                patient_system_prompt="patient prompt",
                family_system_prompts=["family 0", "family 1", "family 2"],
                family_emotion=scores,
            ),
        )


class ChatUpdatesEmotionTest(_ChatSessionCase):
    def _say(self, content: str, target: str, *, judge, reply, interjection=None) -> list[dict]:
        """Send one nurse sentence; return the messages up to and including the reply or error."""
        received: list[dict] = []
        with (
            patch.object(chat_router, "judge_nurse_message", judge),
            patch.object(chat_router, "get_npc_response", reply),
            patch.object(chat_router, "get_npc_audio", AsyncMock(return_value="audio")),
            patch.object(
                chat_router,
                "maybe_family_interjection",
                interjection or AsyncMock(return_value=("", False, -1)),
            ),
        ):
            with self.client.websocket_connect(f"/api/chat/{self.session_id}") as ws:
                ws.receive_json()  # timer_update
                ws.send_text(
                    json.dumps({"type": "nurse_message", "content": content, "target": target}, ensure_ascii=False)
                )
                while True:
                    message = ws.receive_json()
                    received.append(message)
                    if message["type"] in ("npc_message", "error"):
                        break
        return received

    def test_cold_sentence_to_the_patient_raises_every_relative(self) -> None:
        self._create([6, 6, 6])
        judge = AsyncMock(return_value=_COLD)
        self._say("規定就是這樣，請配合。", "patient", judge=judge, reply=AsyncMock(return_value=("好痛", "patient")))

        self.assertEqual(get_session(self.session_id).family_emotion, [7, 7, 7])
        history, sentence, target = judge.await_args.args
        self.assertEqual((sentence, target), ("規定就是這樣，請配合。", "patient"))
        # The sentence being read is not part of its own context.
        self.assertEqual(history, [])

    def test_reply_from_a_relative_already_reflects_the_sentence(self) -> None:
        self._create([8, 8, 8])
        seen: list[list[int]] = []

        async def reply(session: GameSession, _content: str, target: str) -> tuple[str, str]:
            seen.append(list(session.family_emotion))
            return "謝謝你", target

        self._say("我看得出來您很著急，您最擔心的是什麼？", "family_1", judge=AsyncMock(return_value=_WARM), reply=reply)

        self.assertEqual(seen, [[8, 6, 8]])
        self.assertEqual(get_session(self.session_id).family_emotion, [8, 6, 8])

    def test_interjection_check_already_sees_the_new_scores(self) -> None:
        self._create([6, 6, 6])
        seen: list[list[int]] = []

        async def interjection(session: GameSession) -> tuple[str, bool, int]:
            seen.append(list(session.family_emotion))
            return "", False, -1

        self._say("規定就是這樣，請配合。", "patient", judge=AsyncMock(return_value=_COLD),
                  reply=AsyncMock(return_value=("好痛", "patient")), interjection=interjection)

        self.assertEqual(seen, [[7, 7, 7]])

    def test_patient_reply_does_not_wait_for_the_reading_to_start(self) -> None:
        # The reply only returns once the reading is under way: serial code would hang here.
        self._create([6, 6, 6])
        reading_started: list[bool] = []

        async def judge(_history, _sentence, _target) -> dict[str, str]:
            reading_started.append(True)
            return _COLD

        async def reply(_session: GameSession, _content: str, target: str) -> tuple[str, str]:
            for _ in range(100):
                if reading_started:
                    return "好痛", target
                await asyncio.sleep(0.01)
            raise AssertionError("the reading did not run alongside the patient's reply")

        received = self._say("規定就是這樣，請配合。", "patient", judge=judge, reply=reply)

        self.assertEqual(received[-1]["type"], "npc_message")

    def test_sentence_to_a_relative_does_not_count_when_their_reply_fails(self) -> None:
        # The nurse is told to try again; counting now would count the resend twice.
        self._create([8, 8, 8])
        received = self._say("我看得出來您很著急，您最擔心的是什麼？", "family_1",
                             judge=AsyncMock(return_value=_WARM),
                             reply=AsyncMock(side_effect=RuntimeError("model down")))

        self.assertEqual(received[-1]["type"], "error")
        self.assertEqual(get_session(self.session_id).family_emotion, [8, 8, 8])

    def test_failed_reading_is_traced_as_failed_and_moves_nobody(self) -> None:
        self._create([6, 6, 6])
        with self.assertLogs(chat_router.emotion_trace, level="INFO") as logs:
            received = self._say("規定就是這樣，請配合。", "patient", judge=AsyncMock(return_value=None),
                                 reply=AsyncMock(return_value=("好痛", "patient")))

        self.assertEqual(received[-1]["type"], "npc_message")
        self.assertEqual(get_session(self.session_id).family_emotion, [6, 6, 6])
        self.assertIn("reading=failed", "\n".join(logs.output))

    def test_change_is_traced_without_the_sentence(self) -> None:
        self._create([6, 6, 6])
        with self.assertLogs(chat_router.emotion_trace, level="INFO") as logs:
            self._say("規定就是這樣，請配合。", "patient", judge=AsyncMock(return_value=_COLD),
                      reply=AsyncMock(return_value=("好痛", "patient")))
        line = "\n".join(logs.output)
        self.assertIn(self.session_id, line)
        self.assertIn("compassionate_care=negative", line)
        self.assertIn("[6, 6, 6] -> [7, 7, 7]", line)
        self.assertNotIn("規定就是這樣", line)

    def test_sentence_to_the_patient_does_not_count_when_the_reply_fails(self) -> None:
        self._create([6, 6, 6])
        reading_cancelled: list[bool] = []

        async def judge(_history, _sentence, _target) -> dict[str, str]:
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                reading_cancelled.append(True)
                raise
            return _COLD

        async def reply(_session: GameSession, _content: str, _target: str) -> tuple[str, str]:
            await asyncio.sleep(0.05)  # let the reading start
            raise RuntimeError("model down")

        received = self._say("規定就是這樣，請配合。", "patient", judge=judge, reply=reply)

        self.assertEqual(received[-1]["type"], "error")
        self.assertEqual(get_session(self.session_id).family_emotion, [6, 6, 6])
        # The reading is dropped, not waited for.
        self.assertEqual(reading_cancelled, [True])

    def test_session_without_scores_is_never_read(self) -> None:
        self._create([])
        judge = AsyncMock(return_value=_COLD)
        self._say("規定就是這樣，請配合。", "patient", judge=judge, reply=AsyncMock(return_value=("好痛", "patient")))

        judge.assert_not_awaited()
        self.assertEqual(get_session(self.session_id).family_emotion, [])

    def test_unknown_target_is_not_read(self) -> None:
        self._create([6, 6, 6])
        judge = AsyncMock(return_value=_COLD)
        received = self._say("喂", "family_9", judge=judge, reply=AsyncMock(side_effect=RuntimeError("bad target")))

        judge.assert_not_awaited()
        self.assertEqual(received[-1]["type"], "error")
        self.assertEqual(get_session(self.session_id).family_emotion, [6, 6, 6])


class GroupSentenceTest(_ChatSessionCase):
    """One sentence said to several people at once: recorded once, read and answered per person."""

    def _say_to(
        self, content: str, targets: list[str], *, judge, reply, interjection=None, answers: int | None = None
    ) -> list[dict]:
        """Send one sentence to `targets`; return the messages up to `answers` replies or errors
        (default: one per target)."""
        received: list[dict] = []
        with (
            patch.object(chat_router, "judge_nurse_message", judge),
            patch.object(chat_router, "get_npc_response", reply),
            patch.object(chat_router, "get_npc_audio", AsyncMock(return_value="audio")),
            patch.object(
                chat_router,
                "maybe_family_interjection",
                interjection or AsyncMock(return_value=("", False, -1)),
            ),
        ):
            with self.client.websocket_connect(f"/api/chat/{self.session_id}") as ws:
                ws.receive_json()  # timer_update
                ws.send_text(
                    json.dumps({"type": "nurse_message", "content": content, "targets": targets}, ensure_ascii=False)
                )
                answered = 0
                while answered < (len(targets) if answers is None else answers):
                    message = ws.receive_json()
                    received.append(message)
                    if message["type"] in ("npc_message", "error"):
                        answered += 1
        return received

    @staticmethod
    def _echo_reply() -> AsyncMock:
        return AsyncMock(side_effect=lambda _session, _content, target: (f"{target} 回話", target))

    def test_sentence_is_recorded_once_and_read_for_each_target(self) -> None:
        self._create([6, 6, 6])
        judge = AsyncMock(return_value=_COLD)
        self._say_to("規定就是這樣，請配合。", ["family_1", "patient"], judge=judge, reply=self._echo_reply())

        history = get_session(self.session_id).conversation_history
        self.assertEqual([m.sender for m in history if m.sender == "nurse"], ["nurse"])
        # Read once per target, each against the conversation before the sentence.
        self.assertEqual([call.args[2] for call in judge.await_args_list], ["patient", "family_1"])
        self.assertEqual([call.args[0] for call in judge.await_args_list], [[], []])
        # Cold to the patient raises everyone; cold to family_1 raises family_1 again.
        self.assertEqual(get_session(self.session_id).family_emotion, [7, 8, 7])

    def test_targets_reply_in_a_fixed_order_and_see_earlier_replies(self) -> None:
        self._create([6, 6, 6])
        seen: list[tuple[str, list[str]]] = []

        async def reply(session: GameSession, _content: str, target: str) -> tuple[str, str]:
            seen.append((target, [m.sender for m in session.conversation_history]))
            return f"{target} 回話", target

        received = self._say_to("大家好", ["family_2", "family_0", "patient"],
                                judge=AsyncMock(return_value=NO_SIGNAL), reply=reply)

        self.assertEqual([m["sender"] for m in received if m["type"] == "npc_message"],
                         ["patient", "family_0", "family_2"])
        self.assertEqual(seen, [
            ("patient", ["nurse"]),
            ("family_0", ["nurse", "patient"]),
            ("family_2", ["nurse", "patient", "family_0"]),
        ])

    def test_one_failed_reply_does_not_stop_the_others_and_does_not_count(self) -> None:
        self._create([8, 8, 8])

        async def reply(_session: GameSession, _content: str, target: str) -> tuple[str, str]:
            if target == "family_0":
                raise RuntimeError("model down")
            return "謝謝你", target

        received = self._say_to("我看得出來您們很擔心", ["family_0", "family_1"],
                                judge=AsyncMock(return_value=_WARM), reply=reply)

        self.assertEqual([m["type"] for m in received if m["type"] in ("npc_message", "error")],
                         ["error", "npc_message"])
        # The nurse is told who did not answer.
        self.assertIn("家屬1", next(m["message"] for m in received if m["type"] == "error"))
        # Only family_1's reading counts: family_0's reply failed.
        self.assertEqual(get_session(self.session_id).family_emotion, [8, 6, 8])

    def test_no_interjection_check_when_several_people_are_addressed(self) -> None:
        self._create([6, 6, 6])
        interjection = AsyncMock(return_value=("", False, -1))
        self._say_to("請問哪裡痛？", ["patient", "family_0"], judge=AsyncMock(return_value=NO_SIGNAL),
                     reply=self._echo_reply(), interjection=interjection)

        interjection.assert_not_awaited()

    def test_interjection_is_still_checked_when_only_the_patient_is_addressed(self) -> None:
        self._create([6, 6, 6])
        interjection = AsyncMock(return_value=("", False, -1))
        self._say_to("請問哪裡痛？", ["patient"], judge=AsyncMock(return_value=NO_SIGNAL),
                     reply=self._echo_reply(), interjection=interjection)

        interjection.assert_awaited_once()

    def test_unknown_targets_are_dropped(self) -> None:
        self._create([6, 6, 6])
        judge = AsyncMock(return_value=NO_SIGNAL)
        received = self._say_to("喂", ["family_9", "patient", "patient"], judge=judge, reply=self._echo_reply(),
                                answers=1)

        self.assertEqual([m["sender"] for m in received if m["type"] == "npc_message"], ["patient"])
        self.assertEqual([call.args[2] for call in judge.await_args_list], ["patient"])


if __name__ == "__main__":
    unittest.main()
