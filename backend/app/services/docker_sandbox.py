"""Isolated Docker sandbox service for executing untrusted Python code and pytest suites.

SECURITY INVARIANT:
Never execute user-submitted Python code via exec(), eval(), or host subprocesses.
If Docker is unavailable, execution is refused with a clear 'unavailable' status.
"""

import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import uuid
from typing import List, Optional, Tuple

from app.core.config import Settings, get_settings
from app.schemas.debug import TestCaseResult, TestExecutionReport
from app.utils.code_utils import validate_code_size

logger = logging.getLogger(__name__)

_PYTEST_LINE_RE = re.compile(r"^test_submission\.py::(\S+)\s+(PASSED|FAILED|ERROR|SKIPPED)\b")


class DockerSandboxService:
    """Runs Python code and pytest suites inside a locked-down Docker container."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def check_availability(self) -> Tuple[bool, str]:
        """Verify Docker CLI, daemon connectivity, and sandbox image availability."""
        docker_bin = shutil.which("docker")
        if not docker_bin:
            return (
                False,
                "Docker CLI is not installed or not in PATH. Arbitrary code execution is disabled to protect the host.",
            )

        try:
            info_proc = subprocess.run(
                [docker_bin, "info", "--format", "{{.ServerVersion}}"],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if info_proc.returncode != 0:
                return (
                    False,
                    "Docker daemon is not running or inaccessible. Start Docker to enable isolated sandbox execution.",
                )
        except (subprocess.TimeoutExpired, OSError):
            return False, "Timed out checking Docker daemon availability."

        try:
            img_proc = subprocess.run(
                [docker_bin, "image", "inspect", self.settings.SANDBOX_IMAGE],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            if img_proc.returncode != 0:
                return (
                    False,
                    f"Docker sandbox image '{self.settings.SANDBOX_IMAGE}' is not built yet. "
                    "Build docker/Dockerfile.sandbox to enable isolated test execution.",
                )
        except (subprocess.TimeoutExpired, OSError):
            return False, "Failed to verify Docker sandbox image."

        return True, f"Docker sandbox ready ({self.settings.SANDBOX_IMAGE})."

    @staticmethod
    def _truncate_output(text: str, max_bytes: int) -> str:
        encoded = text.encode("utf-8", errors="replace")
        if len(encoded) <= max_bytes:
            return text
        truncated = encoded[:max_bytes].decode("utf-8", errors="ignore")
        return truncated + "\n... [output truncated to sandbox limit]"

    @staticmethod
    def _parse_pytest_cases(stdout: str) -> List[TestCaseResult]:
        cases: List[TestCaseResult] = []
        for raw_line in stdout.splitlines():
            match = _PYTEST_LINE_RE.match(raw_line.strip())
            if not match:
                continue
            test_name, raw_status = match.group(1), match.group(2)
            status_map = {
                "PASSED": "passed",
                "FAILED": "failed",
                "ERROR": "error",
                "SKIPPED": "skipped",
            }
            category = "normal"
            lowered = test_name.lower()
            if "empty" in lowered or "negative" in lowered or "edge" in lowered or "zero" in lowered or "none" in lowered:
                category = "edge_case"
            elif "boundary" in lowered or "single" in lowered or "uniform" in lowered:
                category = "boundary"
            elif "regression" in lowered:
                category = "regression"
            cases.append(
                TestCaseResult(
                    name=test_name,
                    category=category,  # type: ignore[arg-type]
                    status=status_map.get(raw_status, "error"),  # type: ignore[arg-type]
                    message=raw_status,
                )
            )
        return cases

    def build_docker_command(self, container_name: str, workspace_dir: str) -> List[str]:
        """Construct hardened docker run command with strict resource and privilege isolation."""
        docker_bin = shutil.which("docker") or "docker"
        return [
            docker_bin,
            "run",
            "--rm",
            "--name",
            container_name,
            "--network=none",
            "--user=10001:10001",
            f"--cpus={self.settings.SANDBOX_CPU_LIMIT}",
            f"--memory={self.settings.SANDBOX_MEMORY_LIMIT}",
            f"--memory-swap={self.settings.SANDBOX_MEMORY_LIMIT}",
            f"--pids-limit={self.settings.SANDBOX_PIDS_LIMIT}",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--tmpfs=/tmp:rw,noexec,nosuid,size=32m",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            "HOME=/tmp",
            "-v",
            f"{workspace_dir}:/workspace:ro",
            "-w",
            "/workspace",
            self.settings.SANDBOX_IMAGE,
            "python",
            "-m",
            "pytest",
            "-v",
            "--tb=short",
            "-o",
            "cache_dir=/tmp/pytest_cache",
            "test_submission.py",
        ]

    def execute_tests(self, code: str, test_code: str) -> TestExecutionReport:
        """Execute submitted code and pytest suite inside Docker sandbox."""
        within_limit, byte_len = validate_code_size(code, self.settings.SANDBOX_MAX_CODE_BYTES)
        if not within_limit:
            return TestExecutionReport(
                sandbox_available=False,
                sandbox_status="error",
                sandbox_message=(
                    f"Source code size ({byte_len} bytes) exceeds sandbox limit "
                    f"({self.settings.SANDBOX_MAX_CODE_BYTES} bytes)."
                ),
                generated_test_code=test_code,
            )

        available, reason = self.check_availability()
        if not available:
            return TestExecutionReport(
                sandbox_available=False,
                sandbox_status="unavailable",
                sandbox_message=reason,
                generated_test_code=test_code,
            )

        container_name = f"codepilot-sbx-{uuid.uuid4().hex[:12]}"
        start_time = time.perf_counter()

        clean_env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "HOME", "USERPROFILE", "DOCKER_HOST")
        }

        with tempfile.TemporaryDirectory(prefix="codepilot_sbx_") as tmpdir:
            submission_path = os.path.join(tmpdir, "submission.py")
            test_path = os.path.join(tmpdir, "test_submission.py")

            with open(submission_path, "w", encoding="utf-8") as f:
                f.write(code)
            with open(test_path, "w", encoding="utf-8") as f:
                f.write(test_code)

            try:
                os.chmod(tmpdir, 0o755)
                os.chmod(submission_path, 0o644)
                os.chmod(test_path, 0o644)
            except OSError:
                pass

            cmd = self.build_docker_command(container_name, tmpdir)

            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=self.settings.SANDBOX_TIMEOUT_SECONDS,
                    env=clean_env,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                docker_bin = shutil.which("docker") or "docker"
                try:
                    subprocess.run(
                        [docker_bin, "rm", "-f", container_name],
                        capture_output=True,
                        timeout=3,
                        env=clean_env,
                        check=False,
                    )
                except OSError:
                    pass
                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                return TestExecutionReport(
                    sandbox_available=True,
                    sandbox_status="timeout",
                    sandbox_message=(
                        f"Execution exceeded the {self.settings.SANDBOX_TIMEOUT_SECONDS}s sandbox timeout "
                        "(possible infinite loop or excessive computation)."
                    ),
                    generated_test_code=test_code,
                    stderr=f"TimeoutExpired after {self.settings.SANDBOX_TIMEOUT_SECONDS}s",
                    execution_time_ms=elapsed_ms,
                )
            except OSError as exc:
                return TestExecutionReport(
                    sandbox_available=False,
                    sandbox_status="error",
                    sandbox_message=f"Sandbox execution failed to start: {type(exc).__name__}",
                    generated_test_code=test_code,
                )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        stdout = self._truncate_output(proc.stdout or "", self.settings.SANDBOX_MAX_OUTPUT_BYTES)
        stderr = self._truncate_output(proc.stderr or "", self.settings.SANDBOX_MAX_OUTPUT_BYTES)
        cases = self._parse_pytest_cases(stdout)

        passed_count = sum(1 for c in cases if c.status == "passed")
        failed_count = sum(1 for c in cases if c.status == "failed")
        error_count = sum(1 for c in cases if c.status == "error")
        total_tests = len(cases)

        if proc.returncode == 0 and total_tests > 0 and passed_count == total_tests:
            status = "passed"
            msg = f"All {passed_count}/{total_tests} sandboxed tests passed."
        elif proc.returncode == 0 and total_tests == 0:
            status = "error"
            msg = "Sandbox ran pytest but zero test cases were collected; cannot mark tests as passed."
        elif failed_count > 0 or error_count > 0:
            status = "failed"
            msg = f"Sandboxed test run finished with {failed_count} failed and {error_count} error(s)."
        else:
            status = "error"
            msg = f"Sandbox pytest exited with status {proc.returncode}."

        return TestExecutionReport(
            sandbox_available=True,
            sandbox_status=status,  # type: ignore[arg-type]
            sandbox_message=msg,
            total_tests=total_tests,
            passed_count=passed_count,
            failed_count=failed_count,
            error_count=error_count,
            test_cases=cases,
            generated_test_code=test_code,
            stdout=stdout,
            stderr=stderr,
            execution_time_ms=elapsed_ms,
        )
