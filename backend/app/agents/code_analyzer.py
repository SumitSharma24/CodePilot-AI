"""Agent 3: Code Analysis Agent explaining bugs, program logic, and beginner-friendly concepts."""

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from app.agents.state import DebuggingState
from app.schemas.debug import BugExplanation
from app.services.llm_service import LLMService


class _LLMAnalysisOut(BaseModel):
    summary: str
    beginner_summary: str
    intended_behavior: str
    logic_analysis: str
    edge_cases_identified: List[str] = Field(default_factory=list)
    bug_explanations: List[BugExplanation] = Field(default_factory=list)


def _beginner_template(bug: Dict[str, Any]) -> BugExplanation:
    title = bug.get("title", "Code Issue")
    category = bug.get("category", "general")
    line = bug.get("line_number")
    desc = bug.get("description", "")
    res = bug.get("suggested_resolution", "")
    line_txt = f" on line {line}" if line else ""
    lowered = title.lower()

    if category == "syntax_error":
        beginner = (
            f"Python could not read your code{line_txt} because of a grammar mistake "
            "(like a missing colon ':' or an unclosed bracket). Python checks grammar before running any line."
        )
        example = "Example: `if x > 0:` needs a colon at the end, not `if x > 0`."
        why_failed = "Python's parser stopped before executing the program because a syntax rule was broken."
        why_works = "Fixing the syntax lets Python parse and run the program."
    elif "off-by-one" in lowered or "indexerror" in lowered:
        beginner = (
            f"Your loop or index access{line_txt} reaches one step past the end of the list (or accesses an empty list). "
            "Because Python lists start at index 0, a list of length 5 only has valid indices 0, 1, 2, 3, and 4."
        )
        example = "Example: For `nums = [10, 20, 30]`, `range(len(nums) + 1)` tries index 3, causing `IndexError`."
        why_failed = "Accessing an index >= `len(list)` crashes Python with `IndexError`."
        why_works = "Stopping at `range(len(nums))` (or checking `if not nums:`) keeps every index within bounds."
    elif "reversed comparison" in lowered:
        beginner = (
            f"The comparison{line_txt} points the wrong way! It updates the 'largest' value when it sees a SMALLER number "
            "(or updates 'smallest' when it sees a LARGER number), giving the opposite answer."
        )
        example = "Example: `if num > largest:` finds the biggest number; `if num < largest:` finds the smallest!"
        why_failed = "The `<` and `>` operators were flipped relative to the function's goal."
        why_works = "Flipping the comparison ensures the variable updates only when a genuinely larger (or smaller) item appears."
    elif "initial value" in lowered:
        beginner = (
            f"Starting your tracker at `0`{line_txt} breaks when the input contains only negative numbers (for max) "
            "or only positive numbers (for min), because `0` beats every negative number even though `0` wasn't in the list!"
        )
        example = "Example: For `[-5, -2, -10]`, starting at `largest = 0` wrongly returns `0` instead of `-2`."
        why_failed = "A hardcoded starting value of `0` is not guaranteed to be inside the input list."
        why_works = "Initializing from the first element (`nums[0]`) after an empty-list check works for positive and negative numbers."
    elif "mathematical logic" in lowered or "parentheses" in lowered:
        beginner = (
            f"The math expression{line_txt} changes the true value (for example, subtracting 1 after dividing by length, "
            "or forgetting parentheses around addition before division)."
        )
        example = "Example: `total / len(nums) - 1` subtracts 1 from the average; `(a + b) / 2` needs parentheses."
        why_failed = "Operator precedence or an extra arithmetic offset produced an incorrect numerical result."
        why_works = "Removing the unintended offset or adding parentheses computes the exact formula."
    elif "zero" in lowered or "empty" in lowered:
        beginner = (
            f"Your code{line_txt} divides by a value that could be zero (such as the length of an empty list `[]`). "
            "In math and Python, dividing by zero immediately crashes with `ZeroDivisionError`."
        )
        example = "Example: `sum([]) / len([])` tries `0 / 0`, crashing the program."
        why_failed = "No guard checked whether the divisor or collection was empty before dividing."
        why_works = "Checking `if not items:` or `if divisor == 0:` handles empty/zero inputs safely first."
    elif "mutable default" in lowered:
        beginner = (
            f"Your function{line_txt} uses `[]` or `{{}}` as a default parameter. "
            "Python creates that default container only once, so every call shares the same object!"
        )
        example = "Example: Use `def add_item(item, bucket=None):` and set `bucket = [] if bucket is None else bucket`."
        why_failed = "Later calls reused leftover items from earlier calls."
        why_works = "Using `None` creates a fresh list/dict on each call."
    elif "infinite loop" in lowered:
        beginner = (
            f"The loop{line_txt} says `while True`, which runs forever unless something inside stops it with `break` or `return`."
        )
        example = "Example: Add a counter limit or `if condition: break` inside the loop."
        why_failed = "Without an exit condition, the program never terminates."
        why_works = "Adding an exit condition guarantees the loop finishes."
    else:
        beginner = f"There is an issue{line_txt}: {desc} To make the code reliable, {res.lower()}"
        example = "Tip: Test with normal inputs, empty lists `[]`, negative numbers, and single-item lists."
        why_failed = desc
        why_works = res

    return BugExplanation(
        bug_title=title,
        standard_explanation=f"{desc} Recommended action: {res}",
        beginner_explanation=beginner,
        small_example=example,
        why_original_failed=why_failed,
        why_fix_works=why_works,
    )


