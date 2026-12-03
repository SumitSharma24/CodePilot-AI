"""Security and isolation tests for the Docker sandbox service."""

import subprocess
from unittest.mock import patch

from app.core.config import Settings
from app.services.docker_sandbox import DockerSandboxService


def test_sandbox_refuses_host_execution_when_docker_unavailable():
    """When Docker is missing, sandbox returns unavailable and NEVER executes user code on host."""
    settings = Settings()
    sandbox = DockerSandboxService(settings)
    with patch("shutil.which", return_value=None):
        report = sandbox.execute_tests(
            code="import os\nraise RuntimeError('MUST_NOT_RUN_ON_HOST')\n",
            test_code="import submission\ndef test_x(): pass\n",
        )
    assert report.sandbox_available is False
    assert report.sandbox_status == "unavailable"
    assert "disabled" in report.sandbox_message.lower() or "unavailable" in report.sandbox_message.lower()


def test_sandbox_docker_command_security_flags():
    """Verify container command enforces network=none, non-root user, read-only fs, and cap-drop=ALL."""
    settings = Settings(SANDBOX_CPU_LIMIT="0.5", SANDBOX_MEMORY_LIMIT="128m")
    sandbox = DockerSandboxService(settings)
    cmd = sandbox.build_docker_command("codepilot-sbx-test", "/tmp/work")

    assert "--network=none" in cmd
    assert "--user=10001:10001" in cmd
    assert "--read-only" in cmd
    assert "--cap-drop=ALL" in cmd
    assert "--security-opt=no-new-privileges:true" in cmd
    assert "--cpus=0.5" in cmd
    assert "--memory=128m" in cmd


def test_sandbox_infinite_loop_timeout_handling():
    """Simulate runaway container timeout and verify docker rm -f cleanup + timeout report."""
    settings = Settings(SANDBOX_TIMEOUT_SECONDS=2, LLM_API_KEY="super-secret-do-not-leak")
    sandbox = DockerSandboxService(settings)

    with (
        patch.object(sandbox, "check_availability", return_value=(True, "ready")),
        patch("shutil.which", return_value="/usr/bin/docker"),
        patch("subprocess.run") as mock_run,
    ):
        mock_run.side_effect = [
            subprocess.TimeoutExpired(cmd="docker run", timeout=2),
            subprocess.CompletedProcess(args=["docker", "rm", "-f"], returncode=0, stdout="", stderr=""),
        ]
        report = sandbox.execute_tests(
            code="def loop():\n    while True:\n        pass\n",
            test_code="import submission\ndef test_loop():\n    submission.loop()\n",
        )

    assert report.sandbox_status == "timeout"
    assert "timeout" in report.sandbox_message.lower()
    # Ensure LLM_API_KEY was never passed into subprocess env
    run_env = mock_run.call_args_list[0].kwargs["env"]
    assert "LLM_API_KEY" not in run_env
    # Ensure forced container removal ran
    assert mock_run.call_count == 2
    assert mock_run.call_args_list[1].args[0][1:3] == ["rm", "-f"]


def test_sandbox_runtime_exception_and_corrected_code_execution():
    """Verify failed pytest runtime exception vs passing corrected code execution parsing."""
    settings = Settings()
    sandbox = DockerSandboxService(settings)

    failed_proc = subprocess.CompletedProcess(
        args=["docker"],
        returncode=1,
        stdout="test_submission.py::test_div_zero FAILED\n",
        stderr="E   ZeroDivisionError: division by zero\n",
    )
    passed_proc = subprocess.CompletedProcess(
        args=["docker"],
        returncode=0,
        stdout="test_submission.py::test_div_normal PASSED\ntest_submission.py::test_div_zero PASSED\n",
        stderr="",
    )

    with (
        patch.object(sandbox, "check_availability", return_value=(True, "ready")),
        patch("shutil.which", return_value="/usr/bin/docker"),
        patch("subprocess.run", side_effect=[failed_proc, passed_proc]),
    ):
        fail_report = sandbox.execute_tests("def f(): return 1/0", "def test_div_zero(): pass")
        pass_report = sandbox.execute_tests("def f(): return 1", "def test_div_normal(): pass")

    assert fail_report.sandbox_status == "failed"
    assert fail_report.failed_count == 1
    assert "ZeroDivisionError" in fail_report.stderr

    assert pass_report.sandbox_status == "passed"
    assert pass_report.passed_count == 2
    assert pass_report.failed_count == 0
