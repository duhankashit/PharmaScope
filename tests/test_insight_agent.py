import json
import unittest

from app.agents.insight import InsightAgent
from app.config import Settings


class FakeBedrockClient:
    def __init__(self) -> None:
        self.request = None

    def converse(self, **request):
        self.request = request
        return {
            "output": {
                "message": {
                    "content": [{"text": "The results show one active drug."}]
                }
            }
        }


class InsightAgentTests(unittest.TestCase):
    def test_sends_question_and_result_table_to_model(self) -> None:
        client = FakeBedrockClient()
        agent = InsightAgent(
            Settings(
                aws_region="test-region",
                model_id="test-model",
                db_host="localhost",
                db_port=5432,
                db_name="postgres",
                db_user="test-user",
                db_password="test-password",
            ),
            client=client,
        )
        table = {
            "columns": ["drug_name", "is_active"],
            "rows": [{"drug_name": "Example", "is_active": True}],
            "row_count": 1,
            "sql": "SELECT drug_name, is_active FROM pharma.drugs",
        }

        insight = agent.summarize("Which drugs are active?", table)

        sent_context = json.loads(
            client.request["messages"][0]["content"][0]["text"]
        )
        self.assertEqual(client.request["modelId"], "test-model")
        self.assertEqual(insight, "The results show one active drug.")
        self.assertEqual(sent_context["question"], "Which drugs are active?")
        self.assertEqual(
            sent_context["table"],
            {
                "columns": table["columns"],
                "rows": table["rows"],
                "row_count": table["row_count"],
            },
        )
        self.assertNotIn("sql", sent_context["table"])


if __name__ == "__main__":
    unittest.main()
