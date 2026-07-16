"""Role authorization is enforced on the server, not in the router guard.

The frontend guard is UX only — authStore.user.role is client state and trivially
editable in devtools. require_role is the boundary that actually holds, so these
tests pin the status codes it returns.

403 rather than 404: /api/admin/* are static routes whose existence leaks nothing
(FastAPI publishes them at /docs anyway), and authStore.fetchMe() treats any
non-OK response as "token dead → logout". Conflating "wrong role" with 401 would
silently log users out. Ownership checks in later phases are the ones that should
404 — "this class exists" is a fact worth withholding.
"""

import unittest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from routers.deps import get_current_user, require_role


def _user(role: str) -> dict:
    return {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "someone@example.com",
        "name": "測試",
        "picture_url": None,
        "credits": 80,
        "role": role,
    }


def _app_with_admin_route() -> FastAPI:
    app = FastAPI()

    @app.get("/admin-only")
    async def admin_only(current_user: dict = Depends(require_role("admin"))) -> dict:
        return {"email": current_user["email"]}

    @app.get("/staff-only")
    async def staff_only(current_user: dict = Depends(require_role("teacher", "admin"))) -> dict:
        return {"role": current_user["role"]}

    return app


class RequireRoleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = _app_with_admin_route()

    def _client_as(self, role: str) -> TestClient:
        self.app.dependency_overrides[get_current_user] = lambda: _user(role)
        return TestClient(self.app)

    def test_admin_passes(self) -> None:
        response = self._client_as("admin").get("/admin-only")
        self.assertEqual(response.status_code, 200)

    def test_b2c_user_is_forbidden(self) -> None:
        response = self._client_as("user").get("/admin-only")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "權限不足")

    def test_student_is_forbidden(self) -> None:
        self.assertEqual(self._client_as("student").get("/admin-only").status_code, 403)

    def test_teacher_is_forbidden_from_admin_route(self) -> None:
        self.assertEqual(self._client_as("teacher").get("/admin-only").status_code, 403)

    def test_multiple_allowed_roles(self) -> None:
        """require_role takes a varargs allow-list."""
        self.assertEqual(self._client_as("teacher").get("/staff-only").status_code, 200)
        self.assertEqual(self._client_as("admin").get("/staff-only").status_code, 200)
        self.assertEqual(self._client_as("student").get("/staff-only").status_code, 403)

    def test_returns_the_user_so_it_replaces_get_current_user(self) -> None:
        """require_role is a drop-in superset — endpoints should not depend on both."""
        response = self._client_as("admin").get("/admin-only")
        self.assertEqual(response.json()["email"], "someone@example.com")


if __name__ == "__main__":
    unittest.main()
