import json
import unittest

from app.agents.evaluation import EvaluationAgent
from app.config import Settings


class FakeBedrockClient:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.request = None

    def converse(self, **request):
        self.request = request
        return {
            "output": {
                "message": {
                    "content": [{"text": self.response_text}]
                }
            }
        }


def make_settings() -> Settings:
    return Settings(
        aws_region="test-region",
        model_id="evaluation-test-model",
        db_host="localhost",
        db_port=5432,
        db_name="postgres",
        db_user="test-user",
        db_password="test-password",
    )


class EvaluationAgentTests(unittest.TestCase):
    def test_evaluates_query_and_answer_without_sending_result_rows(self) -> None:
        client = FakeBedrockClient(
            '{"sql_satisfaction": 92, "answer_satisfaction": 87}'
        )
        agent = EvaluationAgent(make_settings(), client=client)
        result = {
            "columns": ["patient_name"],
            "rows": [{"patient_name": "Private Example"}],
            "row_count": 1,
        }

        scores = agent.evaluate(
            question="How many patients were returned?",
            sql="SELECT patient_name FROM pharma.patients",
            result=result,
            answer="One patient was returned.",
        )

        sent_context = json.loads(
            client.request["messages"][0]["content"][0]["text"]
        )
        self.assertEqual(client.request["modelId"], "evaluation-test-model")
        self.assertEqual(
            scores,
            {"sql_satisfaction": 92, "answer_satisfaction": 87},
        )
        self.assertEqual(sent_context["user_query"], "How many patients were returned?")
        self.assertEqual(sent_context["result_columns"], ["patient_name"])
        self.assertEqual(sent_context["result_row_count"], 1)
        self.assertNotIn("rows", sent_context)
        self.assertNotIn("Private Example", client.request["messages"][0]["content"][0]["text"])

    def test_rejects_out_of_range_scores(self) -> None:
        client = FakeBedrockClient(
            '{"sql_satisfaction": 101, "answer_satisfaction": 87}'
        )
        agent = EvaluationAgent(make_settings(), client=client)

        with self.assertRaisesRegex(RuntimeError, "invalid sql_satisfaction"):
            agent.evaluate(
                question="List drugs",
                sql="SELECT drug_name FROM pharma.drugs",
                result={"columns": ["drug_name"], "row_count": 1},
                answer="One drug was returned.",
            )

    def test_rejects_non_json_scores(self) -> None:
        agent = EvaluationAgent(
            make_settings(),
            client=FakeBedrockClient("scores unavailable"),
        )

        with self.assertRaisesRegex(RuntimeError, "invalid JSON"):
            agent.evaluate(
                question="List drugs",
                sql="SELECT drug_name FROM pharma.drugs",
                result={"columns": ["drug_name"], "row_count": 1},
                answer="One drug was returned.",
            )


if __name__ == "__main__":
    unittest.main()
