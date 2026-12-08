import base64
import hashlib
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.main import app
from app.config import Settings
from app.services.auth import AuthSettings


def make_auth_settings() -> AuthSettings:
    password = b"test-password"
    salt = b"api-test-salt"
    iterations = 100_000
    digest = hashlib.pbkdf2_hmac("sha256", password, salt, iterations)
    password_hash = (
        f"pbkdf2_sha256${iterations}$"
        f"{base64.b64encode(salt).decode()}$"
        f"{base64.b64encode(digest).decode()}"
    )
    return AuthSettings(
        user_id="kashit",
        user_name="kashit",
        user_email="kashit123@example.com",
        password_hash=password_hash,
        session_secret="test-session-secret",
        aws_region="test-region",
        dynamodb_table_name="test-table",
        cookie_secure=False,
    )


class APIAuthTests(unittest.TestCase):
    def test_login_sets_http_only_cookie_for_authenticated_routes(self) -> None:
        auth_settings = make_auth_settings()
        with patch(
            "app.main.AuthSettings.from_env",
            return_value=auth_settings,
        ):
            with TestClient(app) as client:
                unauthorized = client.get("/auth/me")
                self.assertEqual(unauthorized.status_code, 401)

                invalid_login = client.post(
                    "/auth/login",
                    json={
                        "email": auth_settings.user_email,
                        "password": "wrong-password",
                    },
                )
                self.assertEqual(invalid_login.status_code, 401)

                login = client.post(
                    "/auth/login",
                    json={
                        "email": auth_settings.user_email,
                        "password": "test-password",
                    },
                )
                self.assertEqual(login.status_code, 200)
                self.assertTrue(
                    login.cookies.get("pharmascope_session")
                )
                self.assertIn(
                    "httponly",
                    login.headers.get("set-cookie", "").lower(),
                )

                current = client.get("/auth/me")
                self.assertEqual(current.status_code, 200)
                self.assertEqual(current.json()["user"]["userid"], "kashit")

                logout = client.post("/auth/logout")
                self.assertEqual(logout.status_code, 200)
                self.assertEqual(client.get("/auth/me").status_code, 401)

    def test_login_email_comparison_is_case_insensitive(self) -> None:
        auth_settings = make_auth_settings()
        with patch(
            "app.main.AuthSettings.from_env",
            return_value=auth_settings,
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/auth/login",
                    json={
                        "email": "KASHIT123@EXAMPLE.COM",
                        "password": "test-password",
                    },
                )
        self.assertEqual(response.status_code, 200)

    def test_authenticated_query_persists_turn_and_returns_conversation_id(self) -> None:
        auth_settings = make_auth_settings()
        app_settings = Settings(
            aws_region="test-region",
            model_id="test-model",
            db_host="localhost",
            db_port=5432,
            db_name="postgres",
            db_user="test-user",
            db_password="test-password",
        )
        history_entry = {
            "user_message": "List active drugs",
            "ai_message": "One active drug was found.",
            "sql": "SELECT drug_name FROM pharma.drugs",
            "table_response": {
                "columns": ["drug_name"],
                "rows": [{"drug_name": "Example"}],
                "row_count": 1,
            },
            "evaluation": {
                "sql_satisfaction": 92,
                "answer_satisfaction": 87,
            },
            "date": "2026-12-08",
            "time": "10:00:00 UTC",
        }
        query_result = {
            "question": "List active drugs",
            "blocked": False,
            "columns": ["drug_name"],
            "rows": [{"drug_name": "Example"}],
            "row_count": 1,
            "sql": history_entry["sql"],
            "insight": history_entry["ai_message"],
            "evaluation": history_entry["evaluation"],
        }
        orchestrator = Mock()
        orchestrator.answer.return_value = query_result
        store = Mock()
        store.append_turn.return_value = ("conversation-123", history_entry)

        with (
            patch("app.main.AuthSettings.from_env", return_value=auth_settings),
            patch("app.main.Settings.from_env", return_value=app_settings),
            patch("app.main.OrchestratorAgent", return_value=orchestrator),
            patch("app.main.ConversationStore", return_value=store),
        ):
            with TestClient(app) as client:
                client.post(
                    "/auth/login",
                    json={
                        "email": auth_settings.user_email,
                        "password": "test-password",
                    },
                )
                response = client.post(
                    "/query",
                    json={"question": "List active drugs"},
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["conversation_id"], "conversation-123")
        self.assertEqual(response.json()["history_entry"], history_entry)
        self.assertEqual(response.json()["evaluation"], history_entry["evaluation"])
        store.append_turn.assert_called_once()


if __name__ == "__main__":
    unittest.main()
