import json
import math
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings

APP_ROOT = Path(__file__).resolve().parents[1]
SYSTEM_PROMPT_PATH = APP_ROOT / "prompts" / "evaluation_system_prompt.txt"


class EvaluationAgent:
    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client
        self._system_prompt = SYSTEM_PROMPT_PATH.read_text(
            encoding="utf-8"
        ).strip()

    def evaluate(
        self,
        question: str,
        sql: str,
        result: dict[str, Any],
        answer: str,
    ) -> dict[str, int]:
        evaluation_context = json.dumps(
            {
                "user_query": question,
                "sql": sql,
                "result_columns": result.get("columns", []),
                "result_row_count": result.get("row_count", 0),
                "answer": answer,
            },
            ensure_ascii=False,
        )

        try:
            if self._client is None:
                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self.settings.aws_region,
                )
            response = self._client.converse(
                modelId=self.settings.model_id,
                system=[{"text": self._system_prompt}],
                messages=[
                    {
                        "role": "user",
                        "content": [{"text": evaluation_context}],
                    }
                ],
                inferenceConfig={"temperature": 0, "maxTokens": 200},
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError("The response evaluation request failed") from exc

        content = response.get("output", {}).get("message", {}).get("content", [])
        text = "\n".join(part["text"] for part in content if "text" in part).strip()
        if not text:
            raise RuntimeError("The evaluator returned an empty response")

        try:
            scores = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuntimeError("The evaluator returned invalid JSON") from exc

        if not isinstance(scores, dict):
            raise RuntimeError("The evaluator response must be a JSON object")

        return {
            "sql_satisfaction": self._score(scores, "sql_satisfaction"),
            "answer_satisfaction": self._score(scores, "answer_satisfaction"),
        }

    @staticmethod
    def _score(scores: dict[str, Any], key: str) -> int:
        value = scores.get(key)
        if isinstance(value, bool):
            raise RuntimeError(f"The evaluator returned an invalid {key} score")
        if isinstance(value, int):
            if 0 <= value <= 100:
                return value
        elif isinstance(value, float) and math.isfinite(value):
            if 0 <= value <= 100:
                return round(value)
        raise RuntimeError(f"The evaluator returned an invalid {key} score")
