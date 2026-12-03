"""Deterministic AST, compile(), and Pylint static analysis engine."""

import ast
import json
import logging
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

from app.schemas.debug import BugFinding

logger = logging.getLogger(__name__)

_MAX_KEYWORDS = ("max", "largest", "biggest", "highest", "greatest", "maximum", "top")
_MIN_KEYWORDS = ("min", "smallest", "lowest", "least", "minimum", "bottom")
_AVG_KEYWORDS = ("avg", "average", "mean", "mid", "midpoint")


@dataclass
class StaticAnalysisResult:
    """Output produced by the deterministic static analyzer."""

    syntax_valid: bool
    bugs: List[BugFinding] = field(default_factory=list)
    pylint_warnings: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


def _name_role(name: str) -> Optional[str]:
    lowered = name.lower()
    if any(k in lowered for k in _MAX_KEYWORDS):
        return "max"
    if any(k in lowered for k in _MIN_KEYWORDS):
        return "min"
    return None


def _extract_len_arg_name(node: ast.AST) -> Optional[str]:
    """Return variable name if node is `len(var)`."""
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "len"
        and len(node.args) == 1
        and isinstance(node.args[0], ast.Name)
    ):
        return node.args[0].id
    return None


def _is_len_call(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "len"
        and len(node.args) == 1
    )


