import base64
import binascii
import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SESSION_COOKIE_NAME = "pharmascope_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 12
PASSWORD_HASH_ITERATIONS = 600_000


@dataclass(frozen=True)
class AuthSettings:
    user_id: str
    user_name: str
    user_email: str
    password_hash: str
    session_secret: str
    aws_region: str
    dynamodb_table_name: str
    cookie_secure: bool

    @classmethod
    def from_env(cls) -> "AuthSettings":
        required = {
            "DEFAULT_USER_EMAIL": os.getenv("DEFAULT_USER_EMAIL"),
            "DEFAULT_USER_PASSWORD_HASH": os.getenv("DEFAULT_USER_PASSWORD_HASH"),
            "SESSION_SECRET": os.getenv("SESSION_SECRET"),
            "AWS_DEFAULT_REGION": os.getenv("AWS_DEFAULT_REGION"),
            "DYNAMODB_TABLE_NAME": os.getenv("DYNAMODB_TABLE_NAME")
            or os.getenv("dynamodb_table_name"),
        }
        missing = [key for key, value in required.items() if not value]
        if missing:
            raise ValueError(
                f"Missing required environment variables: {', '.join(missing)}"
            )

        return cls(
            user_id=os.getenv("DEFAULT_USER_ID", "kashit").strip(),
            user_name=os.getenv("DEFAULT_USER_NAME", "kashit").strip(),
            user_email=required["DEFAULT_USER_EMAIL"].strip(),
            password_hash=required["DEFAULT_USER_PASSWORD_HASH"].strip(),
            session_secret=required["SESSION_SECRET"],
            aws_region=required["AWS_DEFAULT_REGION"].strip(),
            dynamodb_table_name=required["DYNAMODB_TABLE_NAME"].strip(),
            cookie_secure=os.getenv("COOKIE_SECURE", "false").strip().lower()
            in {"1", "true", "yes"},
        )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        scheme, iterations_text, salt_text, expected_text = password_hash.split("$")
        iterations = int(iterations_text)
        if scheme != "pbkdf2_sha256" or not 100_000 <= iterations <= 2_000_000:
            return False
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(expected_text, validate=True)
    except (ValueError, binascii.Error):
        return False

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(actual, expected)


def create_session_token(settings: AuthSettings) -> str:
    serializer = URLSafeTimedSerializer(
        settings.session_secret,
        salt="pharmascope-auth",
    )
    return serializer.dumps(
        {"userid": settings.user_id, "email": settings.user_email}
    )


def read_session_user(
    token: str | None,
    settings: AuthSettings,
) -> dict[str, str] | None:
    if not token:
        return None

    serializer = URLSafeTimedSerializer(
        settings.session_secret,
        salt="pharmascope-auth",
    )
    try:
        session: Any = serializer.loads(
            token,
            max_age=SESSION_MAX_AGE_SECONDS,
        )
    except (BadSignature, SignatureExpired):
        return None

    if (
        not isinstance(session, dict)
        or session.get("userid") != settings.user_id
        or session.get("email") != settings.user_email
    ):
        return None
    return {"userid": settings.user_id, "name": settings.user_name, "email": settings.user_email}
