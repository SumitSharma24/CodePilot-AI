"""Agent 4: Code Fixing Agent generating corrected Python code while preserving intended functionality."""

import ast
import re
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from app.agents.state import DebuggingState
from app.services.llm_service import LLMService
from app.services.static_analyzer import _extract_len_arg_name, _is_len_call, _name_role


class _LLMCodeFixOut(BaseModel):
    corrected_code: str = Field(..., description="Complete corrected Python source code.")
    changes_summary: List[str] = Field(default_factory=list)


_BLOCK_HEADER_RE = re.compile(
    r"^(\s*)(def|async\s+def|class|if|elif|else|for|async\s+for|while|try|except(?:\s+[^:]+)?|finally|with)\b([^:#\n]*)$"
)
_IF_SINGLE_EQ_RE = re.compile(r"^(\s*(?:if|elif|while)\s+[^=!<>\n]+)\s=\s([^=].*:)$")
_RANGE_PLUS_ONE_RE = re.compile(r"range\(\s*(len\([^)]+\))\s*\+\s*\d+\s*\)")
_RANGE_ONE_PLUS_RE = re.compile(r"range\(\s*\d+\s*\+\s*(len\([^)]+\))\s*\)")


def _try_compile(code: str) -> bool:
    try:
        compile(code, "<candidate_fix>", "exec")
        return True
    except SyntaxError:
        return False


def _deterministic_syntax_repair(code: str) -> Tuple[str, List[str]]:
    """Attempt safe, minimal syntax repairs (missing colons, accidental '=' in conditionals)."""
    lines = code.splitlines()
    changes: List[str] = []

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        eq_match = _IF_SINGLE_EQ_RE.match(line)
        if eq_match:
            lines[idx] = f"{eq_match.group(1)} == {eq_match.group(2)}"
            changes.append(f"Line {idx + 1}: Replaced assignment '=' with comparison '==' in conditional.")
            continue

        header_match = _BLOCK_HEADER_RE.match(line)
        if header_match and not stripped.endswith(":") and not stripped.endswith("\\"):
            if stripped.count("(") == stripped.count(")") and stripped.count("[") == stripped.count("]"):
                lines[idx] = line.rstrip() + ":"
                changes.append(f"Line {idx + 1}: Added missing ':' at end of compound statement.")

    repaired = "\n".join(lines) + ("\n" if code.endswith("\n") else "")
    if _try_compile(repaired):
        return repaired, changes
    return code, []


def _infer_collection_param(node: ast.FunctionDef) -> Optional[str]:
    """Find the most likely collection parameter in a function."""
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id == "len":
            if sub.args and isinstance(sub.args[0], ast.Name):
                return sub.args[0].id
        if isinstance(sub, ast.For) and isinstance(sub.iter, ast.Name):
            return sub.iter.id
    for arg in node.args.posonlyargs + node.args.args:
        lower = arg.arg.lower()
        if any(tok in lower for tok in ("num", "item", "arr", "list", "data", "val", "seq")):
            return arg.arg
    return None


