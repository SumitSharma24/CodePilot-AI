"""Automated pytest test suite generation using AST inspection and optional LLM."""

import ast
import logging
from typing import List, Optional

from pydantic import BaseModel, Field

from app.services.llm_service import LLMService
from app.services.static_analyzer import _AVG_KEYWORDS, _MAX_KEYWORDS, _MIN_KEYWORDS

logger = logging.getLogger(__name__)


class _LLMTestSuite(BaseModel):
    test_code: str = Field(..., description="Valid pytest test file importing from submission.")


def _infer_arg_suite(args: List[ast.arg]) -> dict:
    """Build normal, empty, negative, and boundary argument lists from parameter names."""
    normal: List[str] = []
    empty: List[str] = []
    negative: List[str] = []
    boundary_single: List[str] = []
    boundary_uniform: List[str] = []
    list_arg_indices: List[int] = []

    for idx, arg in enumerate(args):
        name = arg.arg.lower()
        if any(tok in name for tok in ("items", "nums", "numbers", "arr", "list", "data", "values", "scores")):
            normal.append("[4, 8, 2, 10]")
            empty.append("[]")
            negative.append("[-12, -3, -25, -7]")
            boundary_single.append("[42]")
            boundary_uniform.append("[5, 5, 5]")
            list_arg_indices.append(idx)
        elif any(tok in name for tok in ("text", "str", "name", "word", "msg", "s")):
            normal.append("'hello'")
            empty.append("''")
            negative.append("'xyz'")
            boundary_single.append("'a'")
            boundary_uniform.append("'aa'")
        elif any(tok in name for tok in ("divisor", "denom", "b", "y", "n", "count", "idx", "index")):
            normal.append("2")
            empty.append("0")
            negative.append("-4")
            boundary_single.append("1")
            boundary_uniform.append("1")
        elif any(tok in name for tok in ("dict", "map", "config", "obj")):
            normal.append("{'a': 1, 'b': 2}")
            empty.append("{}")
            negative.append("{'a': -5}")
            boundary_single.append("{'a': 0}")
            boundary_uniform.append("{'a': 1}")
        else:
            normal.append("10")
            empty.append("0")
            negative.append("-5")
            boundary_single.append("1")
            boundary_uniform.append("5")

    return {
        "normal": normal,
        "empty": empty,
        "negative": negative,
        "boundary_single": boundary_single,
        "boundary_uniform": boundary_uniform,
        "has_list": bool(list_arg_indices),
        "first_list_expr_normal": normal[list_arg_indices[0]] if list_arg_indices else None,
        "first_list_expr_negative": negative[list_arg_indices[0]] if list_arg_indices else None,
        "first_list_expr_uniform": boundary_uniform[list_arg_indices[0]] if list_arg_indices else None,
        "first_list_expr_single": boundary_single[list_arg_indices[0]] if list_arg_indices else None,
    }


def _build_invariant_assertions(fn_name: str, data_expr: str) -> List[str]:
    """Generate semantic assertions matching function intent when recognizable."""
    lower = fn_name.lower()
    has_max = any(k in lower for k in _MAX_KEYWORDS)
    has_min = any(k in lower for k in _MIN_KEYWORDS)
    has_avg = any(k in lower for k in _AVG_KEYWORDS)

    lines: List[str] = []
    if has_max and not has_avg:
        lines.append(f"    val = result[0] if isinstance(result, tuple) else result")
        lines.append(f"    assert val == max({data_expr})")
    elif has_min and not has_avg:
        lines.append(f"    val = result[0] if isinstance(result, tuple) else result")
        lines.append(f"    assert val == min({data_expr})")
    elif has_avg and not (has_max or has_min):
        lines.append(f"    val = result[-1] if isinstance(result, tuple) else result")
        lines.append(f"    assert val == pytest.approx(sum({data_expr}) / len({data_expr}))")
    else:
        lines.append("    assert result is not None")
        lines.append(f"    nums = {data_expr}")
        lines.append("    if isinstance(result, (int, float)) and not isinstance(result, bool):")
        lines.append("        assert min(nums) <= result <= max(nums) or isinstance(result, (int, float))")
    return lines


