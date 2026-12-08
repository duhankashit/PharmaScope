import logging
from typing import Any, NotRequired, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.evaluation import EvaluationAgent
from app.agents.insight import InsightAgent
from app.agents.text_to_sql import TextToSQLAgent
from app.services.chart_data import build_chart_data
from app.services.database import DatabaseService
from app.services.guardrails import GuardrailsService, OUT_OF_SCOPE_MESSAGE

logger = logging.getLogger(__name__)


class QueryState(TypedDict):
    question: str
    in_scope: NotRequired[bool]
    sql: NotRequired[str]
    result: NotRequired[dict[str, Any]]
    insight: NotRequired[str]
    evaluation: NotRequired[dict[str, int]]
    evaluation_error: NotRequired[str]
    response: NotRequired[dict[str, Any]]


class OrchestratorAgent:
    def __init__(
        self,
        guardrails_service: GuardrailsService,
        text_to_sql_agent: TextToSQLAgent,
        database_service: DatabaseService,
        insight_agent: InsightAgent,
        evaluation_agent: EvaluationAgent,
    ) -> None:
        self.guardrails_service = guardrails_service
        self.text_to_sql_agent = text_to_sql_agent
        self.database_service = database_service
        self.insight_agent = insight_agent
        self.evaluation_agent = evaluation_agent
        self.graph = self._build_graph()

    def _build_graph(self):
        workflow = StateGraph(QueryState)
        workflow.add_node("guardrails", self._check_scope)
        workflow.add_node("blocked_response", self._blocked_response)
        workflow.add_node("text_to_sql", self._generate_sql)
        workflow.add_node("execute_query", self._execute_query)
        workflow.add_node("generate_insight", self._generate_insight)
        workflow.add_node("evaluate_response", self._evaluate_response)
        workflow.add_node("result_response", self._result_response)

        workflow.add_edge(START, "guardrails")
        workflow.add_conditional_edges(
            "guardrails",
            self._route_after_guardrails,
            {
                "in_scope": "text_to_sql",
                "out_of_scope": "blocked_response",
            },
        )
        workflow.add_edge("blocked_response", END)
        workflow.add_edge("text_to_sql", "execute_query")
        workflow.add_edge("execute_query", "generate_insight")
        workflow.add_edge("generate_insight", "evaluate_response")
        workflow.add_edge("evaluate_response", "result_response")
        workflow.add_edge("result_response", END)
        return workflow.compile()

    def _check_scope(self, state: QueryState) -> dict[str, bool]:
        return {
            "in_scope": self.guardrails_service.is_in_scope(state["question"])
        }

    @staticmethod
    def _route_after_guardrails(state: QueryState) -> str:
        return "in_scope" if state["in_scope"] else "out_of_scope"

    @staticmethod
    def _blocked_response(state: QueryState) -> dict[str, dict[str, Any]]:
        return {
            "response": {
                "question": state["question"],
                "blocked": True,
                "message": OUT_OF_SCOPE_MESSAGE,
            }
        }

    def _generate_sql(self, state: QueryState) -> dict[str, str]:
        return {
            "sql": self.text_to_sql_agent.generate_sql(state["question"])
        }

    def _execute_query(self, state: QueryState) -> dict[str, dict[str, Any]]:
        return {
            "result": self.database_service.run_read_query(state["sql"])
        }

    def _generate_insight(self, state: QueryState) -> dict[str, str]:
        return {
            "insight": self.insight_agent.summarize(
                state["question"],
                state["result"],
            )
        }

    def _evaluate_response(self, state: QueryState) -> dict[str, Any]:
        try:
            return {
                "evaluation": self.evaluation_agent.evaluate(
                    question=state["question"],
                    sql=state["result"].get("sql", state["sql"]),
                    result=state["result"],
                    answer=state["insight"],
                )
            }
        except RuntimeError:
            logger.exception(
                "Response evaluation failed; returning the answer without scores"
            )
            return {
                "evaluation_error": (
                    "Evaluation unavailable. The answer was still generated."
                )
            }

    @staticmethod
    def _result_response(
        state: QueryState,
    ) -> dict[str, dict[str, Any]]:
        response = {
            "question": state["question"],
            "blocked": False,
            **state["result"],
            "insight": state["insight"],
            "evaluation": state.get("evaluation"),
            **(
                {"evaluation_error": state["evaluation_error"]}
                if "evaluation_error" in state
                else {}
            ),
        }
        chart_data = build_chart_data(state["result"])
        if chart_data is not None:
            response["chart_data"] = chart_data
        return {"response": response}

    def answer(self, question: str) -> dict[str, Any]:
        state = self.graph.invoke({"question": question})
        response = state.get("response")
        if response is None:
            raise RuntimeError("The query workflow completed without a response")
        return response