def _apply_deterministic_fixes(
    code: str,
    bugs: List[Dict[str, Any]],
    retry_feedback: str = "",
) -> Tuple[str, List[str]]:
    """Apply conservative, intent-preserving deterministic fixes based on AST/static findings."""
    current = code
    changes: List[str] = []

    if not _try_compile(current):
        current, syntax_changes = _deterministic_syntax_repair(current)
        changes.extend(syntax_changes)

    if not _try_compile(current):
        return current, changes

    lines = current.splitlines()

    # Pass 1: Line-level deterministic cleanups
    for idx, line in enumerate(lines):
        if re.match(r"^\s*except\s*:\s*$", line):
            indent = line[: len(line) - len(line.lstrip())]
            lines[idx] = f"{indent}except Exception as exc:"
            changes.append(f"Line {idx + 1}: Replaced bare 'except:' with 'except Exception as exc:'.")

        if re.search(r"==\s*None\b", line):
            lines[idx] = re.sub(r"==\s*None\b", "is None", lines[idx])
            changes.append(f"Line {idx + 1}: Replaced '== None' with 'is None'.")
        if re.search(r"!=\s*None\b", line):
            lines[idx] = re.sub(r"!=\s*None\b", "is not None", lines[idx])
            changes.append(f"Line {idx + 1}: Replaced '!= None' with 'is not None'.")

        if _RANGE_PLUS_ONE_RE.search(line):
            lines[idx] = _RANGE_PLUS_ONE_RE.sub(r"range(\1)", lines[idx])
            changes.append(f"Line {idx + 1}: Fixed off-by-one loop bound 'range(len(...) + k)' to 'range(len(...))'.")
        elif _RANGE_ONE_PLUS_RE.search(line):
            lines[idx] = _RANGE_ONE_PLUS_RE.sub(r"range(\1)", lines[idx])
            changes.append(f"Line {idx + 1}: Fixed off-by-one loop bound 'range(k + len(...))' to 'range(len(...))'.")

        # Fix while i <= len(seq): -> while i < len(seq):
        if re.search(r"while\s+[^:]+<=\s*len\(", lines[idx]):
            lines[idx] = re.sub(r"<=\s*(len\()", r"< \1", lines[idx])
            changes.append(f"Line {idx + 1}: Fixed off-by-one while condition '<= len(...)' to '< len(...)'.")

    current = "\n".join(lines) + ("\n" if current.endswith("\n") else "")

    # Pass 2: AST-guided repairs for math offsets, extremum comparison/initialization, mutable defaults, division guards
    try:
        tree = ast.parse(current)
    except SyntaxError:
        return current, changes

    lines = current.splitlines()
    insertions: List[Tuple[int, List[str], str]] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue

        fn_role = _name_role(node.name)
        seq_param = _infer_collection_param(node)

        # A. Mutable defaults -> None + runtime init
        for arg, default in zip(
            node.args.args[len(node.args.args) - len(node.args.defaults) :],
            node.args.defaults,
        ):
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                empty_expr = "[]" if isinstance(default, ast.List) else ("{}" if isinstance(default, ast.Dict) else "set()")
                def_line_idx = node.lineno - 1
                lines[def_line_idx] = re.sub(
                    rf"\b{re.escape(arg.arg)}\s*=\s*(\[\]|\{{\}}|set\(\))",
                    f"{arg.arg}=None",
                    lines[def_line_idx],
                )
                if node.body:
                    first_stmt = node.body[0]
                    body_indent = " " * first_stmt.col_offset
                    insertions.append(
                        (
                            first_stmt.lineno - 1,
                            [f"{body_indent}if {arg.arg} is None:", f"{body_indent}    {arg.arg} = {empty_expr}"],
                            f"Function '{node.name}': Replaced mutable default for '{arg.arg}' with None initialization.",
                        )
                    )

        # B. Post-division constant offset: `(X / len(seq)) - 1` or `+ 1`
        for sub in ast.walk(node):
            if (
                isinstance(sub, ast.BinOp)
                and isinstance(sub.op, (ast.Add, ast.Sub))
                and isinstance(sub.left, ast.BinOp)
                and isinstance(sub.left.op, (ast.Div, ast.FloorDiv))
                and _is_len_call(sub.left.right)
                and isinstance(sub.right, ast.Constant)
                and isinstance(sub.right.value, (int, float))
            ):
                ln_idx = sub.lineno - 1
                if 0 <= ln_idx < len(lines):
                    new_line = re.sub(
                        r"(/\s*len\([^)]+\))\s*[+-]\s*\d+(?:\.\d+)?",
                        r"\1",
                        lines[ln_idx],
                    )
                    if new_line != lines[ln_idx]:
                        lines[ln_idx] = new_line
                        changes.append(
                            f"Line {sub.lineno}: Removed unintended arithmetic offset after len(...) division."
                        )

        # C. Extremum comparison reversal & constant initializer repair
        init_constants: Dict[str, Tuple[int, float | int]] = {}
        for stmt in node.body:
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and isinstance(stmt.value, ast.Constant)
                and isinstance(stmt.value.value, (int, float))
                and not isinstance(stmt.value.value, bool)
            ):
                init_constants[stmt.targets[0].id] = (stmt.lineno, stmt.value.value)

        aug_vars = {
            sub.target.id
            for sub in ast.walk(node)
            if isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name)
        }

        extremum_fixed = False
        for sub in ast.walk(node):
            if not isinstance(sub, (ast.For, ast.AsyncFor, ast.While)):
                continue
            for inner in ast.walk(sub):
                if not (isinstance(inner, ast.If) and isinstance(inner.test, ast.Compare)):
                    continue
                if len(inner.test.ops) != 1 or len(inner.test.comparators) != 1:
                    continue

                left, op, right = inner.test.left, inner.test.ops[0], inner.test.comparators[0]
                assigns = [
                    s for s in inner.body
                    if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                ]
                for assign in assigns:
                    acc_name = assign.targets[0].id
                    if acc_name in aug_vars:
                        continue

                    update_direction: Optional[str] = None
                    if isinstance(left, ast.Name) and left.id == acc_name:
                        if isinstance(op, (ast.Lt, ast.LtE)):
                            update_direction = "max"
                        elif isinstance(op, (ast.Gt, ast.GtE)):
                            update_direction = "min"
                    elif isinstance(right, ast.Name) and right.id == acc_name:
                        if isinstance(op, (ast.Gt, ast.GtE)):
                            update_direction = "max"
                        elif isinstance(op, (ast.Lt, ast.LtE)):
                            update_direction = "min"

                    if update_direction is None:
                        continue

                    expected_role = _name_role(acc_name) or fn_role
                    if expected_role and expected_role != update_direction:
                        if_idx = inner.lineno - 1
                        if 0 <= if_idx < len(lines):
                            if isinstance(op, ast.Lt):
                                lines[if_idx] = lines[if_idx].replace("<", ">", 1)
                            elif isinstance(op, ast.Gt):
                                lines[if_idx] = lines[if_idx].replace(">", "<", 1)
                            elif isinstance(op, ast.LtE):
                                lines[if_idx] = lines[if_idx].replace("<=", ">=", 1)
                            elif isinstance(op, ast.GtE):
                                lines[if_idx] = lines[if_idx].replace(">=", "<=", 1)
                            changes.append(
                                f"Line {inner.lineno}: Corrected reversed comparison operator for '{acc_name}'."
                            )

                    role_for_init = expected_role or update_direction
                    if acc_name in init_constants:
                        init_line, init_val = init_constants[acc_name]
                        needs_init_fix = (role_for_init == "max" and init_val >= 0) or (
                            role_for_init == "min" and init_val <= 0
                        )
                        if needs_init_fix and seq_param:
                            init_idx = init_line - 1
                            if 0 <= init_idx < len(lines):
                                indent = lines[init_idx][: len(lines[init_idx]) - len(lines[init_idx].lstrip())]
                                lines[init_idx] = f"{indent}{acc_name} = {seq_param}[0]"
                                changes.append(
                                    f"Line {init_line}: Initialized '{acc_name}' to '{seq_param}[0]' so negative/positive extremes work accurately."
                                )
                                extremum_fixed = True

        # D. Empty-collection & zero-divisor guards
        has_guard = any(isinstance(sub, ast.If) and (
            isinstance(sub.test, ast.UnaryOp) and isinstance(sub.test.op, ast.Not)
            or (isinstance(sub.test, ast.Compare) and any(
                isinstance(c, ast.Constant) and c.value == 0 for c in sub.test.comparators
            ))
        ) for sub in ast.walk(node))

        if extremum_fixed and seq_param and not has_guard and node.body:
            first_stmt = node.body[0]
            body_indent = " " * first_stmt.col_offset
            insertions.append(
                (
                    first_stmt.lineno - 1,
                    [f"{body_indent}if not {seq_param}:", f"{body_indent}    return None"],
                    f"Function '{node.name}': Added empty-collection guard before indexing '{seq_param}[0]'.",
                )
            )
            has_guard = True

        if not has_guard or "ZeroDivisionError" in retry_feedback:
            for sub in ast.walk(node):
                if isinstance(sub, ast.BinOp) and isinstance(sub.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                    stmt_line_idx = sub.lineno - 1
                    raw_line = lines[stmt_line_idx] if 0 <= stmt_line_idx < len(lines) else ""
                    indent = raw_line[: len(raw_line) - len(raw_line.lstrip())] or "    "
                    len_var = _extract_len_arg_name(sub.right)
                    if len_var:
                        empty_ret = "None" if extremum_fixed else "0.0"
                        insertions.append(
                            (
                                stmt_line_idx,
                                [f"{indent}if not {len_var}:", f"{indent}    return {empty_ret}"],
                                f"Line {sub.lineno}: Added empty-collection guard before dividing by len({len_var}).",
                            )
                        )
                        break
                    arg_names = {a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs}
                    if isinstance(sub.right, ast.Name) and sub.right.id in arg_names:
                        div_var = sub.right.id
                        insertions.append(
                            (
                                stmt_line_idx,
                                [
                                    f"{indent}if {div_var} == 0:",
                                    f"{indent}    raise ValueError('Divisor \"{div_var}\" cannot be zero.')",
                                ],
                                f"Line {sub.lineno}: Added zero-divisor guard for '{div_var}'.",
                            )
                        )
                        break

    for line_idx, new_lines, desc in sorted(insertions, key=lambda x: x[0], reverse=True):
        if 0 <= line_idx <= len(lines):
            joined_window = "\n".join(lines[max(0, line_idx - 2) : line_idx + 2])
            if new_lines[0].strip() not in joined_window:
                lines[line_idx:line_idx] = new_lines
                changes.append(desc)

    candidate = "\n".join(lines) + ("\n" if current.endswith("\n") else "")
    if _try_compile(candidate):
        return candidate, changes
    return current, changes


class CodeFixingAgent:
    """Generates corrected Python code and incorporates failed test feedback across retries."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service

    def run(self, state: DebuggingState) -> Dict[str, Any]:
        attempt = state.get("attempt", 1)
        source_to_fix = state["original_code"] if attempt == 1 else (state.get("corrected_code") or state["original_code"])
        bugs = state.get("detected_bugs", [])
        retry_feedback = state.get("retry_feedback", "")

        corrected_code, changes_summary = _apply_deterministic_fixes(source_to_fix, bugs, retry_feedback)
        analysis_mode = state.get("analysis_mode", "static_fallback")
        llm_status = state.get("llm_status", "")

        if self.llm_service.is_configured:
            system_prompt = (
                "You are Agent 4 (Code Fixing Agent). Fix all verified bugs in the Python code while "
                "strictly preserving the user's intended functionality and function signatures. "
                "Address off-by-one loops, wrong math logic, reversed comparisons, unsafe initializers, "
                "and empty/negative edge cases. If previous retry feedback is provided, fix those exact "
                "failures. Return complete, syntactically valid Python code."
            )
            bugs_text = "\n".join(
                f"- Line {b.get('line_number')}: {b.get('title')} - {b.get('description')}"
                for b in bugs
            ) or "None"
            retry_section = f"\nPrevious Attempt Feedback (MUST FIX):\n{retry_feedback}\n" if retry_feedback else ""
            user_prompt = (
                f"Original code:\n```python\n{state['original_code']}\n```\n\n"
                f"Current candidate (attempt {attempt}):\n```python\n{source_to_fix}\n```\n\n"
                f"Detected bugs:\n{bugs_text}\n{retry_section}"
            )
            ai_fix, status_msg = self.llm_service.invoke_structured(_LLMCodeFixOut, system_prompt, user_prompt)
            llm_status = status_msg
            if ai_fix is not None and ai_fix.corrected_code.strip():
                if _try_compile(ai_fix.corrected_code):
                    corrected_code = ai_fix.corrected_code
                    changes_summary = ai_fix.changes_summary or ["Applied AI-generated corrections."]
                    analysis_mode = "hybrid_ai"

        if not changes_summary:
            if not bugs:
                changes_summary = ["No modifications required; original code already passed static checks."]
            elif not _try_compile(corrected_code):
                changes_summary = [
                    "Automatic local repair could not fully resolve the syntax error; manual review or LLM API key recommended."
                ]
            else:
                changes_summary = ["Retained original code structure; review static findings for domain-specific logic."]

        explanations = dict(state.get("explanations", {}))
        explanations["fix_changes_summary"] = changes_summary
        explanations["analysis_mode"] = analysis_mode
        explanations["llm_status"] = llm_status

        trace = list(state.get("agent_trace", []))
        trace.append(
            {
                "attempt": attempt,
                "agent_name": "Code Fixing Agent",
                "status": "completed",
                "summary": f"Generated candidate fix (attempt {attempt}) with {len(changes_summary)} documented change(s).",
            }
        )

        return {
            "corrected_code": corrected_code,
            "fix_changes_summary": changes_summary,
            "explanations": explanations,
            "analysis_mode": analysis_mode,
            "llm_status": llm_status,
            "agent_trace": trace,
        }
