import json
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings

APP_ROOT = Path(__file__).resolve().parents[1]
SYSTEM_PROMPT_PATH = APP_ROOT / "prompts" / "insight_system_prompt.txt"


class InsightAgent:
    def __init__(self, settings: Settings, client=None) -> None:
        self.settings = settings
        self._client = client
        self._system_prompt = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()

    def summarize(self, question: str, table: dict[str, Any]) -> str:
        table_context = {
            "columns": table.get("columns", []),
            "rows": table.get("rows", []),
            "row_count": table.get("row_count", 0),
        }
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
                        "content": [
                            {
                                "text": json.dumps(
                                    {
                                        "question": question,
                                        "table": table_context,
                                    },
                                    ensure_ascii=False,
                                )
                            }
                        ],
                    }
                ],
                inferenceConfig={"temperature": 0, "maxTokens": 300},
            )
        except (BotoCoreError, ClientError) as exc:
            raise RuntimeError("The insight generation request failed") from exc

        content = response.get("output", {}).get("message", {}).get("content", [])
        insight = "\n".join(
            part["text"] for part in content if "text" in part
        ).strip()
        if not insight:
            raise RuntimeError("The insight model returned an empty summary")
        return insight
