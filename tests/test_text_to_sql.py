import unittest

from app.agents.text_to_sql import TextToSQLAgent
from app.config import Settings


class FakeBedrockClient:
    def __init__(self) -> None:
        self.request = None

    def converse(self, **request):
        self.request = request
        return {
            "output": {
                "message": {
                    "content": [{"text": "SELECT drug_name FROM pharma.drugs"}]
                }
            }
        }


class TextToSQLAgentTests(unittest.TestCase):
    def test_loads_project_prompt_and_schema_for_bedrock(self) -> None:
        client = FakeBedrockClient()
        agent = TextToSQLAgent(
            Settings(
                aws_region="test-region",
                model_id="test-model",
                sql_model_id="sql-test-model",
                db_host="localhost",
                db_port=5432,
                db_name="postgres",
                db_user="test-user",
                db_password="test-password",
            ),
            client=client,
        )

        sql = agent.generate_sql("List drug names")

        self.assertEqual(sql, "SELECT drug_name FROM pharma.drugs")
        self.assertEqual(client.request["modelId"], "sql-test-model")
        system_prompt = client.request["system"][0]["text"]
        self.assertIn("pharma.prescriptions", system_prompt)
        self.assertIn("drugs", system_prompt)
        self.assertNotIn("{schema_context}", system_prompt)


if __name__ == "__main__":
    unittest.main()