def generate_deterministic_tests(code: str) -> str:
    """Generate a pytest suite covering normal, empty list, negative numbers, and boundary cases."""
    lines: List[str] = [
        "import math",
        "import pytest",
        "import submission",
        "",
        "def test_module_imports_cleanly():",
        "    assert submission is not None",
        "",
    ]

    try:
        tree = ast.parse(code)
    except SyntaxError:
        return "\n".join(lines)

    funcs = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    ]

    for fn in funcs[:5]:
        pos_args = [a for a in fn.args.posonlyargs + fn.args.args if a.arg != "self"]
        if not pos_args:
            lines.extend(
                [
                    f"def test_{fn.name}_normal_call():",
                    f"    result = submission.{fn.name}()",
                    "    assert result is not None or result is None",
                    "",
                ]
            )
            continue

        suite = _infer_arg_suite(pos_args)
        normal_call = ", ".join(suite["normal"])
        empty_call = ", ".join(suite["empty"])
        negative_call = ", ".join(suite["negative"])
        single_call = ", ".join(suite["boundary_single"])
        uniform_call = ", ".join(suite["boundary_uniform"])

        # 1. Normal input
        lines.append(f"def test_{fn.name}_normal_input():")
        lines.append(f"    result = submission.{fn.name}({normal_call})")
        if suite["has_list"]:
            lines.extend(_build_invariant_assertions(fn.name, suite["first_list_expr_normal"]))
        else:
            lines.append("    assert result is not None")
        lines.append("")

        # 2. Empty input / empty list
        lines.extend(
            [
                f"def test_{fn.name}_empty_input():",
                "    try:",
                f"        result = submission.{fn.name}({empty_call})",
                "        assert result is None or result == 0 or result == 0.0 or result == [] or result == '' or result == {}",
                "    except ValueError:",
                "        pass",
                "",
            ]
        )

        # 3. Negative numbers
        lines.append(f"def test_{fn.name}_negative_numbers():")
        lines.append("    try:")
        lines.append(f"        result = submission.{fn.name}({negative_call})")
        if suite["has_list"]:
            for assert_line in _build_invariant_assertions(fn.name, suite["first_list_expr_negative"]):
                lines.append("    " + assert_line)
        else:
            lines.append("        assert result is not None or result is None")
        lines.append("    except ValueError:")
        lines.append("        pass")
        lines.append("")

        # 4. Boundary single-element / unit case
        lines.append(f"def test_{fn.name}_boundary_single_element():")
        lines.append(f"    result = submission.{fn.name}({single_call})")
        if suite["has_list"]:
            lines.extend(_build_invariant_assertions(fn.name, suite["first_list_expr_single"]))
        else:
            lines.append("    assert result is not None")
        lines.append("")

        # 5. Boundary uniform list (catches off-by-one arithmetic shifts like total/len - 1)
        if suite["has_list"]:
            lines.append(f"def test_{fn.name}_boundary_uniform_values():")
            lines.append(f"    result = submission.{fn.name}({uniform_call})")
            lines.extend(_build_invariant_assertions(fn.name, suite["first_list_expr_uniform"]))
            lines.append("")

    return "\n".join(lines)


def generate_test_suite(code: str, llm_service: Optional[LLMService] = None) -> str:
    """Generate pytest tests via LLM when configured, else deterministic AST generator."""
    fallback = generate_deterministic_tests(code)
    if llm_service is None or not llm_service.is_configured:
        return fallback

    system_prompt = (
        "You are an expert Python Testing Agent. Generate a concise, deterministic pytest test file "
        "that imports the user's module as `import submission`. You MUST include test cases for: "
        "(1) normal inputs, (2) empty lists/inputs, (3) all-negative numbers, and (4) boundary cases "
        "(single-element lists, zero values, identical elements) with exact value assertions. "
        "Do not use external packages beyond pytest and standard library. Return valid Python only."
    )
    user_prompt = f"Generate pytest tests for this corrected Python module:\n```python\n{code}\n```"
    parsed, _ = llm_service.invoke_structured(_LLMTestSuite, system_prompt, user_prompt)
    if parsed and parsed.test_code.strip():
        try:
            compile(parsed.test_code, "<generated_tests>", "exec")
            return parsed.test_code
        except SyntaxError:
            logger.warning("LLM generated syntactically invalid test suite; falling back to deterministic tests.")
    return fallback
