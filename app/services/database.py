
from typing import Any

import psycopg
from psycopg.rows import dict_row
from fastapi.encoders import jsonable_encoder

from app.config import Settings
from app.services.sql_safety import validate_and_limit_query


class DatabaseService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run_read_query(self, sql: str) -> dict[str, Any]:
        safe_sql = validate_and_limit_query(
            sql,
            self.settings.max_rows
        )

        with psycopg.connect(
            host=self.settings.db_host,
            port=self.settings.db_port,
            dbname=self.settings.db_name,
            user=self.settings.db_user,
            password=self.settings.db_password,
            connect_timeout=10,
            sslmode="require",
            row_factory=dict_row,
        ) as connection:

            with connection.transaction():
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    cursor.execute("SET LOCAL statement_timeout = '10s'")
                    cursor.execute("SET LOCAL search_path TO pharma")

                    cursor.execute(safe_sql)

                    columns = [
                        column.name
                        for column in (cursor.description or ())
                    ]

                    rows = cursor.fetchmany(
                        self.settings.max_rows
                    )

        return {
            "columns": columns,
            "rows": jsonable_encoder(rows),
            "row_count": len(rows),
            "sql": safe_sql,
        }
