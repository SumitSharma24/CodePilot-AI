"""Agent 1: Orchestrator Agent coordinating the 6-agent LangGraph debugging workflow."""

import uuid
from typing import Any, Dict, Literal, Optional

from langgraph.graph import END, START, StateGraph

from app.agents.bug_detector import BugDetectionAgent
from app.agents.code_analyzer import CodeAnalysisAgent
from app.agents.code_fixer import CodeFixingAgent
from app.agents.state import DebuggingState
from app.agents.testing_agent import TestingAgent
from app.agents.validation_agent import ValidationAgent
from app.core.config import Settings, get_settings
from app.services.docker_sandbox import DockerSandboxService
from app.services.llm_service import LLMService
from app.services.optimization_service import generate_optimization_report


class OrchestratorAgent:
    """Builds and executes the LangGraph StateGraph across all six specialized agents."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        llm_service: Optional[LLMService] = None,
        sandbox_service: Optional[DockerSandboxService] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.llm_service = llm_service or LLMService(self.settings)
        self.sandbox_service = sandbox_service or DockerSandboxService(self.settings)

        self.bug_detector = BugDetectionAgent(self.llm_service)
        self.code_analyzer = CodeAnalysisAgent(self.llm_service)
        self.code_fixer = CodeFixingAgent(self.llm_service)
        self.testing_agent = TestingAgent(self.llm_service, self.sandbox_service)
        self.validation_agent = ValidationAgent()

        self.graph = self._build_graph()

    def _orchestrator_init(self, state: DebuggingState) -> Dict[str, Any]:
        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": 1,
                "agent_name": "Orchestrator Agent",
                "status": "initialized",
                "summary": f"Initialized LangGraph debugging workflow (max_attempts={state['max_attempts']}).",
            }
        )
        return {"attempt": 1, "should_retry": False, "retry_feedback": "", "agent_trace": trace}

    def _prepare_retry(self, state: DebuggingState) -> Dict[str, Any]:
        next_attempt = state["attempt"] + 1
        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": next_attempt,
                "agent_name": "Orchestrator Agent",
                "status": "retrying",
                "summary": f"Routing back to Code Fixing Agent for attempt {next_attempt}/{state['max_attempts']}.",
            }
        )
        return {"attempt": next_attempt, "should_retry": False, "agent_trace": trace}

    def _orchestrator_finalize(self, state: DebuggingState) -> Dict[str, Any]:
        target_code = state.get("corrected_code") or state["original_code"]
        opt_report = generate_optimization_report(target_code, self.llm_service)
        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": state["attempt"],
                "agent_name": "Orchestrator Agent",
                "status": state.get("final_status", "completed"),
                "summary": f"Workflow finalized with status='{state.get('final_status')}' after {state['attempt']} attempt(s).",
            }
        )
        return {
            "optimization_report": opt_report.model_dump(),
            "agent_trace": trace,
        }

    @staticmethod
    def _route_after_validation(state: DebuggingState) -> Literal["prepare_retry", "orchestrator_finalize"]:
        if state.get("should_retry") and state.get("attempt", 1) < state.get("max_attempts", 3):
            return "prepare_retry"
        return "orchestrator_finalize"

    def _build_graph(self):
        workflow = StateGraph(DebuggingState)

        workflow.add_node("orchestrator_init", self._orchestrator_init)
        workflow.add_node("bug_detection", self.bug_detector.run)
        workflow.add_node("code_analysis", self.code_analyzer.run)
        workflow.add_node("code_fixing", self.code_fixer.run)
        workflow.add_node("testing", self.testing_agent.run)
        workflow.add_node("validation", self.validation_agent.run)
        workflow.add_node("prepare_retry", self._prepare_retry)
        workflow.add_node("orchestrator_finalize", self._orchestrator_finalize)

        workflow.add_edge(START, "orchestrator_init")
        workflow.add_edge("orchestrator_init", "bug_detection")
        workflow.add_edge("bug_detection", "code_analysis")
        workflow.add_edge("code_analysis", "code_fixing")
        workflow.add_edge("code_fixing", "testing")
        workflow.add_edge("testing", "validation")

        workflow.add_conditional_edges(
            "validation",
            self._route_after_validation,
            {
                "prepare_retry": "prepare_retry",
                "orchestrator_finalize": "orchestrator_finalize",
            },
        )
        workflow.add_edge("prepare_retry", "code_fixing")
        workflow.add_edge("orchestrator_finalize", END)

        return workflow.compile()

    def run_workflow(
        self,
        code: str,
        beginner_mode: bool = False,
        run_tests: bool = True,
        filename: str = "submission.py",
        session_id: Optional[str] = None,
    ) -> DebuggingState:
        """Execute the complete multi-agent debugging workflow synchronously."""
        initial_state: DebuggingState = {
            "session_id": session_id or str(uuid.uuid4()),
            "filename": filename,
            "original_code": code,
            "beginner_mode": beginner_mode,
            "run_tests": run_tests,
            "attempt": 1,
            "max_attempts": self.settings.MAX_FIX_ATTEMPTS,
            "should_retry": False,
            "retry_feedback": "",
            "final_status": "pending",
            "syntax_valid": False,
            "detected_bugs": [],
            "pylint_warnings": [],
            "code_metrics": {},
            "explanations": {},
            "corrected_code": code,
            "fix_changes_summary": [],
            "generated_test_code": "",
            "test_results": {},
            "verification": {},
            "validation_notes": "",
            "optimization_report": {},
            "agent_trace": [],
            "analysis_mode": "static_fallback",
            "llm_status": "",
        }
        return self.graph.invoke(initial_state)
