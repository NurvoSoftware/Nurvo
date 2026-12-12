"""Student assignments router — authorization gate.

The SQL (progress aggregation across a student's classes) is exercised against a
real DB in tests/integration/; here we only pin that non-students are refused.
"""

import unittest
import uuid

from fastapi.testclient import TestClient

from main import app
from routers.deps import get_current_user


def _user(role: str) -> dict:
    return {
        "id": str(uuid.uuid4()),
        "email": "x@example.com",
        "name": "測試",
        "picture_url": None,
        "credits": 80,
        "role": role,
    }


class MyAssignmentsAuthTest(unittest.TestCase):
    def tearDown(self) -> None:
        app.dependency_overrides.clear()

    def test_only_student_can_list_own_assignments(self) -> None:
        for role in ("user", "teacher", "admin"):
            app.dependency_overrides[get_current_user] = lambda r=role: _user(r)
            self.assertEqual(
                TestClient(app).get("/api/assignments/mine").status_code, 403, role
            )


if __name__ == "__main__":
    unittest.main()
