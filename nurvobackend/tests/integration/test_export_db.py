"""Integration test for class exports, against a real database.

What only a real database can prove: the export sees exactly the sessions the class
may see (completed, by a member, played after joining), refuses the whole request if
any requested session is outside that set, and lets an admin through where another
teacher is turned away. File contents are covered in tests/test_export_builders.py.

Creates throwaway users and cascades them away; skips without a database.
"""

import io
import unittest
import uuid
from datetime import datetime, timedelta, timezone

from docx import Document
from docx.oxml.ns import qn
from fastapi import HTTPException
from openpyxl import load_workbook

import db
import persist
from models.score import ScoreResult
from routers import classes
from tests.test_persist_user_id import _make_score, _make_session

_RECORD = "I：7B 12-2 床王小明，68 歲男性。"


async def _reachable() -> bool:
    try:
        await db.init_pool()
        return True
    except Exception:
        return False


def _isbar_score(session_id: str) -> ScoreResult:
    return ScoreResult.model_validate(
        {
            "session_id": session_id,
            "overall_score": 70,
            "level_label": "良好",
            "isbar_evaluation": {k: {"score": 14, "feedback": "f"} for k in "ISBAR"},
            "jse_evaluation": {
                k: {"score": 3, "feedback": "f"}
                for k in ("perspective_taking", "compassionate_care", "standing_in_shoes")
            },
            "coaching_summary": {"strengths": "s", "actionable_improvements": "a"},
        }
    )


def _docx_text(body: bytes) -> str:
    doc = Document(io.BytesIO(body))
    return "".join(t.text or "" for t in doc.element.body.iter(qn("w:t")))


class ExportDbTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        if not await _reachable():
            self.skipTest("no database reachable")
        self.pool = db.get_pool()
        self.user_ids: list[uuid.UUID] = []
        self.teacher = await self._user("teacher")
        self.other_teacher = await self._user("teacher")
        self.admin = await self._user("admin")
        self.student = await self._user("student")

        created = await classes.create_class(classes._CreateClass(name="匯出測試班"), self.teacher)
        self.class_id = uuid.UUID(created["id"])

        # Played an hour before joining — outside the visibility boundary.
        self.before = await self._play(_isbar_score, start=datetime.now(timezone.utc) - timedelta(hours=1))
        await classes.join_class(classes._JoinClass(invite_code=created["invite_code"]), self.student)
        # A few seconds ahead of "now", so clock granularity can't put them before joined_at.
        after = datetime.now(timezone.utc) + timedelta(seconds=5)
        self.new = await self._play(_isbar_score, start=after, record=_RECORD)
        self.legacy = await self._play(_make_score, start=after)

    async def asyncTearDown(self) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute("DELETE FROM public.users WHERE id = ANY($1::uuid[])", self.user_ids)
        await db.close_pool()

    async def _user(self, role: str) -> dict:
        async with self.pool.acquire() as conn:
            uid = await conn.fetchval(
                "INSERT INTO public.users (email, name, role) VALUES ($1, $2, $3) RETURNING id",
                f"_it_export_{uuid.uuid4()}@local",
                f"測試{role}",
                role,
            )
        self.user_ids.append(uid)
        return {"id": str(uid), "role": role}

    async def _play(self, make_score, *, start: datetime, record: str | None = None) -> uuid.UUID:
        sid = str(uuid.uuid4())
        session = _make_session(sid, self.student["id"])
        session.start_time = start
        if record:
            session.scenario_data["patient_record"] = {"content": record}
        await persist.save_completed_session(session, make_score(sid))
        return uuid.UUID(sid)

    def _req(self, kind: str, *ids: uuid.UUID, hide_ai: bool = False) -> classes._ExportRequest:
        return classes._ExportRequest(kind=kind, session_ids=list(ids), hide_ai=hide_ai)

    async def test_gradebook_without_selection_covers_the_class_after_joining(self) -> None:
        response = await classes.export_class(self.class_id, self._req("gradebook"), self.teacher)
        ws = load_workbook(io.BytesIO(response.body)).active
        # Header + the two post-join sessions; the pre-join one is not there.
        self.assertEqual(ws.max_row, 3)
        self.assertIn("spreadsheetml", response.media_type)
        self.assertIn("attachment", response.headers["content-disposition"])

    async def test_handbook_for_a_visible_session_quotes_its_record(self) -> None:
        response = await classes.export_class(self.class_id, self._req("handbook", self.new), self.teacher)
        text = _docx_text(response.body)
        self.assertIn(_RECORD, text)
        self.assertIn("受測者 A", text)
        self.assertIn("wordprocessingml", response.media_type)

    async def test_session_played_before_joining_is_404(self) -> None:
        for kind in ("handbook", "transcripts", "gradebook"):
            with self.assertRaises(HTTPException) as ctx:
                await classes.export_class(self.class_id, self._req(kind, self.before), self.teacher)
            self.assertEqual(ctx.exception.status_code, 404, kind)

    async def test_one_hidden_session_refuses_the_whole_request(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(
                self.class_id, self._req("transcripts", self.new, self.before), self.teacher
            )
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_session_of_a_student_outside_the_class_is_404(self) -> None:
        outsider = await self._user("student")
        sid = str(uuid.uuid4())
        await persist.save_completed_session(_make_session(sid, outsider["id"]), _isbar_score(sid))

        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(
                self.class_id, self._req("transcripts", self.new, uuid.UUID(sid)), self.teacher
            )
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_admin_is_held_to_the_same_joined_at_boundary(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(self.class_id, self._req("transcripts", self.before), self.admin)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_a_session_named_twice_is_exported_once(self) -> None:
        response = await classes.export_class(
            self.class_id, self._req("gradebook", self.new, self.new), self.teacher
        )
        self.assertEqual(load_workbook(io.BytesIO(response.body)).active.max_row, 2)

    async def test_unknown_session_is_404(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(self.class_id, self._req("transcripts", uuid.uuid4()), self.teacher)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_another_teacher_cannot_export_the_class(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(self.class_id, self._req("gradebook"), self.other_teacher)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_admin_can_export_any_class_but_not_a_missing_one(self) -> None:
        response = await classes.export_class(self.class_id, self._req("transcripts", self.new), self.admin)
        self.assertIn(_RECORD, _docx_text(response.body))

        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(uuid.uuid4(), self._req("gradebook"), self.admin)
        self.assertEqual(ctx.exception.status_code, 404)

    async def test_handbook_refuses_a_legacy_scored_session(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(
                self.class_id, self._req("handbook", self.new, self.legacy), self.teacher
            )
        self.assertEqual(ctx.exception.status_code, 400)
        # Says which one, so the teacher does not have to find it by trial and error.
        self.assertIn("測試student", ctx.exception.detail)

    async def test_a_session_with_no_completion_time_still_exports(self) -> None:
        # The column is nullable; one such row must not take the class gradebook down.
        async with self.pool.acquire() as conn:
            await conn.execute(
                "UPDATE public.game_sessions SET completed_at = NULL WHERE id = $1", self.new
            )
        response = await classes.export_class(self.class_id, self._req("gradebook"), self.teacher)
        self.assertEqual(load_workbook(io.BytesIO(response.body)).active.max_row, 3)

    async def test_transcripts_accept_a_legacy_session(self) -> None:
        response = await classes.export_class(
            self.class_id, self._req("transcripts", self.legacy), self.teacher
        )
        self.assertIn("（無紀錄）", _docx_text(response.body))

    async def test_gradebook_of_a_class_with_nothing_played_is_400(self) -> None:
        empty = await classes.create_class(classes._CreateClass(name="空班"), self.teacher)
        with self.assertRaises(HTTPException) as ctx:
            await classes.export_class(uuid.UUID(empty["id"]), self._req("gradebook"), self.teacher)
        self.assertEqual(ctx.exception.status_code, 400)


if __name__ == "__main__":
    unittest.main()