class _ASTBugVisitor(ast.NodeVisitor):
    """Traverses a parsed Python AST to identify syntax, runtime, and logical bug patterns."""

    def __init__(self, source_lines: List[str]) -> None:
        self.source_lines = source_lines
        self.bugs: List[BugFinding] = []
        self._seen: Set[Tuple[str, Optional[int]]] = set()

    def _add_bug(
        self,
        title: str,
        category: str,
        line_number: Optional[int],
        severity: str,
        description: str,
        confidence: float,
        suggested_resolution: str,
    ) -> None:
        key = (title, line_number)
        if key in self._seen:
            return
        self._seen.add(key)
        self.bugs.append(
            BugFinding(
                title=title,
                category=category,
                line_number=line_number,
                severity=severity,  # type: ignore[arg-type]
                description=description,
                confidence=confidence,
                suggested_resolution=suggested_resolution,
                source="static_analysis",
            )
        )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._inspect_function(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._inspect_function(node)
        self.generic_visit(node)

    def _inspect_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        # 1. Mutable default arguments
        all_defaults = list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]
        for default in all_defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self._add_bug(
                    title="Mutable Default Argument",
                    category="logical_error",
                    line_number=default.lineno,
                    severity="high",
                    description=(
                        f"Function '{node.name}' uses a mutable literal as a default argument. "
                        "Default values in Python are evaluated once at function definition time and shared across calls."
                    ),
                    confidence=0.98,
                    suggested_resolution="Use None as the default value and initialize a new container inside the function.",
                )

        arg_names = {arg.arg for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs}
        has_zero_guard = self._function_has_zero_or_empty_guard(node)

        # 2. Division by zero / empty collection / mathematical logic checks
        self._check_division_and_math_logic(node, arg_names, has_zero_guard)

        # 3. Off-by-one loop bounds & unsafe indexing
        self._check_off_by_one_loops(node)
        self._check_unguarded_indexing(node, arg_names, has_zero_guard)
        self._check_mutation_during_iteration(node)
        self._check_accumulator_reset_in_loop(node)

        # 4. Extremum tracking: reversed comparisons & incorrect initial values
        self._check_extremum_logic(node)

        # 5. Inconsistent return paths
        returns = [n for n in ast.walk(node) if isinstance(n, ast.Return)]
        has_value_return = any(r.value is not None for r in returns)
        if has_value_return and node.body:
            last_stmt = node.body[-1]
            if not isinstance(last_stmt, (ast.Return, ast.Raise)) and not self._all_branches_terminate(last_stmt):
                self._add_bug(
                    title="Inconsistent Return Paths",
                    category="logical_error",
                    line_number=node.lineno,
                    severity="medium",
                    description=(
                        f"Function '{node.name}' returns a value on some paths but can fall through to return None implicitly."
                    ),
                    confidence=0.75,
                    suggested_resolution="Ensure every execution path explicitly returns an expected value or raises an exception.",
                )

        # 6. Unreachable statements inside function block
        self._check_unreachable_statements(node.body)

    def _check_division_and_math_logic(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        arg_names: Set[str],
        has_zero_guard: bool,
    ) -> None:
        fn_lower = node.name.lower()
        is_avg_fn = any(k in fn_lower for k in _AVG_KEYWORDS)

        for subnode in ast.walk(node):
            # Check (X / len(seq)) +/- constant, e.g., total / len(numbers) - 1
            if isinstance(subnode, ast.BinOp) and isinstance(subnode.op, (ast.Add, ast.Sub)):
                if isinstance(subnode.left, ast.BinOp) and isinstance(subnode.left.op, (ast.Div, ast.FloorDiv)):
                    div_node = subnode.left
                    if _is_len_call(div_node.right) and isinstance(subnode.right, ast.Constant) and isinstance(subnode.right.value, (int, float)):
                        op_sym = "-" if isinstance(subnode.op, ast.Sub) else "+"
                        self._add_bug(
                            title="Incorrect Mathematical Logic After Length Division",
                            category="logical_error",
                            line_number=subnode.lineno,
                            severity="high",
                            description=(
                                f"Expression divides by len(...) and then applies '{op_sym} {subnode.right.value}', "
                                "which shifts the computed average or ratio by a constant."
                            ),
                            confidence=0.91,
                            suggested_resolution=f"Remove the trailing '{op_sym} {subnode.right.value}' unless an intentional offset is required.",
                        )
                # Check operator precedence error in average/mean functions: a + b / 2 without parentheses
                if (
                    is_avg_fn
                    and isinstance(subnode.right, ast.BinOp)
                    and isinstance(subnode.right.op, (ast.Div, ast.FloorDiv))
                    and isinstance(subnode.op, ast.Add)
                ):
                    self._add_bug(
                        title="Missing Parentheses in Average Calculation",
                        category="logical_error",
                        line_number=subnode.lineno,
                        severity="high",
                        description=(
                            f"In '{node.name}', division binds tighter than addition (e.g., 'a + b / 2' instead of '(a + b) / 2')."
                        ),
                        confidence=0.89,
                        suggested_resolution="Wrap the numerator sum in parentheses before dividing.",
                    )

            if isinstance(subnode, ast.BinOp) and isinstance(subnode.op, (ast.Div, ast.FloorDiv, ast.Mod)):
                right = subnode.right
                if isinstance(right, ast.Constant) and isinstance(right.value, (int, float)) and right.value == 0:
                    continue  # Handled globally by visit_BinOp

                # Division by len(seq) - 1 (ZeroDivisionError when len == 1, or off-by-one)
                if (
                    isinstance(right, ast.BinOp)
                    and isinstance(right.op, ast.Sub)
                    and _is_len_call(right.left)
                    and isinstance(right.right, ast.Constant)
                    and isinstance(right.right.value, int)
                    and right.right.value >= 1
                    and not has_zero_guard
                ):
                    self._add_bug(
                        title="Potential ZeroDivisionError with (len(...) - k) Divisor",
                        category="runtime_error",
                        line_number=subnode.lineno,
                        severity="high",
                        description=(
                            f"Function '{node.name}' divides by 'len(...) - {right.right.value}', "
                            "which raises ZeroDivisionError for small or single-element collections."
                        ),
                        confidence=0.9,
                        suggested_resolution="Check collection length before dividing or verify whether subtracting from len(...) is an off-by-one error.",
                    )
                elif _is_len_call(right) and not has_zero_guard:
                    self._add_bug(
                        title="Potential ZeroDivisionError on Empty Collection",
                        category="runtime_error",
                        line_number=subnode.lineno,
                        severity="high",
                        description=(
                            f"Function '{node.name}' divides by len(...) without checking whether the collection is empty."
                        ),
                        confidence=0.9,
                        suggested_resolution="Check 'if not collection:' (or len == 0) before dividing, and handle the empty case explicitly.",
                    )
                elif isinstance(right, ast.Name) and right.id in arg_names and not has_zero_guard:
                    self._add_bug(
                        title="Unguarded Division by Parameter",
                        category="runtime_error",
                        line_number=subnode.lineno,
                        severity="medium",
                        description=(
                            f"Function '{node.name}' divides by parameter '{right.id}' without checking for zero."
                        ),
                        confidence=0.76,
                        suggested_resolution=f"Validate that '{right.id} != 0' or raise/handle ValueError before division.",
                    )

    def _check_off_by_one_loops(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for sub in ast.walk(node):
            if isinstance(sub, (ast.For, ast.AsyncFor)) and isinstance(sub.iter, ast.Call):
                call = sub.iter
                if not (isinstance(call.func, ast.Name) and call.func.id == "range"):
                    continue

                # Determine stop expression in range(stop) or range(start, stop[, step])
                stop_expr = None
                if len(call.args) == 1:
                    stop_expr = call.args[0]
                elif len(call.args) >= 2:
                    stop_expr = call.args[1]

                if stop_expr is None:
                    continue

                # Case A: range(len(seq) + 1) or range(1 + len(seq))
                seq_name: Optional[str] = None
                plus_val: Optional[int] = None
                if isinstance(stop_expr, ast.BinOp) and isinstance(stop_expr.op, ast.Add):
                    left_seq = _extract_len_arg_name(stop_expr.left)
                    right_seq = _extract_len_arg_name(stop_expr.right)
                    if left_seq and isinstance(stop_expr.right, ast.Constant) and isinstance(stop_expr.right.value, int):
                        seq_name, plus_val = left_seq, stop_expr.right.value
                    elif right_seq and isinstance(stop_expr.left, ast.Constant) and isinstance(stop_expr.left.value, int):
                        seq_name, plus_val = right_seq, stop_expr.left.value

                if seq_name and plus_val is not None and plus_val >= 1:
                    loop_var = sub.target.id if isinstance(sub.target, ast.Name) else None
                    # Confirm whether loop_var indexes seq directly (not seq[i - 1])
                    indexes_directly = False
                    if loop_var:
                        for inner in ast.walk(sub):
                            if (
                                isinstance(inner, ast.Subscript)
                                and isinstance(inner.value, ast.Name)
                                and inner.value.id == seq_name
                                and isinstance(inner.slice, ast.Name)
                                and inner.slice.id == loop_var
                            ):
                                indexes_directly = True
                                break
                    self._add_bug(
                        title="Off-by-One Loop Bound (IndexError Risk)",
                        category="runtime_error",
                        line_number=sub.lineno,
                        severity="critical" if indexes_directly else "high",
                        description=(
                            f"Loop uses 'range(len({seq_name}) + {plus_val})', which iterates past the last valid index "
                            f"(len({seq_name}) - 1) and will raise IndexError when indexing '{seq_name}'."
                        ),
                        confidence=0.96 if indexes_directly else 0.85,
                        suggested_resolution=f"Use 'range(len({seq_name}))' or iterate directly with 'for item in {seq_name}:'.",
                    )

                # Case B: for i in range(len(seq)): accessing seq[i + 1] without guard
                direct_seq = _extract_len_arg_name(stop_expr)
                loop_var = sub.target.id if isinstance(sub.target, ast.Name) else None
                if direct_seq and loop_var:
                    has_bounds_if = any(
                        isinstance(inner, ast.If) and loop_var in {n.id for n in ast.walk(inner.test) if isinstance(n, ast.Name)}
                        for inner in sub.body
                    )
                    if not has_bounds_if:
                        for inner in ast.walk(sub):
                            if (
                                isinstance(inner, ast.Subscript)
                                and isinstance(inner.value, ast.Name)
                                and inner.value.id == direct_seq
                                and isinstance(inner.slice, ast.BinOp)
                                and isinstance(inner.slice.op, ast.Add)
                                and isinstance(inner.slice.left, ast.Name)
                                and inner.slice.left.id == loop_var
                                and isinstance(inner.slice.right, ast.Constant)
                                and isinstance(inner.slice.right.value, int)
                                and inner.slice.right.value >= 1
                            ):
                                self._add_bug(
                                    title="Off-by-One Lookahead Indexing (IndexError Risk)",
                                    category="runtime_error",
                                    line_number=inner.lineno,
                                    severity="high",
                                    description=(
                                        f"Indexing '{direct_seq}[{loop_var} + {inner.slice.right.value}]' inside "
                                        f"'range(len({direct_seq}))' exceeds bounds on the final iteration."
                                    ),
                                    confidence=0.92,
                                    suggested_resolution=f"Adjust loop bound to 'range(len({direct_seq}) - {inner.slice.right.value})' or add a bounds check.",
                                )
                                break

            # Case C: while i <= len(seq):
            if isinstance(sub, ast.While) and isinstance(sub.test, ast.Compare):
                for op, comp in zip(sub.test.ops, sub.test.comparators):
                    seq_name = _extract_len_arg_name(comp)
                    if isinstance(op, ast.LtE) and seq_name:
                        self._add_bug(
                            title="Off-by-One While Condition (<= len)",
                            category="runtime_error",
                            line_number=sub.lineno,
                            severity="high",
                            description=(
                                f"Loop condition uses '<= len({seq_name})'. Valid indices stop at 'len({seq_name}) - 1'."
                            ),
                            confidence=0.89,
                            suggested_resolution=f"Use '< len({seq_name})' instead of '<= len({seq_name})'.",
                        )

    def _check_unguarded_indexing(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        arg_names: Set[str],
        has_zero_guard: bool,
    ) -> None:
        if has_zero_guard:
            return
        for stmt in node.body:
            # Skip loops since loop execution depends on length
            if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, ast.If, ast.Try)):
                continue
            for sub in ast.walk(stmt):
                if (
                    isinstance(sub, ast.Subscript)
                    and isinstance(sub.value, ast.Name)
                    and sub.value.id in arg_names
                    and isinstance(sub.slice, ast.Constant)
                    and isinstance(sub.slice.value, int)
                ):
                    self._add_bug(
                        title="Potential IndexError on Empty Sequence",
                        category="runtime_error",
                        line_number=sub.lineno,
                        severity="medium",
                        description=(
                            f"Function '{node.name}' indexes parameter '{sub.value.id}[{sub.slice.value}]' "
                            "without checking whether the sequence is empty or long enough."
                        ),
                        confidence=0.82,
                        suggested_resolution=f"Check 'if not {sub.value.id}:' or validate length before indexing '{sub.value.id}'.",
                    )
                    return

    def _check_mutation_during_iteration(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for sub in ast.walk(node):
            if isinstance(sub, ast.For) and isinstance(sub.iter, ast.Name):
                iter_name = sub.iter.id
                for inner in ast.walk(sub):
                    if (
                        isinstance(inner, ast.Call)
                        and isinstance(inner.func, ast.Attribute)
                        and isinstance(inner.func.value, ast.Name)
                        and inner.func.value.id == iter_name
                        and inner.func.attr in ("remove", "pop", "clear")
                    ):
                        self._add_bug(
                            title="Mutating Collection While Iterating",
                            category="logical_error",
                            line_number=inner.lineno,
                            severity="high",
                            description=(
                                f"Calling '{iter_name}.{inner.func.attr}()' while iterating over '{iter_name}' "
                                "skips elements or causes unexpected behavior."
                            ),
                            confidence=0.92,
                            suggested_resolution=f"Iterate over a copy ('{iter_name}[:]') or build a filtered list with a comprehension.",
                        )
                        break

    def _check_accumulator_reset_in_loop(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        for sub in ast.walk(node):
            if isinstance(sub, (ast.For, ast.AsyncFor, ast.While)):
                assigned_const: Dict[str, int] = {}
                aug_vars: Set[str] = set()
                for stmt in sub.body:
                    if (
                        isinstance(stmt, ast.Assign)
                        and len(stmt.targets) == 1
                        and isinstance(stmt.targets[0], ast.Name)
                        and isinstance(stmt.value, ast.Constant)
                        and isinstance(stmt.value.value, (int, float))
                    ):
                        assigned_const[stmt.targets[0].id] = stmt.lineno
                    if isinstance(stmt, ast.AugAssign) and isinstance(stmt.target, ast.Name):
                        aug_vars.add(stmt.target.id)
                for var, ln in assigned_const.items():
                    if var in aug_vars:
                        self._add_bug(
                            title="Accumulator Reset Inside Loop",
                            category="logical_error",
                            line_number=ln,
                            severity="high",
                            description=f"Variable '{var}' is reset to a constant inside the loop before accumulating.",
                            confidence=0.88,
                            suggested_resolution=f"Initialize '{var}' once before the loop starts.",
                        )

    def _check_extremum_logic(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """Detect reversed max/min comparison conditions and unsafe zero/constant initializers."""
        fn_role = _name_role(node.name)

        # Track top-level variable initializations in function body before loops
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

        # Collect variables updated with += (sums/counts are legitimately initialized to 0)
        aug_assigned_vars = {
            sub.target.id
            for sub in ast.walk(node)
            if isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name)
        }

        for sub in ast.walk(node):
            if not isinstance(sub, (ast.For, ast.AsyncFor, ast.While)):
                continue

            for inner in ast.walk(sub):
                if not (isinstance(inner, ast.If) and isinstance(inner.test, ast.Compare)):
                    continue
                if len(inner.test.ops) != 1 or len(inner.test.comparators) != 1:
                    continue

                left = inner.test.left
                op = inner.test.ops[0]
                right = inner.test.comparators[0]

                # Look for assignment `acc = candidate` inside the if body
                assigns = [
                    s for s in inner.body
                    if isinstance(s, ast.Assign)
                    and len(s.targets) == 1
                    and isinstance(s.targets[0], ast.Name)
                ]
                if not assigns:
                    continue

                for assign in assigns:
                    acc_name = assign.targets[0].id
                    if acc_name in aug_assigned_vars:
                        continue

                    # Determine normalized comparison direction relative to acc:
                    # Does the condition update acc when candidate > acc (max) or candidate < acc (min)?
                    update_direction: Optional[str] = None
                    if isinstance(left, ast.Name) and left.id == acc_name:
                        if isinstance(op, (ast.Lt, ast.LtE)):
                            update_direction = "max"  # acc < candidate => candidate is larger
                        elif isinstance(op, (ast.Gt, ast.GtE)):
                            update_direction = "min"  # acc > candidate => candidate is smaller
                    elif isinstance(right, ast.Name) and right.id == acc_name:
                        if isinstance(op, (ast.Gt, ast.GtE)):
                            update_direction = "max"  # candidate > acc
                        elif isinstance(op, (ast.Lt, ast.LtE)):
                            update_direction = "min"  # candidate < acc

                    if update_direction is None:
                        continue

                    expected_role = _name_role(acc_name) or fn_role

                    # 1. Reversed comparison check
                    if expected_role and expected_role != update_direction:
                        expected_op = ">" if expected_role == "max" else "<"
                        self._add_bug(
                            title="Reversed Comparison Condition",
                            category="logical_error",
                            line_number=inner.lineno,
                            severity="high",
                            description=(
                                f"Condition compares against '{acc_name}' using the opposite direction for a "
                                f"'{expected_role}' computation, causing it to select the "
                                f"{'minimum' if expected_role == 'max' else 'maximum'} instead."
                            ),
                            confidence=0.94,
                            suggested_resolution=f"Reverse the comparison operator (use '{expected_op}' relative to candidate vs '{acc_name}').",
                        )

                    # 2. Incorrect constant initial value check (e.g., largest = 0 with negative numbers)
                    if acc_name in init_constants:
                        init_line, init_val = init_constants[acc_name]
                        role_for_init = expected_role or update_direction
                        if role_for_init == "max" and init_val >= 0:
                            self._add_bug(
                                title="Incorrect Initial Value for Maximum Tracking",
                                category="logical_error",
                                line_number=init_line,
                                severity="high",
                                description=(
                                    f"Initializing '{acc_name} = {init_val}' fails when all input numbers are negative "
                                    f"(or smaller than {init_val}), returning {init_val} instead of an element from the input."
                                ),
                                confidence=0.93,
                                suggested_resolution=(
                                    f"Guard against empty input and initialize '{acc_name}' from the first element "
                                    "(e.g., 'seq[0]') or float('-inf')."
                                ),
                            )
                        elif role_for_init == "min" and init_val <= 0:
                            self._add_bug(
                                title="Incorrect Initial Value for Minimum Tracking",
                                category="logical_error",
                                line_number=init_line,
                                severity="high",
                                description=(
                                    f"Initializing '{acc_name} = {init_val}' fails when all input numbers are positive "
                                    f"(or larger than {init_val}), returning {init_val} instead of the true minimum."
                                ),
                                confidence=0.93,
                                suggested_resolution=(
                                    f"Guard against empty input and initialize '{acc_name}' from the first element "
                                    "(e.g., 'seq[0]') or float('inf')."
                                ),
                            )

    @staticmethod
    def _all_branches_terminate(stmt: ast.stmt) -> bool:
        if isinstance(stmt, (ast.Return, ast.Raise)):
            return True
        if isinstance(stmt, ast.If) and stmt.orelse:
            return any(isinstance(s, (ast.Return, ast.Raise)) for s in stmt.body) and any(
                isinstance(s, (ast.Return, ast.Raise)) for s in stmt.orelse
            )
        return False

    @staticmethod
    def _function_has_zero_or_empty_guard(node: ast.AST) -> bool:
        for subnode in ast.walk(node):
            if isinstance(subnode, ast.Try):
                for handler in subnode.handlers:
                    if handler.type is None:
                        return True
                    if isinstance(handler.type, ast.Name) and handler.type.id in ("ZeroDivisionError", "IndexError", "Exception"):
                        return True
            if isinstance(subnode, ast.If):
                test = subnode.test
                if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
                    return True
                if isinstance(test, ast.Compare):
                    for comp in test.comparators:
                        if isinstance(comp, ast.Constant) and comp.value == 0:
                            return True
                    if isinstance(test.left, ast.Call) and isinstance(test.left.func, ast.Name) and test.left.func.id == "len":
                        return True
        return False

    def _check_unreachable_statements(self, body: List[ast.stmt]) -> None:
        terminators = (ast.Return, ast.Raise, ast.Break, ast.Continue)
        for idx, stmt in enumerate(body):
            if isinstance(stmt, terminators) and idx < len(body) - 1:
                next_stmt = body[idx + 1]
                self._add_bug(
                    title="Unreachable Code Detected",
                    category="logical_error",
                    line_number=next_stmt.lineno,
                    severity="medium",
                    description="Statements appearing after a return/raise/break/continue in the same block will never execute.",
                    confidence=0.95,
                    suggested_resolution="Remove the unreachable code or adjust the control flow condition.",
                )
                break
            if isinstance(stmt, ast.If):
                self._check_unreachable_statements(stmt.body)
                self._check_unreachable_statements(stmt.orelse)
            elif isinstance(stmt, (ast.For, ast.AsyncFor, ast.While)):
                self._check_unreachable_statements(stmt.body)
                self._check_unreachable_statements(stmt.orelse)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            if isinstance(node.right, ast.Constant) and isinstance(node.right.value, (int, float)) and node.right.value == 0:
                self._add_bug(
                    title="Direct Division by Zero",
                    category="runtime_error",
                    line_number=node.lineno,
                    severity="critical",
                    description="An arithmetic division or modulo operation uses a literal zero (0) as the divisor.",
                    confidence=1.0,
                    suggested_resolution="Replace the zero divisor or add an explicit zero-check guard before dividing.",
                )
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        is_constant_true = isinstance(node.test, ast.Constant) and bool(node.test.value) is True
        if is_constant_true:
            has_exit = any(
                isinstance(sub, (ast.Break, ast.Return, ast.Raise, ast.Yield, ast.YieldFrom))
                for sub in ast.walk(node)
            )
            if not has_exit:
                self._add_bug(
                    title="Potential Infinite Loop",
                    category="runtime_error",
                    line_number=node.lineno,
                    severity="critical",
                    description="A 'while True' loop has no visible 'break', 'return', or 'raise' exit statement.",
                    confidence=0.94,
                    suggested_resolution="Add a clear termination condition or a 'break'/'return' exit path inside the loop.",
                )
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is None:
            self._add_bug(
                title="Bare Except Clause",
                category="unsafe_pattern",
                line_number=node.lineno,
                severity="medium",
                description="Using a bare 'except:' catches all exceptions including SystemExit and KeyboardInterrupt, hiding real errors.",
                confidence=0.92,
                suggested_resolution="Catch specific exception types (e.g., 'except ValueError as exc:') instead of a bare except.",
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
            self._add_bug(
                title=f"Unsafe Dynamic Execution ({node.func.id})",
                category="security_risk",
                line_number=node.lineno,
                severity="high",
                description=f"Calling '{node.func.id}()' executes arbitrary strings as Python code and creates severe security risks.",
                confidence=0.97,
                suggested_resolution="Replace eval/exec with safe parsing (e.g., ast.literal_eval or json.loads) or explicit dispatch.",
            )
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "os"
            and node.func.attr == "system"
        ):
            self._add_bug(
                title="Unsafe Shell Execution (os.system)",
                category="security_risk",
                line_number=node.lineno,
                severity="high",
                description="Using os.system() invokes a shell and risks command injection if any input is untrusted.",
                confidence=0.93,
                suggested_resolution="Use subprocess.run([...], shell=False) with explicit argument lists if command execution is required.",
            )
        self.generic_visit(node)

    def visit_Compare(self, node: ast.Compare) -> None:
        for op, comp in zip(node.ops, node.comparators):
            if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) and comp.value is None:
                self._add_bug(
                    title="Equality Comparison with None",
                    category="style_or_bug",
                    line_number=node.lineno,
                    severity="low",
                    description="Comparing to None with '==' or '!=' can behave unexpectedly for custom objects overriding __eq__.",
                    confidence=0.89,
                    suggested_resolution="Use identity comparison: 'is None' or 'is not None'.",
                )
        self.generic_visit(node)

    def visit_Expr(self, node: ast.Expr) -> None:
        if isinstance(node.value, ast.Compare):
            self._add_bug(
                title="Standalone Comparison Has No Effect",
                category="logical_error",
                line_number=node.lineno,
                severity="medium",
                description="A comparison expression is evaluated as a standalone statement and its result is discarded (often a typo for '=').",
                confidence=0.9,
                suggested_resolution="Assign the value with '=' or use the comparison inside an 'if'/'return' statement.",
            )
        self.generic_visit(node)


def _run_pylint_stdin(code: str) -> Tuple[List[str], List[BugFinding]]:
    """Run pylint statically via stdin without executing user code."""
    warnings: List[str] = []
    findings: List[BugFinding] = []

    pylint_cmd = shutil.which("pylint")
    cmd = [pylint_cmd] if pylint_cmd else [sys.executable, "-m", "pylint"]

    try:
        proc = subprocess.run(
            [
                *cmd,
                "--from-stdin",
                "submission.py",
                "--output-format=json",
                "--score=n",
                "--disable=C0114,C0115,C0116,C0103,C0301,R0903",
            ],
            input=code,
            capture_output=True,
            text=True,
            timeout=6,
            check=False,
        )
        if proc.stdout.strip():
            items = json.loads(proc.stdout)
            if isinstance(items, list):
                for item in items[:15]:
                    msg_type = item.get("type", "warning")
                    symbol = item.get("symbol", "pylint-issue")
                    msg = item.get("message", "")
                    line = item.get("line")
                    warnings.append(f"Line {line}: [{symbol}] {msg}")
                    if msg_type in ("error", "fatal") or symbol in (
                        "undefined-variable",
                        "used-before-assignment",
                        "undefined-loop-variable",
                        "no-value-for-parameter",
                        "unpacking-non-sequence",
                        "not-callable",
                    ):
                        severity = "high" if msg_type in ("error", "fatal") else "medium"
                        findings.append(
                            BugFinding(
                                title=f"Pylint: {symbol.replace('-', ' ').title()}",
                                category="static_error" if msg_type == "error" else "logical_error",
                                line_number=line if isinstance(line, int) and line >= 1 else None,
                                severity=severity,
                                description=msg,
                                confidence=0.88,
                                suggested_resolution=f"Resolve static lint issue '{symbol}' at line {line}.",
                                source="static_analysis",
                            )
                        )
    except (subprocess.TimeoutExpired, FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.debug("Pylint check skipped or failed safely: %s", exc)

    return warnings, findings


def run_static_analysis(code: str) -> StaticAnalysisResult:
    """Analyze Python code deterministically using compile(), AST, and Pylint."""
    lines = code.splitlines()
    metrics: Dict[str, Any] = {
        "line_count": len(lines),
        "character_count": len(code),
        "function_count": 0,
        "class_count": 0,
    }

    try:
        compile(code, "<submission>", "exec")
        tree = ast.parse(code)
    except SyntaxError as exc:
        line_no = exc.lineno if exc.lineno and exc.lineno >= 1 else 1
        col = exc.offset or 1
        syntax_bug = BugFinding(
            title=f"SyntaxError: {exc.msg}",
            category="syntax_error",
            line_number=line_no,
            severity="critical",
            description=f"Python failed to parse the code at line {line_no}, column {col}: {exc.msg}.",
            confidence=1.0,
            suggested_resolution="Fix the syntax error (check missing colons, unmatched brackets/quotes, or indentation).",
            source="static_analysis",
        )
        return StaticAnalysisResult(
            syntax_valid=False,
            bugs=[syntax_bug],
            pylint_warnings=[],
            metrics=metrics,
        )

    metrics["function_count"] = sum(
        1 for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    )
    metrics["class_count"] = sum(1 for n in ast.walk(tree) if isinstance(n, ast.ClassDef))

    visitor = _ASTBugVisitor(lines)
    visitor.visit(tree)

    pylint_warnings, pylint_findings = _run_pylint_stdin(code)

    merged_bugs = list(visitor.bugs)
    existing_keys = {(b.line_number, b.category, b.title) for b in merged_bugs}
    for pf in pylint_findings:
        key = (pf.line_number, pf.category, pf.title)
        if key not in existing_keys:
            merged_bugs.append(pf)

    return StaticAnalysisResult(
        syntax_valid=True,
        bugs=merged_bugs,
        pylint_warnings=pylint_warnings,
        metrics=metrics,
    )
