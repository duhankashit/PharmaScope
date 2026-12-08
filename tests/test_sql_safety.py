import unittest

from app.services.sql_safety import UnsafeQueryError, validate_and_limit_query


class ValidateAndLimitQueryTests(unittest.TestCase):
    def test_adds_limit_to_select(self) -> None:
        query = validate_and_limit_query(
            "SELECT patient_id FROM pharma.patients",
            max_rows=25,
        )
        self.assertIn("LIMIT 25", query.upper())

    def test_reduces_larger_limit(self) -> None:
        query = validate_and_limit_query(
            "SELECT patient_id FROM pharma.patients LIMIT 500",
            max_rows=25,
        )
        self.assertIn("LIMIT 25", query.upper())

    def test_rejects_mutation_and_multiple_statements(self) -> None:
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "DELETE FROM pharma.patients",
                max_rows=25,
            )
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "SELECT patient_id FROM pharma.patients; SELECT 1",
                max_rows=25,
            )

    def test_rejects_unterminated_string_without_parser_exception(self) -> None:
        with self.assertRaisesRegex(UnsafeQueryError, "generated SQL is invalid"):
            validate_and_limit_query(
                "SELECT patient_id FROM pharma.patients "
                "WHERE patient_id = 'unterminated",
                max_rows=25,
            )

    def test_rejects_tables_outside_schema_allowlist(self) -> None:
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "SELECT * FROM public.users",
                max_rows=25,
            )

    def test_rejects_data_modifying_ctes_and_unsafe_functions(self) -> None:
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "WITH removed AS (DELETE FROM pharma.patients RETURNING *) "
                "SELECT * FROM removed",
                max_rows=25,
            )
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "SELECT pg_sleep(20) FROM pharma.patients",
                max_rows=25,
            )

    def test_rejects_select_into(self) -> None:
        with self.assertRaises(UnsafeQueryError):
            validate_and_limit_query(
                "SELECT patient_id INTO temp_patients FROM pharma.patients",
                max_rows=25,
            )


if __name__ == "__main__":
    unittest.main()
