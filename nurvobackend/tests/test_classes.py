"""Class management — authorization gates and invite-code generation.

These cover the HTTP surface with a fake pool: which role may hit which endpoint,
input validation, and the invite-code alphabet. The SQL itself (joins, ON CONFLICT,
the joined_at visibility boundary) is exercised against a real database in
tests/integration/ — mocking a fetchrow result would prove nothing about it.
"""

import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from routers.classes import _CODE_ALPHABET, _CODE_LENGTH, _generate_invite_code
from routers.deps import get_current_user


def _user(role: str) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "email": "someone@example.com",
        "name": "測試",
        "picture_url": None,
        "credits": 80,
        "role": role,
    }


class _AsyncCtx:
    def __init__(self, value: object = None) -> None:
        self._value = value

    async def __aenter__(self) -> object:
        return self._value

    async def __aexit__(self, *exc: object) -> bool:
        return False


class _FakeConn:
    def __init__(self, fetchrow=None, fetch=None) -> None:
        self._fetchrow = fetchrow
        self._fetch = fetch or []

    async def fetchrow(self, sql: str, *args: object):
        return self._fetchrow(sql, *args) if callable(self._fetchrow) else self._fetchrow

    async def fetch(self, sql: str, *args: object):
        return self._fetch

    async def execute(self, sql: str, *args: object) -> None:
        return None


class _FakePool:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    def acquire(self) -> _AsyncCtx:
        return _AsyncCtx(self._conn)


def _class_record(name: str = "內外科 A 班", description: str | None = None) -> dict:
    return {
        "id": uuid.uuid4(),
        "name": name,
        "description": description,
        "invite_code": "ABCD2345",
        "created_at": datetime.now(timezone.utc),
    }


class InviteCodeTest(unittest.TestCase):
    def test_length_and_alphabet(self) -> None:
        for _ in range(200):
            code = _generate_invite_code()
            self.assertEqual(len(code), _CODE_LENGTH)
            self.assertTrue(set(code) <= set(_CODE_ALPHABET))

    def test_avoids_visually_confusable_characters(self) -> None:
        # Codes are read off a screen and typed by hand.
        self.assertFalse(set("O01IL") & set(_CODE_ALPHABET))

    def test_codes_are_not_constant(self) -> None:
        self.assertGreater(len({_generate_invite_code() for _ in range(50)}), 1)


