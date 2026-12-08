import unittest
from unittest.mock import Mock

from app.agents.orchestrator import OrchestratorAgent
from app.config import Settings
from app.services.guardrails import (
    GuardrailsService,
    OUT_OF_SCOPE_MESSAGE,
)


def make_settings() -> Settings:
    return Settings(
        aws_region="test-region",
        model_id="test-model",
        db_host="localhost",
        db_port=5432,
        db_name="postgres",
        db_user="test-user",
        db_password="test-password",
    )


class FakeBedrockClient:
    def __init__(self, classification: str) -> None:
        self.classification = classification
        self.request = None

    def converse(self, **request):
        self.request = request
        return {
            "output": {
                "message": {
                    "content": [{"text": self.classification}]
                }
            }
        }


class GuardrailsTests(unittest.TestCase):
    def test_classifies_request_with_bedrock(self) -> None:
        client = FakeBedrockClient('{"in_scope": false}')
        guardrails = GuardrailsService(make_settings(), client=client)

        self.assertFalse(guardrails.is_in_scope("What is the weather tomorrow?"))
        self.assertEqual(client.request["modelId"], "test-model")
        self.assertIn("scope classifier", client.request["system"][0]["text"])

    def test_rejects_malformed_classification(self) -> None:
        guardrails = GuardrailsService(
            make_settings(),
            client=FakeBedrockClient("maybe"),
        )

        with self.assertRaises(RuntimeError):
            guardrails.is_in_scope("List drug names")

    def test_off_topic_request_is_blocked_before_sql_or_database(self) -> None:
        guardrails = Mock()
        guardrails.is_in_scope.return_value = False
        text_to_sql = Mock()
        database = Mock()
        insight = Mock()
        evaluation = Mock()
        orchestrator = OrchestratorAgent(
            guardrails,
            text_to_sql,
            database,
            insight,
            evaluation,
        )

        response = orchestrator.answer("What is the weather tomorrow?")

        self.assertEqual(response["message"], OUT_OF_SCOPE_MESSAGE)
        self.assertTrue(response["blocked"])
        text_to_sql.generate_sql.assert_not_called()
        database.run_read_query.assert_not_called()
        insight.summarize.assert_not_called()
        evaluation.evaluate.assert_not_called()

    def test_in_scope_request_continues_to_sql_and_database(self) -> None:
        guardrails = Mock()
        guardrails.is_in_scope.return_value = True
        text_to_sql = Mock()
        text_to_sql.generate_sql.return_value = (
            "SELECT therapeutic_area, COUNT(*) AS drug_count "
            "FROM pharma.drugs GROUP BY therapeutic_area"
        )
        database = Mock()
        database.run_read_query.return_value = {
            "columns": ["therapeutic_area", "drug_count"],
            "rows": [
                {"therapeutic_area": "Neurology", "drug_count": 27},
                {"therapeutic_area": "Cardiology", "drug_count": 25},
            ],
            "row_count": 2,
            "sql": (
                "SELECT therapeutic_area, COUNT(*) AS drug_count "
                "FROM pharma.drugs GROUP BY therapeutic_area LIMIT 100"
            ),
        }
        insight = Mock()
        insight.summarize.return_value = "One drug was returned."
        evaluation = Mock()
        evaluation.evaluate.return_value = {
            "sql_satisfaction": 92,
            "answer_satisfaction": 87,
        }
        orchestrator = OrchestratorAgent(
            guardrails,
            text_to_sql,
            database,
            insight,
            evaluation,
        )

        response = orchestrator.answer("Show drug counts by therapeutic area")

        self.assertFalse(response["blocked"])
        self.assertEqual(response["row_count"], 2)
        self.assertEqual(response["insight"], "One drug was returned.")
        self.assertEqual(
            response["chart_data"]["labels"],
            ["Neurology", "Cardiology"],
        )
        self.assertEqual(response["chart_data"]["values"], [27, 25])
        self.assertEqual(
            response["evaluation"],
            {"sql_satisfaction": 92, "answer_satisfaction": 87},
        )
        text_to_sql.generate_sql.assert_called_once_with(
            "Show drug counts by therapeutic area"
        )
        database.run_read_query.assert_called_once_with(
            "SELECT therapeutic_area, COUNT(*) AS drug_count "
            "FROM pharma.drugs GROUP BY therapeutic_area"
        )
        insight.summarize.assert_called_once_with(
            "Show drug counts by therapeutic area",
            database.run_read_query.return_value,
        )
        evaluation.evaluate.assert_called_once_with(
            question="Show drug counts by therapeutic area",
            sql=(
                "SELECT therapeutic_area, COUNT(*) AS drug_count "
                "FROM pharma.drugs GROUP BY therapeutic_area LIMIT 100"
            ),
            result=database.run_read_query.return_value,
            answer="One drug was returned.",
        )

    def test_evaluation_failure_keeps_answer_and_exposes_notice(self) -> None:
        guardrails = Mock()
        guardrails.is_in_scope.return_value = True
        text_to_sql = Mock()
        text_to_sql.generate_sql.return_value = "SELECT drug_name FROM pharma.drugs"
        database = Mock()
        database.run_read_query.return_value = {
            "columns": ["drug_name"],
            "rows": [],
            "row_count": 0,
            "sql": "SELECT drug_name FROM pharma.drugs LIMIT 100",
        }
        insight = Mock()
        insight.summarize.return_value = "No drugs matched."
        evaluation = Mock()
        evaluation.evaluate.side_effect = RuntimeError("evaluation unavailable")
        orchestrator = OrchestratorAgent(
            guardrails,
            text_to_sql,
            database,
            insight,
            evaluation,
        )

        with self.assertLogs("app.agents.orchestrator", level="ERROR"):
            response = orchestrator.answer("List active drugs")

        self.assertEqual(response["insight"], "No drugs matched.")
        self.assertIn("evaluation unavailable", response["evaluation_error"].lower())


if __name__ == "__main__":
    unittest.main()
