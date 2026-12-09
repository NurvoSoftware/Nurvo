"""JWT_SECRET_KEY must never be empty.

It used to default to "". HS256 signs and verifies with an empty key without
complaint, so a deployment that forgot the variable would silently accept tokens
anyone could mint — `{"sub": "<any user id>"}` is then enough to become that user.
Role-based authorization is about to hang off this key, so an unset value has to
stop the process rather than degrade quietly.
"""

import os
import subprocess
import sys
import unittest
from pathlib import Path

_BACKEND_DIR = Path(__file__).resolve().parent.parent


def _import_config_with(jwt_secret: str) -> subprocess.CompletedProcess:
    # load_dotenv() does not override variables already in the environment, so an
    # explicit "" here survives .env and reproduces a misconfigured deployment.
    return subprocess.run(
        [sys.executable, "-c", "import config"],
        cwd=_BACKEND_DIR,
        env={**os.environ, "JWT_SECRET_KEY": jwt_secret},
        capture_output=True,
        text=True,
    )


class JwtSecretFailFastTest(unittest.TestCase):
    def test_empty_secret_refuses_to_start(self) -> None:
        result = _import_config_with("")
        self.assertNotEqual(result.returncode, 0, "config imported with an empty JWT secret")
        self.assertIn("JWT_SECRET_KEY", result.stderr)

    def test_present_secret_imports_cleanly(self) -> None:
        result = _import_config_with("a-real-secret-value-for-tests")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
