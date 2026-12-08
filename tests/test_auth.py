import base64
import hashlib
import unittest

from app.services.auth import (
    AuthSettings,
    create_session_token,
    read_session_user,
    verify_password,
)


def make_settings(password_hash: str) -> AuthSettings:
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


class AuthTests(unittest.TestCase):
    def test_password_hash_verification(self) -> None:
        password = "test-password"
        salt = b"test-salt-value"
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
        password_hash = (
            "pbkdf2_sha256$100000$"
            + base64.b64encode(salt).decode()
            + "$"
            + base64.b64encode(digest).decode()
        )

        self.assertTrue(verify_password(password, password_hash))
        self.assertFalse(verify_password("wrong-password", password_hash))
        self.assertFalse(verify_password(password, "invalid-hash"))

    def test_session_is_signed_and_contains_only_user_identity(self) -> None:
        settings = make_settings("unused")
        token = create_session_token(settings)

        self.assertEqual(
            read_session_user(token, settings),
            {
                "userid": "kashit",
                "name": "kashit",
                "email": "kashit123@example.com",
            },
        )
        self.assertIsNone(read_session_user(token + "tampered", settings))
        self.assertIsNone(read_session_user(None, settings))


if __name__ == "__main__":
    unittest.main()
