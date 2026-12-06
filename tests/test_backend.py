import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend import config
from backend.database import get_session
from backend.main import create_app


class BackendHealthTests(unittest.TestCase):
    def test_liveness_and_unconfigured_database(self):
        with (
            patch.dict(os.environ, clear=True),
            patch("backend.config.dotenv_values", return_value={}),
            TestClient(create_app()) as client,
        ):
            live = client.get("/health", headers={"Origin": "https://example.test"})
            ready = client.get("/health/db")
        self.assertEqual((live.status_code, live.json()), (200, {"status": "ok"}))
        self.assertEqual((ready.status_code, ready.json()), (503, {"detail": "Database unavailable."}))
        self.assertNotIn("access-control-allow-origin", live.headers)

    def test_database_error_does_not_leak_credentials(self):
        private_marker = "synthetic-password-marker"
        error = OperationalError("SELECT 1", {"password": private_marker}, RuntimeError(private_marker))
        application = create_app()
        application.dependency_overrides[get_session] = lambda: object()
        with (
            patch.dict(os.environ, clear=True),
            patch("backend.config.dotenv_values", return_value={}),
            patch("backend.routers.health.check_database", side_effect=error),
            TestClient(application) as client,
        ):
            response = client.get("/health/db")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Database unavailable."})
        self.assertNotIn(private_marker, response.text)

    def test_openapi_exposes_only_health_routes_and_schemas(self):
        schema = create_app().openapi()
        self.assertEqual(set(schema["paths"]), {"/health", "/health/db"})
        self.assertEqual(set(schema["components"]["schemas"]), {"HealthError", "HealthResponse"})

    def test_database_settings_mask_password_and_keep_targets_separate(self):
        password = "synthetic@:/#%credential"
        with (
            patch.dict(os.environ, {"DB_PASSWORD": password}, clear=True),
            patch("backend.config.dotenv_values", return_value={}) as values,
        ):
            application = config.load_database_settings()
            integration = config.load_database_settings("test")
            values.assert_called_with(config.ROOT / ".env.backend", interpolate=False)
        self.assertEqual(application.url.database, "twenty_questions")
        self.assertEqual(integration.url.database, "twenty_questions_test")
        self.assertEqual(application.url.password, password)
        self.assertNotIn(password, repr(application))
        self.assertNotIn(password, str(application.url))

    def test_database_settings_reject_other_database_and_admin_role(self):
        for env in ({"TEST_DB_NAME": "twenty_questions"}, {"DB_USER": "postgres"}):
            with (
                self.subTest(env=env),
                patch.dict(os.environ, env, clear=True),
                patch("backend.config.dotenv_values", return_value={}),
                self.assertRaises(config.DatabaseConfigurationError),
            ):
                config.load_database_settings("test")
