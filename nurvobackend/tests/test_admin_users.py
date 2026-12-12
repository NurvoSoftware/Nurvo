"""Admin user/role endpoints.

Covers the authorization boundary (only admins get in), the self-demotion guard
(the last admin removing their own role locks everyone out permanently), and the
input validation that keeps a malformed id or an invented role from reaching the
database.
"""

import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from routers.deps import get_current_user

_ADMIN_ID = str(uuid.uuid4())
_OTHER_ID = str(uuid.uuid4())


def _user(role: str, user_id: str = _ADMIN_ID) -> dict:
    return {
        "id": user_id,
        "email": "admin@example.com",
        "name": "管理員",
        "picture_url": None,
        "credits": 80,
        "role": role,
    }


def _row(user_id: str, role: str) -> dict:
    return {
        "id": uuid.UUID(user_id),
        "email": "someone@example.com",
        "name": "某人",
        "picture_url": None,
        "credits": 80,
        "role": role,
        "created_at": datetime.now(timezone.utc),
    }


class _AsyncCtx:
    def __init__(self, value: object = None) -> None:
        self._value = value

    async def __aenter__(self) -> object:
        return self._value

    async def __aexit__(self, *exc: object) -> bool:
        return False


class _FakeConn:
    def __init__(self, fetch_rows: list | None = None, fetchrow_row: dict | None = None) -> None:
        self._fetch_rows = fetch_rows or []
        self._fetchrow_row = fetchrow_row
        self.executed: list[tuple[str, tuple]] = []

    async def fetch(self, sql: str, *args: object) -> list:
        self.executed.append((sql, args))
        return self._fetch_rows

    async def fetchrow(self, sql: str, *args: object) -> dict | None:
        self.executed.append((sql, args))
        return self._fetchrow_row


class _FakePool:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    def acquire(self) -> _AsyncCtx:
        return _AsyncCtx(self._conn)


class AdminAuthorizationTest(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _as(self, role: str) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: _user(role)
        return TestClient(app)

    def test_b2c_user_cannot_list_users(self) -> None:
        response = self._as("user").get("/api/admin/users")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "權限不足")

    def test_teacher_cannot_list_users(self) -> None:
        self.assertEqual(self._as("teacher").get("/api/admin/users").status_code, 403)

    def test_teacher_cannot_assign_roles(self) -> None:
        response = self._as("teacher").patch(
            f"/api/admin/users/{_OTHER_ID}/role", json={"role": "admin"}
        )
        self.assertEqual(response.status_code, 403)

    def test_unauthenticated_is_401_not_403(self) -> None:
        """No override — the real get_current_user runs and finds no header.
        401 and 403 must stay distinct: the frontend logs out on 401."""
        self.assertEqual(TestClient(app).get("/api/admin/users").status_code, 401)


class AdminListUsersTest(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_admin_lists_users_with_stringified_ids(self) -> None:
        app.dependency_overrides[get_current_user] = lambda: _user("admin")
        conn = _FakeConn(fetch_rows=[_row(_OTHER_ID, "student")])

        with patch("routers.admin.get_pool", return_value=_FakePool(conn)):
            response = TestClient(app).get("/api/admin/users")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["id"], _OTHER_ID)
        self.assertEqual(body[0]["role"], "student")


class AdminUpdateRoleTest(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def _admin_client(self) -> TestClient:
        app.dependency_overrides[get_current_user] = lambda: _user("admin")
        return TestClient(app)

    def test_admin_promotes_a_user_to_teacher(self) -> None:
        conn = _FakeConn(fetchrow_row=_row(_OTHER_ID, "teacher"))

        with patch("routers.admin.get_pool", return_value=_FakePool(conn)):
            response = self._admin_client().patch(
                f"/api/admin/users/{_OTHER_ID}/role", json={"role": "teacher"}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["role"], "teacher")
        # The role reached the query as a bound parameter, not interpolated.
        self.assertEqual(conn.executed[0][1], ("teacher", uuid.UUID(_OTHER_ID)))

    def test_admin_cannot_change_their_own_role(self) -> None:
        """The last admin demoting themselves is unrecoverable without raw SQL."""
        response = self._admin_client().patch(
            f"/api/admin/users/{_ADMIN_ID}/role", json={"role": "user"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["detail"], "無法變更自己的角色")

    def test_unknown_user_is_404(self) -> None:
        conn = _FakeConn(fetchrow_row=None)

        with patch("routers.admin.get_pool", return_value=_FakePool(conn)):
            response = self._admin_client().patch(
                f"/api/admin/users/{_OTHER_ID}/role", json={"role": "teacher"}
            )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["detail"], "使用者不存在")

    def test_invented_role_is_rejected_before_the_query(self) -> None:
        """Literal mirrors the DB CHECK constraint, so this never reaches Postgres."""
        response = self._admin_client().patch(
            f"/api/admin/users/{_OTHER_ID}/role", json={"role": "wizard"}
        )
        self.assertEqual(response.status_code, 422)

    def test_malformed_uuid_is_422_not_500(self) -> None:
        """scenario.py's str + manual uuid.UUID(...) would raise ValueError here."""
        response = self._admin_client().patch(
            "/api/admin/users/not-a-uuid/role", json={"role": "teacher"}
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
