import json
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings

OUT_OF_SCOPE_MESSAGE = (
    "Hello, I can only help you with the Pharma and Healthcare DB Insight Queries."
)
APP_ROOT = Path(__file__).resolve().parents[1]
SYSTEM_PROMPT_PATH = APP_ROOT / "prompts" / "guardrails_system_prompt.txt"


class GuardrailsService:
    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client
        self._system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()

    def is_in_scope(self, question: str) -> bool:
        try:
            if self._client is None:
                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self.settings.aws_region,
                )
            response = self._client.converse(
                modelId=self.settings.model_id,
                system=[{"text": self._system_prompt}],
                messages=[{"role": "user", "content": [{"text": question}]}],
                inferenceConfig={"temperature": 0, "maxTokens": 30},
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError("The domain guardrails request failed") from exc

        content = response.get("output", {}).get("message", {}).get("content", [])
        text = "\n".join(part["text"] for part in content if "text" in part).strip()
        try:
            result = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RuntimeError("The domain guardrails returned invalid JSON") from exc

        if not isinstance(result, dict) or type(result.get("in_scope")) is not bool:
            raise RuntimeError("The domain guardrails returned an invalid classification")
        return result["in_scope"]
