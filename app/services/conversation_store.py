import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError

from app.services.auth import AuthSettings

logger = logging.getLogger(__name__)


def _dynamodb_compatible(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _dynamodb_compatible(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_dynamodb_compatible(item) for item in value]
    return value


class ConversationNotFoundError(LookupError):
    pass


class ConversationStore:
    def __init__(self, settings: AuthSettings, table=None) -> None:
        self.settings = settings
        self._table = table

    @property
    def table(self):
        if self._table is None:
            dynamodb = boto3.resource(
                "dynamodb",
                region_name=self.settings.aws_region,
            )
            self._table = dynamodb.Table(self.settings.dynamodb_table_name)
        return self._table

    def append_turn(
        self,
        userid: str,
        user_email: str,
        user_name: str,
        conversation_id: str | None,
        question: str,
        response: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        now = datetime.now(timezone.utc)
        timestamp = now.isoformat(timespec="seconds")
        date = now.date().isoformat()
        time = now.strftime("%H:%M:%S UTC")

        if conversation_id is None:
            conversation_id = (
                now.strftime("%Y%m%dT%H%M%S.%fZ")
                + "#"
                + uuid4().hex
            )
        else:
            existing = self.get_conversation(userid, conversation_id)
            if existing is None:
                raise ConversationNotFoundError("Conversation was not found")

        table_response = _dynamodb_compatible({
            "columns": response.get("columns", []),
            "rows": response.get("rows", []),
            "row_count": response.get("row_count", 0),
        })
        if response.get("chart_data") is not None:
            table_response["chart_data"] = _dynamodb_compatible(
                response["chart_data"]
            )
        if response.get("blocked"):
            table_response["blocked"] = True
            table_response["message"] = response.get("message", "")

        entry = {
            "user_message": question,
            "ai_message": response.get("insight")
            or response.get("message")
            or "No summary was returned.",
            "sql": response.get("sql"),
            "table_response": table_response,
            "date": date,
            "time": time,
        }
        if response.get("evaluation") is not None:
            entry["evaluation"] = response["evaluation"]
        if response.get("evaluation_error"):
            entry["evaluation_error"] = response["evaluation_error"]
        title = " ".join(question.split())[:80]
        key = {"userid": userid, "conversationid": conversation_id}
        try:
            self.table.update_item(
                Key=key,
                UpdateExpression=(
                    "SET #messages = list_append(if_not_exists(#messages, :empty), :entry), "
                    "#created_at = if_not_exists(#created_at, :timestamp), "
                    "#updated_at = :timestamp, "
                    "#title = if_not_exists(#title, :title), "
                    "#user_email = if_not_exists(#user_email, :user_email), "
                    "#user_name = if_not_exists(#user_name, :user_name)"
                ),
                ExpressionAttributeNames={
                    "#messages": "messages",
                    "#created_at": "created_at",
                    "#updated_at": "updated_at",
                    "#title": "title",
                    "#user_email": "user_email",
                    "#user_name": "user_name",
                },
                ExpressionAttributeValues={
                    ":empty": [],
                    ":entry": [entry],
                    ":timestamp": timestamp,
                    ":title": title,
                    ":user_email": user_email,
                    ":user_name": user_name,
                },
            )
        except (BotoCoreError, ClientError):
            logger.exception("Could not persist conversation history")
            raise RuntimeError("Could not save conversation history") from None

        return conversation_id, entry

    def list_conversations(self, userid: str) -> list[dict[str, Any]]:
        try:
            result = self.table.query(
                KeyConditionExpression=Key("userid").eq(userid),
                ScanIndexForward=False,
                Limit=50,
                ProjectionExpression=(
                    "#conversationid, #title, #created_at, #updated_at, #messages"
                ),
                ExpressionAttributeNames={
                    "#conversationid": "conversationid",
                    "#title": "title",
                    "#created_at": "created_at",
                    "#updated_at": "updated_at",
                    "#messages": "messages",
                },
            )
        except (BotoCoreError, ClientError):
            logger.exception("Could not load conversation history")
            raise RuntimeError("Could not load conversation history") from None

        conversations = []
        for item in result.get("Items", []):
            messages = item.get("messages", [])
            conversations.append(
                {
                    "conversationid": item["conversationid"],
                    "title": item.get("title", "New conversation"),
                    "created_at": item.get("created_at"),
                    "updated_at": item.get("updated_at"),
                    "turn_count": len(messages),
                }
            )
        return conversations

    def get_conversation(
        self,
        userid: str,
        conversation_id: str,
    ) -> dict[str, Any] | None:
        try:
            result = self.table.get_item(
                Key={"userid": userid, "conversationid": conversation_id}
            )
        except (BotoCoreError, ClientError):
            logger.exception("Could not load conversation")
            raise RuntimeError("Could not load conversation") from None
        return result.get("Item")
