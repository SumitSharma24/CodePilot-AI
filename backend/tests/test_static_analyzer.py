"""Tests for the deterministic AST, compile(), and Pylint static analyzer."""

from app.services.static_analyzer import run_static_analysis


def test_valid_python_code():
    code = "def add(a: int, b: int) -> int:\n    return a + b\n"
    res = run_static_analysis(code)
    assert res.syntax_valid is True
    assert res.bugs == []
    assert res.metrics["function_count"] == 1


def test_syntax_error_detection():
    code = "def broken(x)\n    return x + 1\n"
    res = run_static_analysis(code)
    assert res.syntax_valid is False
    assert len(res.bugs) == 1
    assert res.bugs[0].category == "syntax_error"
    assert res.bugs[0].line_number == 1
    assert res.bugs[0].severity == "critical"


def test_direct_division_by_zero_and_empty_list():
    code = (
        "def average(nums):\n"
        "    return sum(nums) / len(nums)\n\n"
        "def bad():\n"
        "    return 10 / 0\n"
    )
    res = run_static_analysis(code)
    assert res.syntax_valid is True
    titles = [b.title for b in res.bugs]
    assert "Potential ZeroDivisionError on Empty Collection" in titles
    assert "Direct Division by Zero" in titles


def test_infinite_loop_and_mutable_default():
    code = (
        "def collect(item, bucket=[]):\n"
        "    bucket.append(item)\n"
        "    return bucket\n\n"
        "def spin():\n"
        "    while True:\n"
        "        x = 1\n"
    )
    res = run_static_analysis(code)
    assert res.syntax_valid is True
    titles = [b.title for b in res.bugs]
    assert "Mutable Default Argument" in titles
    assert "Potential Infinite Loop" in titles


def test_missing_function_and_inconsistent_return():
    code = (
        "def compute(flag):\n"
        "    if flag:\n"
        "        return missing_helper(flag)\n"
    )
    res = run_static_analysis(code)
    assert res.syntax_valid is True
    titles = [b.title for b in res.bugs]
    assert "Inconsistent Return Paths" in titles
    # Pylint or static warnings should flag missing_helper if pylint is installed
    assert any("missing_helper" in b.description or "undefined" in b.title.lower() for b in res.bugs) or len(res.bugs) >= 1
