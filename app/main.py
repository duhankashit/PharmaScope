import logging
import os

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agents.insight import InsightAgent
from app.agents.orchestrator import OrchestratorAgent
from app.agents.text_to_sql import TextToSQLAgent
from app.config import Settings
from app.services.database import DatabaseService
from app.services.guardrails import GuardrailsService
from app.services.sql_safety import UnsafeQueryError

logger = logging.getLogger(__name__)
app = FastAPI(
    title="Healthcare SQL Chatbot API",
    description="Convert a natural-language question into a read-only query, return its result table, and summarize the results.",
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
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/query")
def query_database(request: QueryRequest) -> dict:
    try:
        settings = Settings.from_env()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    orchestrator = OrchestratorAgent(
        guardrails_service=GuardrailsService(settings),
        text_to_sql_agent=TextToSQLAgent(settings),
        database_service=DatabaseService(settings),
        insight_agent=InsightAgent(settings),
    )
    try:
        return orchestrator.answer(request.question)
    except UnsafeQueryError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        logger.exception("A model service failed")
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except psycopg.Error as exc:
        logger.exception("Database query failed")
        raise HTTPException(status_code=502, detail="Database query failed") from exc
