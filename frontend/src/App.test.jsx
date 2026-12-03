import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import App from "./App";
import { runWasmSandboxTests } from "./services/wasmSandbox";

vi.mock("./services/wasmSandbox", () => ({
  runWasmSandboxTests: vi.fn(async () => ({
    sandbox_available: false,
    sandbox_mode: "unavailable",
    sandbox_status: "unavailable",
    sandbox_message: "Sandbox unavailable in test mock.",
    total_tests: 0,
    passed_count: 0,
    failed_count: 0,
    error_count: 0,
    test_cases: [],
    generated_test_code: "",
    stdout: "",
    stderr: "",
    execution_time_ms: 0,
  })),
}));

vi.mock("@monaco-editor/react", () => ({
  default: ({ value, onChange }) => (
    <textarea
      data-testid="mock-monaco-editor"
      value={value}
      onChange={(e) => onChange?.(e.target.value)}
    />
  ),
  DiffEditor: ({ original, modified }) => (
    <div data-testid="mock-diff-editor">
      <pre>{original}</pre>
      <pre>{modified}</pre>
    </div>
  ),
}));

vi.mock("./services/api", () => ({
  extractApiError: (e) => e?.message || "Error",
  fetchHealth: vi.fn(async () => ({
    status: "healthy",
    database: "connected",
    llm: { configured: false, provider: "openai", model: "gpt-4o-mini", mode: "static_fallback" },
    sandbox: { available: false, message: "Docker unavailable" },
  })),
  fetchSessions: vi.fn(async () => ({
    sessions: [],
    total_sessions: 0,
    total_bugs_detected: 0,
    successful_corrections: 0,
    test_success_rate: 0,
  })),
  runDebugWorkflow: vi.fn(async ({ code }) => ({
    session_id: "test-session-1234",
    status: "fixed_untested",
    original_code: code,
    corrected_code: "def ok():\n    return 1\n",
    detected_bugs: [
      {
        title: "Direct Division by Zero",
        category: "runtime_error",
        line_number: 2,
        severity: "critical",
        description: "Division by zero detected.",
        confidence: 1.0,
        suggested_resolution: "Add a zero check.",
        source: "static_analysis",
      },
    ],
    explanations: {
      summary: "Found 1 issue.",
      beginner_summary: "Simple explanation: dividing by zero crashes Python.",
      fix_changes_summary: ["Added zero guard."],
      analysis_mode: "static_fallback",
      llm_status: "Static fallback active",
      bug_explanations: [
        {
          bug_title: "Direct Division by Zero",
          standard_explanation: "Zero divisor.",
          beginner_explanation: "Dividing by zero is undefined.",
          small_example: "1 / 0 crashes.",
        },
      ],
    },
    test_results: {
      sandbox_available: false,
      sandbox_status: "unavailable",
      sandbox_message: "Docker sandbox unavailable.",
      total_tests: 0,
      passed_count: 0,
      failed_count: 0,
      error_count: 0,
      test_cases: [],
      generated_test_code: "",
    },
    optimization_report: {
      suggestions: [],
      overall_quality_note: "Clean structure.",
    },
    verification: {
      syntax_valid: true,
      execution_succeeded: false,
      tests_passed: false,
      logically_verified: false,
    },
    attempts_used: 1,
    max_attempts: 3,
    agent_trace: [
      {
        attempt: 1,
        agent_name: "Orchestrator Agent",
        status: "initialized",
        summary: "Initialized workflow.",
      },
    ],
  })),
  runStaticAnalyze: vi.fn(async () => ({ syntax_valid: true, bugs: [], pylint_warnings: [], metrics: {} })),
  runSandboxTest: vi.fn(),
  fetchSessionById: vi.fn(),
  deleteSessionById: vi.fn(),
  saveSessionTestResults: vi.fn(async () => ({})),
}));

describe("CodePilot AI App", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/");
  });

  it("renders dashboard and navigates to debugger", async () => {
    render(<App />);
    expect(await screen.findByText("CodePilot AI Dashboard")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Quick Start Debugging/i }));
    expect(await screen.findByText("Python Multi-Agent Debugger")).toBeInTheDocument();
  });

  it("executes debugging workflow and displays detected bugs, diff, and untested status when sandbox unavailable", async () => {
    window.history.pushState({}, "", "/debugger");
    render(<App />);
    const debugBtn = await screen.findByRole("button", { name: /Debug Code/i });
    fireEvent.click(debugBtn);
    expect(await screen.findByText("Direct Division by Zero")).toBeInTheDocument();
    expect(await screen.findByText("Fixed (Not Tested)")).toBeInTheDocument();
    expect(screen.queryByText("Fixed and Tested")).not.toBeInTheDocument();
    expect(await screen.findByTestId("mock-diff-editor")).toBeInTheDocument();
  });

  it("transitions to Fixed and Tested when Browser WASM sandbox runs and passes all tests", async () => {
    runWasmSandboxTests.mockResolvedValueOnce({
      sandbox_available: true,
      sandbox_mode: "browser_wasm",
      sandbox_status: "passed",
      sandbox_message: "All 2/2 tests passed in isolated Browser WebAssembly Sandbox (Pyodide).",
      total_tests: 2,
      passed_count: 2,
      failed_count: 0,
      error_count: 0,
      test_cases: [
        { name: "test_ok_normal_input", category: "normal", status: "passed", duration_ms: 2.0, message: "PASSED" },
        { name: "test_ok_empty_input", category: "edge_case", status: "passed", duration_ms: 1.5, message: "PASSED" },
      ],
      generated_test_code: "def test_ok_normal_input(): pass",
      stdout: "PASSED",
      stderr: "",
      execution_time_ms: 15,
    });

    const apiMod = await import("./services/api");
    apiMod.runDebugWorkflow.mockResolvedValueOnce({
      session_id: "wasm-pass-123",
      status: "fixed_untested",
      original_code: "def f(): return 1/0",
      corrected_code: "def f(): return 1",
      detected_bugs: [],
      explanations: {
        summary: "Fixed.",
        beginner_summary: "Fixed.",
        fix_changes_summary: [],
        analysis_mode: "static_fallback",
        llm_status: "Static fallback",
        bug_explanations: [],
      },
      test_results: {
        sandbox_available: false,
        sandbox_status: "unavailable",
        sandbox_message: "Docker unavailable",
        total_tests: 0,
        passed_count: 0,
        failed_count: 0,
        error_count: 0,
        test_cases: [],
        generated_test_code: "def test_ok_normal_input(): pass",
      },
      optimization_report: { suggestions: [], overall_quality_note: "Clean" },
      verification: {
        syntax_valid: true,
        execution_succeeded: false,
        tests_passed: false,
        logically_verified: false,
      },
      attempts_used: 1,
      max_attempts: 3,
      agent_trace: [],
    });

    window.history.pushState({}, "", "/debugger");
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: /Debug Code/i }));
    expect(await screen.findByText("Fixed and Tested")).toBeInTheDocument();
  });
});
