"""Deterministic AST-based and AI-assisted Python optimization analyzer."""

import ast
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.debug import OptimizationReport, OptimizationSuggestion
from app.services.llm_service import LLMService


class _LLMOptimizationOut(BaseModel):
    suggestions: List[OptimizationSuggestion] = Field(default_factory=list)
    overall_quality_note: str = ""


def _static_optimizations(code: str) -> OptimizationReport:
    suggestions: List[OptimizationSuggestion] = []

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return OptimizationReport(
            suggestions=[],
            overall_quality_note="Fix syntax errors before running performance and readability optimization checks.",
        )

    for node in ast.walk(tree):
        # 1. Nested loops -> quadratic complexity observation
        if isinstance(node, (ast.For, ast.AsyncFor)):
            has_inner_loop = any(
                isinstance(child, (ast.For, ast.AsyncFor, ast.While))
                for child in ast.iter_child_nodes(node)
            ) or any(
                isinstance(child, (ast.For, ast.AsyncFor))
                for stmt in node.body
                for child in ast.walk(stmt)
                if child is not node
            )
            if has_inner_loop:
                suggestions.append(
                    OptimizationSuggestion(
                        title="Nested Loop Detected",
                        category="complexity",
                        line_number=node.lineno,
                        explanation="Nested iteration over collections can scale quadratically as input size grows.",
                        recommendation="Consider using a dictionary/set lookup or pre-indexing data if checking membership or pairing items.",
                        complexity_note="Estimated O(n * m) or O(n^2) worst-case when iterating full collections.",
                    )
                )
                break

    for node in ast.walk(tree):
        # 2. Range(len(x)) anti-pattern
        if (
            isinstance(node, ast.For)
            and isinstance(node.iter, ast.Call)
            and isinstance(node.iter.func, ast.Name)
            and node.iter.func.id == "range"
            and len(node.iter.args) == 1
            and isinstance(node.iter.args[0], ast.Call)
            and isinstance(node.iter.args[0].func, ast.Name)
            and node.iter.args[0].func.id == "len"
        ):
            suggestions.append(
                OptimizationSuggestion(
                    title="Replace range(len(...)) with Direct Iteration or enumerate()",
                    category="readability",
                    line_number=node.lineno,
                    explanation="Iterating by index via range(len(seq)) is less Pythonic and harder to read.",
                    recommendation="Iterate directly over the sequence ('for item in seq:') or use 'for idx, item in enumerate(seq):'.",
                )
            )
            break

    for node in ast.walk(tree):
        # 3. String concatenation inside loop (+=)
        if isinstance(node, (ast.For, ast.While)):
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.AugAssign)
                    and isinstance(sub.op, ast.Add)
                    and isinstance(sub.value, ast.Constant)
                    and isinstance(sub.value.value, str)
                ):
                    suggestions.append(
                        OptimizationSuggestion(
                            title="String Concatenation in Loop",
                            category="performance",
                            line_number=sub.lineno,
                            explanation="Repeatedly concatenating strings with '+=' inside a loop allocates intermediate string objects.",
                            recommendation="Collect substrings in a list and combine once with ''.join(parts).",
                            complexity_note="Avoids repeated O(k) string copies inside loops.",
                        )
                    )
                    break

    # 4. Suggest type hints if functions have none
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    if funcs and all(f.returns is None for f in funcs):
        suggestions.append(
            OptimizationSuggestion(
                title="Add Python Type Annotations",
                category="readability",
                line_number=funcs[0].lineno,
                explanation="Adding parameter and return type hints improves readability and enables static type checking.",
                recommendation="Annotate function signatures (e.g., 'def average(nums: list[float]) -> float:').",
            )
        )

    note = (
        f"Identified {len(suggestions)} optimization/readability opportunity(ies) via static AST inspection."
        if suggestions
        else "Code structure looks clean with no major AST-level anti-patterns detected."
    )
    return OptimizationReport(suggestions=suggestions, overall_quality_note=note)


def generate_optimization_report(code: str, llm_service: Optional[LLMService] = None) -> OptimizationReport:
    """Combine deterministic AST optimization analysis with optional LLM insights."""
    base_report = _static_optimizations(code)
    if llm_service is None or not llm_service.is_configured:
        return base_report

    system_prompt = (
        "You are a Python performance and code quality reviewer. Suggest practical optimizations, "
        "readability improvements, and unnecessary operations to remove. Only include complexity estimates "
        "when directly justified by the loop/recursion structure."
    )
    user_prompt = f"Review this Python code for optimization opportunities:\n```python\n{code}\n```"
    parsed, _ = llm_service.invoke_structured(_LLMOptimizationOut, system_prompt, user_prompt)
    if parsed:
        existing_titles = {s.title.lower() for s in base_report.suggestions}
        combined = list(base_report.suggestions)
        for item in parsed.suggestions:
            if item.title.lower() not in existing_titles:
                combined.append(item)
        return OptimizationReport(
            suggestions=combined[:8],
            overall_quality_note=parsed.overall_quality_note or base_report.overall_quality_note,
        )
    return base_report
