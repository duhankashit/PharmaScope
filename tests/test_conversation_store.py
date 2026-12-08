import unittest
from decimal import Decimal
from typing import Any

from boto3.dynamodb.types import TypeSerializer

from app.services.auth import AuthSettings
from app.services.conversation_store import ConversationStore


def make_settings() -> AuthSettings:
    return AuthSettings(
        user_id="kashit",
        user_name="kashit",
        user_email="kashit123@example.com",
        password_hash="unused",
        session_secret="unused",
        aws_region="test-region",
        dynamodb_table_name="test-table",
        cookie_secure=False,
    )


class FakeTable:
    def __init__(self) -> None:
        self.updated = None
        self.items: dict[tuple[str, str], dict[str, Any]] = {}

    def get_item(self, Key):
        return {"Item": self.items.get((Key["userid"], Key["conversationid"]))}

    def update_item(self, **kwargs):
        self.updated = kwargs

    def query(self, **kwargs):
        return {"Items": list(self.items.values())}


class ConversationStoreTests(unittest.TestCase):
    def test_appends_turn_with_requested_keys_and_fields(self) -> None:
        table = FakeTable()
        store = ConversationStore(make_settings(), table=table)
        response = {
            "blocked": False,
            "insight": "Three active drugs were found.",
            "sql": "SELECT drug_name FROM pharma.drugs",
            "columns": ["drug_name"],
            "rows": [{"drug_name": "Example"}],
            "row_count": 1,
            "evaluation": {
                "sql_satisfaction": 92,
                "answer_satisfaction": 87,
            },
            "chart_data": {
                "category_column": "therapeutic_area",
                "value_column": "drug_count",
                "labels": ["Neurology", "Cardiology"],
                "values": [27, 25],
                "total_categories": 2,
                "truncated": False,
            },
        }

        conversation_id, entry = store.append_turn(
            userid="kashit",
            user_email="kashit123@example.com",
            user_name="kashit",
            conversation_id=None,
            question="List active drugs",
            response=response,
        )

        self.assertTrue(conversation_id.startswith("20"))
        self.assertEqual(
            table.updated["Key"],
            {"userid": "kashit", "conversationid": conversation_id},
        )
        saved = table.updated["ExpressionAttributeValues"][":entry"][0]
        self.assertEqual(saved["user_message"], "List active drugs")
        self.assertEqual(saved["ai_message"], "Three active drugs were found.")
        self.assertEqual(saved["sql"], response["sql"])
        self.assertEqual(saved["table_response"]["rows"], response["rows"])
        self.assertEqual(
            saved["table_response"]["chart_data"],
            response["chart_data"],
        )
        self.assertEqual(saved["evaluation"], response["evaluation"])
        self.assertRegex(saved["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertIn("UTC", saved["time"])
        self.assertEqual(entry, saved)

    def test_converts_nested_float_values_for_dynamodb(self) -> None:
        table = FakeTable()
        store = ConversationStore(make_settings(), table=table)

        store.append_turn(
            userid="kashit",
            user_email="kashit123@example.com",
            user_name="kashit",
            conversation_id=None,
            question="Summarize drug data",
            response={
                "columns": ["price", "count"],
                "rows": [{"price": 12.75, "count": 3}],
                "row_count": 1,
            },
        )

        saved = table.updated["ExpressionAttributeValues"][":entry"][0]
        saved_row = saved["table_response"]["rows"][0]
        self.assertEqual(saved_row["price"], Decimal("12.75"))
        self.assertEqual(saved_row["count"], 3)
        TypeSerializer().serialize(saved["table_response"])

    def test_rejects_conversation_not_owned_by_user(self) -> None:
        store = ConversationStore(make_settings(), table=FakeTable())

        with self.assertRaises(LookupError):
            store.append_turn(
                userid="kashit",
                user_email="kashit123@example.com",
                user_name="kashit",
                conversation_id="missing-conversation",
                question="List active drugs",
                response={},
            )

    def test_blocked_query_is_stored_as_ai_response(self) -> None:
        table = FakeTable()
        store = ConversationStore(make_settings(), table=table)

        store.append_turn(
            userid="kashit",
            user_email="kashit123@example.com",
            user_name="kashit",
            conversation_id=None,
            question="Tell me the weather",
            response={"blocked": True, "message": "Out of scope"},
        )

        saved = table.updated["ExpressionAttributeValues"][":entry"][0]
        self.assertEqual(saved["ai_message"], "Out of scope")
        self.assertTrue(saved["table_response"]["blocked"])
        self.assertIsNone(saved["sql"])

    def test_persists_evaluation_unavailable_notice(self) -> None:
        table = FakeTable()
        store = ConversationStore(make_settings(), table=table)

        store.append_turn(
            userid="kashit",
            user_email="kashit123@example.com",
            user_name="kashit",
            conversation_id=None,
            question="List active drugs",
            response={
                "insight": "One active drug was found.",
                "evaluation_error": (
                    "Evaluation unavailable. The answer was still generated."
                ),
            },
        )

        saved = table.updated["ExpressionAttributeValues"][":entry"][0]
        self.assertEqual(
            saved["evaluation_error"],
            "Evaluation unavailable. The answer was still generated.",
        )


if __name__ == "__main__":
    unittest.main()
