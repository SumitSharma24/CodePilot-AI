"""Agent 2: Bug Detection Agent combining deterministic AST/compile/Pylint checks with AI analysis."""

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from app.agents.state import DebuggingState
from app.schemas.debug import BugFinding
from app.services.llm_service import LLMService
from app.services.static_analyzer import run_static_analysis


class _LLMBugList(BaseModel):
    bugs: List[BugFinding] = Field(default_factory=list)


class BugDetectionAgent:
    """Detects syntax, runtime, logical, edge-case, and unsafe patterns in Python code."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service

    def run(self, state: DebuggingState) -> Dict[str, Any]:
        code = state["original_code"]
        static_res = run_static_analysis(code)
        bugs = list(static_res.bugs)
        analysis_mode = "static_fallback"
        llm_status = "LLM API key not configured; deterministic AST/compile/Pylint checks completed."

        if self.llm_service.is_configured:
            system_prompt = (
                "You are Agent 2 (Bug Detection Agent) in a Python debugging system. "
                "Identify logical errors, off-by-one bugs, missing edge-case guards, type mismatches, "
                "and runtime risks beyond basic syntax. Mark every finding with source='ai_model'. "
                "Be accurate; do not invent bugs that do not exist."
            )
            static_summary = "\n".join(
                f"- Line {b.line_number}: {b.title} ({b.category}) - {b.description}"
                for b in bugs
            ) or "None"
            user_prompt = (
                f"Static analysis already found:\n{static_summary}\n\n"
                f"Analyze this Python code for additional logical/runtime/edge-case bugs:\n```python\n{code}\n```"
            )
            ai_res, status_msg = self.llm_service.invoke_structured(_LLMBugList, system_prompt, user_prompt)
            llm_status = status_msg
            if ai_res is not None:
                analysis_mode = "hybrid_ai"
                seen = {(b.line_number, b.title.lower()) for b in bugs}
                for ai_bug in ai_res.bugs:
                    ai_bug.source = "ai_model"
                    key = (ai_bug.line_number, ai_bug.title.lower())
                    if key not in seen:
                        bugs.append(ai_bug)
                        seen.add(key)

        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": state["attempt"],
                "agent_name": "Bug Detection Agent",
                "status": "completed",
                "summary": f"Detected {len(bugs)} issue(s) (syntax_valid={static_res.syntax_valid}, mode={analysis_mode}).",
            }
        )

        return {
            "syntax_valid": static_res.syntax_valid,
            "detected_bugs": [b.model_dump() for b in bugs],
            "pylint_warnings": static_res.pylint_warnings,
            "code_metrics": static_res.metrics,
            "analysis_mode": analysis_mode,
            "llm_status": llm_status,
            "agent_trace": trace,
        }
