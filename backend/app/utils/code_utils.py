"""Utility helpers for code diffing, validation, and formatting."""

import difflib
from typing import Tuple


def compute_unified_diff(original: str, corrected: str, filename: str = "submission.py") -> str:
    """Return unified diff between original and corrected Python source."""
    orig_lines = original.splitlines(keepends=True)
    corr_lines = corrected.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        corr_lines,
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
        lineterm="",
    )
    return "\n".join(line.rstrip("\r\n") for line in diff)


def validate_code_size(code: str, max_bytes: int) -> Tuple[bool, int]:
    """Validate that source code fits within configured byte limit."""
    encoded_size = len(code.encode("utf-8"))
    return encoded_size <= max_bytes, encoded_size


def normalize_python_source(code: str) -> str:
    """Normalize line endings and strip trailing whitespace per line."""
    lines = [line.rstrip() for line in code.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + ("\n" if lines else "")