class ClassAuthorizationTest(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _as(self, role: str) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: _user(role)
        return TestClient(app)

    def test_only_teacher_can_create(self) -> None:
        for role in ("user", "student", "admin"):
            r = self._as(role).post("/api/classes/", json={"name": "X"})
            self.assertEqual(r.status_code, 403, role)

    def test_only_teacher_can_list(self) -> None:
        for role in ("user", "student", "admin"):
            self.assertEqual(self._as(role).get("/api/classes/").status_code, 403, role)

    def test_only_teacher_can_reset_invite(self) -> None:
        cid = uuid.uuid4()
        for role in ("user", "student", "admin"):
            r = self._as(role).post(f"/api/classes/{cid}/reset-invite")
            self.assertEqual(r.status_code, 403, role)

    def test_only_student_can_join(self) -> None:
        for role in ("user", "teacher", "admin"):
            r = self._as(role).post("/api/classes/join", json={"invite_code": "ABCD2345"})
            self.assertEqual(r.status_code, 403, role)

    def test_only_student_can_list_mine(self) -> None:
        for role in ("user", "teacher", "admin"):
            self.assertEqual(self._as(role).get("/api/classes/mine").status_code, 403, role)

    def test_only_student_can_view_leaderboard(self) -> None:
        cid = uuid.uuid4()
        for role in ("user", "teacher", "admin"):
            r = self._as(role).get(f"/api/classes/{cid}/leaderboard")
            self.assertEqual(r.status_code, 403, role)

    def test_only_teacher_can_view_roster(self) -> None:
        cid = uuid.uuid4()
        for role in ("user", "student", "admin"):
            self.assertEqual(
                self._as(role).get(f"/api/classes/{cid}/students").status_code, 403, role
            )

    def test_only_teacher_can_view_student_sessions(self) -> None:
        cid, uid = uuid.uuid4(), uuid.uuid4()
        for role in ("user", "student", "admin"):
            r = self._as(role).get(f"/api/classes/{cid}/students/{uid}/sessions")
            self.assertEqual(r.status_code, 403, role)

    def test_only_teacher_can_create_assignment(self) -> None:
        cid = uuid.uuid4()
        for role in ("user", "student", "admin"):
            r = self._as(role).post(
                f"/api/classes/{cid}/assignments",
                json={"title": "X", "topic": "Y", "difficulty": "medium"},
            )
            self.assertEqual(r.status_code, 403, role)

    def test_only_teacher_can_list_assignments(self) -> None:
        cid = uuid.uuid4()
        for role in ("user", "student", "admin"):
            r = self._as(role).get(f"/api/classes/{cid}/assignments")
            self.assertEqual(r.status_code, 403, role)

    def test_only_teacher_can_view_completion(self) -> None:
        cid, aid = uuid.uuid4(), uuid.uuid4()
        for role in ("user", "student", "admin"):
            r = self._as(role).get(f"/api/classes/{cid}/assignments/{aid}/completion")
            self.assertEqual(r.status_code, 403, role)


class ExportGateTest(unittest.TestCase):
    """Who may ask for an export, and what a request must contain. What comes back is
    covered against a real database in tests/integration/test_export_db.py."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _as(self, role: str) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: _user(role)
        return TestClient(app)

    def _post(self, role: str, payload: dict):
        # Every case below is refused before the database is asked anything — which is
        # itself the point for the size limits. The fake pool is only a backstop.
        conn = _FakeConn(fetchrow=lambda sql, *a: {"?column?": 1})
        with patch("routers.classes.get_pool", return_value=_FakePool(conn)):
            return self._as(role).post(f"/api/classes/{uuid.uuid4()}/export", json=payload)

    def test_students_and_plain_users_cannot_export(self) -> None:
        for role in ("user", "student"):
            self.assertEqual(self._post(role, {"kind": "gradebook"}).status_code, 403, role)

    def test_unknown_kind_is_rejected(self) -> None:
        self.assertEqual(self._post("teacher", {"kind": "everything"}).status_code, 422)

    def test_word_exports_need_a_selection(self) -> None:
        for kind in ("handbook", "transcripts"):
            for role in ("teacher", "admin"):
                r = self._post(role, {"kind": kind, "session_ids": []})
                self.assertEqual(r.status_code, 400, (kind, role))

    def test_word_exports_cap_the_number_of_sessions(self) -> None:
        ids = [str(uuid.uuid4()) for _ in range(31)]
        r = self._post("teacher", {"kind": "handbook", "session_ids": ids})
        self.assertEqual(r.status_code, 400)

    def test_malformed_session_id_is_rejected(self) -> None:
        r = self._post("teacher", {"kind": "transcripts", "session_ids": ["not-a-uuid"]})
        self.assertEqual(r.status_code, 422)


class ClassPassThroughTest(unittest.TestCase):
    """With the role gate satisfied, the happy paths return the shaped payload."""

    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _as(self, role: str) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: _user(role)
        return TestClient(app)

    def test_create_returns_invite_code(self) -> None:
        conn = _FakeConn(fetchrow=lambda sql, *a: _class_record())
        with patch("routers.classes.get_pool", return_value=_FakePool(conn)):
            r = self._as("teacher").post("/api/classes/", json={"name": "內外科 A 班"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["invite_code"], "ABCD2345")
        self.assertEqual(body["name"], "內外科 A 班")

    def test_create_rejects_blank_name(self) -> None:
        r = self._as("teacher").post("/api/classes/", json={"name": ""})
        self.assertEqual(r.status_code, 422)

    def test_create_stores_and_returns_description(self) -> None:
        seen: list[tuple] = []

        def fetchrow(sql: str, *args: object) -> dict:
            seen.append(args)
            return _class_record(description="週三下午實習組")

        with patch("routers.classes.get_pool", return_value=_FakePool(_FakeConn(fetchrow=fetchrow))):
            r = self._as("teacher").post(
                "/api/classes/", json={"name": "內外科 A 班", "description": "  週三下午實習組  "}
            )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["description"], "週三下午實習組")
        self.assertIn("週三下午實習組", seen[0])  # trimmed before it reaches the query

    def test_create_without_description_stores_null(self) -> None:
        seen: list[tuple] = []

        def fetchrow(sql: str, *args: object) -> dict:
            seen.append(args)
            return _class_record()

        with patch("routers.classes.get_pool", return_value=_FakePool(_FakeConn(fetchrow=fetchrow))):
            for payload in ({"name": "X"}, {"name": "X", "description": "   "}):
                r = self._as("teacher").post("/api/classes/", json=payload)
                self.assertEqual(r.status_code, 200)
                self.assertIsNone(r.json()["description"])
        # Blank is stored as NULL, not as an empty string.
        self.assertTrue(all(None in args for args in seen))

    def test_create_rejects_overlong_description(self) -> None:
        r = self._as("teacher").post(
            "/api/classes/", json={"name": "X", "description": "字" * 501}
        )
        self.assertEqual(r.status_code, 422)

    def test_reset_invite_unknown_class_is_404(self) -> None:
        conn = _FakeConn(fetchrow=lambda sql, *a: None)
        with patch("routers.classes.get_pool", return_value=_FakePool(conn)):
            r = self._as("teacher").post(f"/api/classes/{uuid.uuid4()}/reset-invite")
        self.assertEqual(r.status_code, 404)

    def test_join_unknown_code_is_404(self) -> None:
        conn = _FakeConn(fetchrow=lambda sql, *a: None)
        with patch("routers.classes.get_pool", return_value=_FakePool(conn)):
            r = self._as("student").post("/api/classes/join", json={"invite_code": "NOPENOPE"})
        self.assertEqual(r.status_code, 404)

    def test_join_existing_code_returns_class(self) -> None:
        cls = {"id": uuid.uuid4(), "name": "內外科 A 班"}
        conn = _FakeConn(fetchrow=lambda sql, *a: cls)
        with patch("routers.classes.get_pool", return_value=_FakePool(conn)):
            r = self._as("student").post("/api/classes/join", json={"invite_code": "ABCD2345"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["name"], "內外科 A 班")


if __name__ == "__main__":
    unittest.main()
