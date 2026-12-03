/**
 * Client-side isolated WebAssembly Python sandbox (Pyodide Web Worker).
 * Used only when the backend reports Docker sandbox is unavailable (e.g. Render PaaS).
 * Executes untrusted code purely inside a browser WebAssembly Web Worker with strict timeout.
 */

function categorizeTestName(name) {
  const lower = String(name || "").toLowerCase();
  if (
    lower.includes("empty") ||
    lower.includes("negative") ||
    lower.includes("edge") ||
    lower.includes("zero") ||
    lower.includes("none")
  ) {
    return "edge_case";
  }
  if (lower.includes("boundary") || lower.includes("single") || lower.includes("uniform")) {
    return "boundary";
  }
  if (lower.includes("regression")) {
    return "regression";
  }
  return "normal";
}

export function runWasmSandboxTests(code, testCode, timeoutMs = 35000) {
  return new Promise((resolve) => {
    if (typeof Worker === "undefined") {
      resolve({
        sandbox_available: false,
        sandbox_mode: "unavailable",
        sandbox_status: "unavailable",
        sandbox_message: "Web Workers are unavailable in this environment.",
        total_tests: 0,
        passed_count: 0,
        failed_count: 0,
        error_count: 0,
        test_cases: [],
        generated_test_code: testCode || "",
        stdout: "",
        stderr: "",
        execution_time_ms: 0,
      });
      return;
    }

    const worker = new Worker("/pyodide-worker.js");
    let settled = false;

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      worker.terminate();
      resolve({
        sandbox_available: true,
        sandbox_mode: "browser_wasm",
        sandbox_status: "timeout",
        sandbox_message: `Browser WebAssembly sandbox terminated after ${Math.round(
          timeoutMs / 1000
        )}s timeout (possible infinite loop).`,
        total_tests: 0,
        passed_count: 0,
        failed_count: 0,
        error_count: 1,
        test_cases: [],
        generated_test_code: testCode || "",
        stdout: "",
        stderr: "Execution timed out inside Browser WebAssembly sandbox.",
        execution_time_ms: timeoutMs,
      });
    }, timeoutMs);

    worker.onmessage = (event) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      worker.terminate();

      const payload = event.data || {};
      if (!payload.ok) {
        resolve({
          sandbox_available: false,
          sandbox_mode: "browser_wasm",
          sandbox_status: "error",
          sandbox_message: `Browser WebAssembly sandbox error: ${payload.error || "Execution failed"}`,
          total_tests: 0,
          passed_count: 0,
          failed_count: 0,
          error_count: 1,
          test_cases: [],
          generated_test_code: testCode || "",
          stdout: "",
          stderr: payload.error || "",
          execution_time_ms: payload.elapsedMs || 0,
        });
        return;
      }

      const cases = (payload.results || []).map((c) => ({
        name: c.name,
        category: categorizeTestName(c.name),
        status: c.status,
        duration_ms: c.duration_ms || 0,
        message: c.message || "",
      }));

      const total = cases.length;
      const passed = cases.filter((c) => c.status === "passed").length;
      const failed = cases.filter((c) => c.status === "failed").length;
      const errors = cases.filter((c) => c.status === "error").length;

      let status = "error";
      let message = "No test cases collected in Browser WebAssembly sandbox.";
      if (total > 0 && passed === total && failed === 0 && errors === 0) {
        status = "passed";
        message = `All ${passed}/${total} tests passed in isolated Browser WebAssembly Sandbox (Pyodide).`;
      } else if (failed > 0 || errors > 0) {
        status = "failed";
        message = `Browser WebAssembly Sandbox finished with ${failed} failed and ${errors} error(s).`;
      }

      resolve({
        sandbox_available: true,
        sandbox_mode: "browser_wasm",
        sandbox_status: status,
        sandbox_message: message,
        total_tests: total,
        passed_count: passed,
        failed_count: failed,
        error_count: errors,
        test_cases: cases,
        generated_test_code: testCode || "",
        stdout: payload.stdout || "",
        stderr: payload.stderr || "",
        execution_time_ms: payload.elapsedMs || 0,
      });
    };

    worker.onerror = (err) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      worker.terminate();
      resolve({
        sandbox_available: false,
        sandbox_mode: "browser_wasm",
        sandbox_status: "error",
        sandbox_message: `Browser WebAssembly sandbox failed to initialize: ${err?.message || "Worker error"}`,
        total_tests: 0,
        passed_count: 0,
        failed_count: 0,
        error_count: 1,
        test_cases: [],
        generated_test_code: testCode || "",
        stdout: "",
        stderr: err?.message || "Worker error",
        execution_time_ms: 0,
      });
    };

    worker.postMessage({ code, testCode });
  });
}
