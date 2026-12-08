import logging
import os
import hmac
from typing import Any

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agents.evaluation import EvaluationAgent
from app.agents.insight import InsightAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.text_to_sql import TextToSQLAgent
from app.config import Settings
from app.services.auth import (
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    AuthSettings,
    create_session_token,
    read_session_user,
    verify_password,
)
from app.services.conversation_store import (
    ConversationNotFoundError,
    ConversationStore,
)
from app.services.database import DatabaseService
from app.services.guardrails import GuardrailsService
from app.services.sql_safety import UnsafeQueryError

logger = logging.getLogger(__name__)
app = FastAPI(
    title="Healthcare SQL Chatbot API",
    description=(
        "Convert a natural-language question into a read-only query, return its "
        "result table, summarize the results, and provide LLM satisfaction scores."
    ),
    version="0.1.0",
)
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=128)


def get_authenticated_user(request: Request) -> dict[str, str]:
    try:
        auth_settings = AuthSettings.from_env()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    user = read_session_user(
        request.cookies.get(SESSION_COOKIE_NAME),
        auth_settings,
    )
    if user is None:
        raise HTTPException(status_code=401, detail="Please sign in to continue")
    return user


def get_auth_settings() -> AuthSettings:
    try:
        return AuthSettings.from_env()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/login")
def login(request: LoginRequest, response: Response) -> dict[str, Any]:
    auth_settings = get_auth_settings()
    email_matches = hmac.compare_digest(
        request.email.strip().casefold().encode("utf-8"),
        auth_settings.user_email.casefold().encode("utf-8"),
    )
    if not email_matches or not verify_password(
        request.password,
        auth_settings.password_hash,
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(auth_settings),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=auth_settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return {
        "user": {
            "userid": auth_settings.user_id,
            "name": auth_settings.user_name,
            "email": auth_settings.user_email,
        }
    }


@app.get("/auth/me")
def current_user(
    user: dict[str, str] = Depends(get_authenticated_user),
) -> dict[str, dict[str, str]]:
    return {"user": user}


@app.post("/auth/logout", dependencies=[Depends(get_authenticated_user)])
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=get_auth_settings().cookie_secure,
        samesite="lax",
        path="/",
    )
    return {"status": "signed out"}


@app.post("/query")
def query_database(
    request: QueryRequest,
    user: dict[str, str] = Depends(get_authenticated_user),
) -> dict[str, Any]:
    auth_settings = get_auth_settings()
    conversation_store = ConversationStore(auth_settings)
    if request.conversation_id:
        try:
            existing_conversation = conversation_store.get_conversation(
                user["userid"],
                request.conversation_id,
            )
        except RuntimeError as exc:
            logger.exception("Could not validate conversation")
            raise HTTPException(
                status_code=503,
                detail="Could not load conversation history",
            ) from exc
        if existing_conversation is None:
            raise HTTPException(status_code=404, detail="Conversation was not found")

    try:
        settings = Settings.from_env()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    orchestrator = OrchestratorAgent(
        guardrails_service=GuardrailsService(settings),
        text_to_sql_agent=TextToSQLAgent(settings),
        database_service=DatabaseService(settings),
        insight_agent=InsightAgent(settings),
        evaluation_agent=EvaluationAgent(settings),
    )
    try:
        result = orchestrator.answer(request.question)
    except UnsafeQueryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.exception("A model service failed")
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except psycopg.Error as exc:
        logger.exception("Database query failed")
        raise HTTPException(status_code=502, detail="Database query failed") from exc

    try:
        conversation_id, history_entry = conversation_store.append_turn(
            userid=user["userid"],
            user_email=user["email"],
            user_name=user["name"],
            conversation_id=request.conversation_id,
            question=request.question,
            response=result,
        )
    except ConversationNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.exception("Conversation history persistence failed")
        raise HTTPException(
            status_code=503,
            detail="The query ran, but conversation history could not be saved",
        ) from exc

    return {
        **result,
        "conversation_id": conversation_id,
        "history_entry": history_entry,
    }


@app.get("/conversations")
def list_conversations(
    user: dict[str, str] = Depends(get_authenticated_user),
) -> dict[str, list[dict[str, Any]]]:
    try:
        conversations = ConversationStore(
            get_auth_settings()
        ).list_conversations(user["userid"])
    except RuntimeError as exc:
        logger.exception("Could not load conversation history")
        raise HTTPException(
            status_code=503,
            detail="Could not load conversation history",
        ) from exc
    return {"conversations": jsonable_encoder(conversations)}


@app.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: dict[str, str] = Depends(get_authenticated_user),
) -> dict[str, Any]:
    try:
        conversation = ConversationStore(
            get_auth_settings()
        ).get_conversation(user["userid"], conversation_id)
    except RuntimeError as exc:
        logger.exception("Could not load conversation")
        raise HTTPException(
            status_code=503,
            detail="Could not load conversation",
        ) from exc
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation was not found")
    return {"conversation": jsonable_encoder(conversation)}
