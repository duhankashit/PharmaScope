import os
import unittest
from unittest.mock import patch

from app.config import Settings


class SettingsTests(unittest.TestCase):
    def test_uses_sql_model_id_when_configured(self) -> None:
        environment = {
            "AWS_DEFAULT_REGION": "test-region",
            "MODEL_ID": "general-model",
            "SQL_MODEL_ID": "sql-model",
            "DB_HOST": "localhost",
            "DB_NAME": "postgres",
            "DB_USER": "test-user",
            "DB_PASSWORD": "test-password",
        }

        with patch.dict(os.environ, environment, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.model_id, "general-model")
        self.assertEqual(settings.sql_model_id, "sql-model")

    def test_falls_back_to_general_model_when_sql_model_id_missing(self) -> None:
        environment = {
            "AWS_DEFAULT_REGION": "test-region",
            "MODEL_ID": "general-model",
            "DB_HOST": "localhost",
            "DB_NAME": "postgres",
            "DB_USER": "test-user",
            "DB_PASSWORD": "test-password",
        }

        with patch.dict(os.environ, environment, clear=True):
            settings = Settings.from_env()

        self.assertEqual(settings.sql_model_id, "general-model")


if __name__ == "__main__":
    unittest.main()
