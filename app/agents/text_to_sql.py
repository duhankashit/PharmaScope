import json
import re
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings

APP_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = APP_ROOT.parent
SYSTEM_PROMPT_PATH = APP_ROOT / "prompts" / "text_to_sql_system_prompt.txt"
SCHEMA_PATH = PROJECT_ROOT / "pharma_schema.json"


class TextToSQLAgent:
    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client
        self._system_prompt = self._load_system_prompt()

    @staticmethod
    def _load_system_prompt() -> str:
        prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        schema_context = json.dumps(
            {
                "tables": schema["tables"],
                "relationships": schema["relationships"],
                "business_rules": schema["business_rules"],
            },
            indent=2,
        )
        if "{schema_context}" not in prompt:
            raise ValueError("Text-to-SQL system prompt must include {schema_context}")
        return prompt.format(schema_context=schema_context)

    def generate_sql(self, question: str) -> str:
        try:
            if self._client is None:
                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self.settings.aws_region,
                )
            response = self._client.converse(
                modelId=self.settings.sql_model_id or self.settings.model_id,
                system=[{"text": self._system_prompt}],
                messages=[{"role": "user", "content": [{"text": question}]}],
                inferenceConfig={"temperature": 0, "maxTokens": 800},
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError("The text-to-SQL model request failed") from exc

        content = response.get("output", {}).get("message", {}).get("content", [])
        text = "\n".join(part["text"] for part in content if "text" in part).strip()
        text = re.sub(r"\A```(?:sql)?\s*|\s*```\Z", "", text, flags=re.IGNORECASE).strip()
        if not text:
            raise RuntimeError("The text-to-SQL model returned an empty query")
        return text
