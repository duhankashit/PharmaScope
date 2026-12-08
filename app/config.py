
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    aws_region: str
    model_id: str
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    max_rows: int = 100
    sql_model_id: str = ""

    @classmethod
    def from_env(cls) -> "Settings":

        required = {
            "AWS_DEFAULT_REGION": os.getenv("AWS_DEFAULT_REGION"),
            "MODEL_ID": os.getenv("MODEL_ID"),
            "DB_HOST": os.getenv("DB_HOST"),
            "DB_NAME": os.getenv("DB_NAME", "postgres"),
            "DB_USER": os.getenv("DB_USER"),
            "DB_PASSWORD": os.getenv("DB_PASSWORD"),
        }

        # Strip whitespace from string values
        required = {
            key: value.strip() if value else value
            for key, value in required.items()
        }

        missing = [
            key for key, value in required.items()
            if not value
        ]

        if missing:
            raise ValueError(
                f"Missing required environment variables: {', '.join(missing)}"
            )

        try:
            db_port = int(os.getenv("DB_PORT", "5432"))
            max_rows = int(os.getenv("MAX_QUERY_ROWS", "100"))

        except ValueError as exc:
            raise ValueError(
                "DB_PORT and MAX_QUERY_ROWS must be integers"
            ) from exc

        if not 1 <= db_port <= 65535:
            raise ValueError("DB_PORT must be between 1 and 65535")

        if max_rows < 1:
            raise ValueError("MAX_QUERY_ROWS must be at least 1")

        sql_model_id = (os.getenv("SQL_MODEL_ID") or "").strip()

        return cls(
            aws_region=required["AWS_DEFAULT_REGION"],
            model_id=required["MODEL_ID"],
            db_host=required["DB_HOST"],
            db_port=db_port,
            db_name=required["DB_NAME"],
            db_user=required["DB_USER"],
            db_password=required["DB_PASSWORD"],
            sql_model_id=sql_model_id or required["MODEL_ID"],
            max_rows=max_rows,
        )