class CodeAnalysisAgent:
    """Understands code intent, analyzes edge cases, and produces standard + beginner explanations."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service

    def run(self, state: DebuggingState) -> Dict[str, Any]:
        code = state["original_code"]
        bugs = state.get("detected_bugs", [])
        metrics = state.get("code_metrics", {})

        if not bugs:
            summary = "No static syntax or AST bug patterns were detected in the submitted code."
            beginner_summary = (
                "Python can read your code cleanly and no obvious crash or logic patterns were spotted statically. "
                "Automated tests will still check normal, empty, negative, and boundary inputs."
            )
        else:
            summary = f"Identified {len(bugs)} issue(s) across {metrics.get('line_count', 0)} line(s) of Python code."
            beginner_summary = (
                f"We found {len(bugs)} issue(s) in your code that can cause crashes or wrong answers "
                "(such as off-by-one bounds, wrong math, flipped comparisons, or empty/negative edge cases). "
                "Review each plain-English breakdown below."
            )

        edge_cases = [
            "Empty collections ([], '', {}) passed to functions",
            "All-negative number lists (e.g., [-5, -2, -10])",
            "Single-element collections ([42]) and zero divisors",
            "Loop upper bounds (len(items) vs len(items) + 1)",
        ]
        bug_explanations = [_beginner_template(b) for b in bugs]
        intended = (
            f"Python module containing {metrics.get('function_count', 0)} function(s) and "
            f"{metrics.get('class_count', 0)} class(es)."
        )
        logic_analysis = (
            "Analyzed AST loop bounds, arithmetic precedence/offsets, extremum tracking comparisons and initializers, "
            "division guards, default arguments, and return paths."
        )
        analysis_mode = state.get("analysis_mode", "static_fallback")
        llm_status = state.get("llm_status", "")

        if self.llm_service.is_configured:
            system_prompt = (
                "You are Agent 3 (Code Analysis Agent). Explain the submitted Python code's intended logic, "
                "edge cases (empty lists, negative numbers, single items), and every detected bug. "
                "Provide BOTH concise technical explanations and beginner-friendly English explanations."
            )
            bugs_text = "\n".join(
                f"- Line {b.get('line_number')}: {b.get('title')} - {b.get('description')}"
                for b in bugs
            ) or "None"
            user_prompt = (
                f"Code:\n```python\n{code}\n```\n\nDetected bugs:\n{bugs_text}\n\n"
                f"Beginner mode active: {state.get('beginner_mode', False)}"
            )
            ai_out, status_msg = self.llm_service.invoke_structured(_LLMAnalysisOut, system_prompt, user_prompt)
            llm_status = status_msg
            if ai_out is not None:
                analysis_mode = "hybrid_ai"
                summary = ai_out.summary
                beginner_summary = ai_out.beginner_summary
                intended = ai_out.intended_behavior
                logic_analysis = ai_out.logic_analysis
                if ai_out.edge_cases_identified:
                    edge_cases = ai_out.edge_cases_identified
                if ai_out.bug_explanations:
                    bug_explanations = ai_out.bug_explanations

        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": state["attempt"],
                "agent_name": "Code Analysis Agent",
                "status": "completed",
                "summary": f"Generated standard & beginner explanations ({analysis_mode}) for {len(bug_explanations)} issue(s).",
            }
        )

        return {
            "explanations": {
                "summary": summary,
                "beginner_summary": beginner_summary,
                "intended_behavior": intended,
                "logic_analysis": logic_analysis,
                "edge_cases_identified": edge_cases,
                "bug_explanations": [be.model_dump() for be in bug_explanations],
                "fix_changes_summary": [],
                "analysis_mode": analysis_mode,
                "llm_status": llm_status,
            },
            "analysis_mode": analysis_mode,
            "llm_status": llm_status,
            "agent_trace": trace,
        }
