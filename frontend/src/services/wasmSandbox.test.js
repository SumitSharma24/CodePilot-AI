import { afterEach, describe, expect, it, vi } from "vitest";
import { runWasmSandboxTests } from "./wasmSandbox";

describe("Browser WebAssembly Python sandbox", () => {
  const originalWorker = globalThis.Worker;

  afterEach(() => {
    globalThis.Worker = originalWorker;
    vi.useRealTimers();
  });

  it("reports passed test cases from isolated worker execution", async () => {
    class MockWorker {
      constructor() {
        this.onmessage = null;
        this.onerror = null;
      }
      postMessage() {
        setTimeout(() => {
          this.onmessage?.({
            data: {
              ok: true,
              results: [
                { name: "test_normal_input", status: "passed", duration_ms: 4.2, message: "PASSED" },
                { name: "test_empty_input", status: "passed", duration_ms: 2.1, message: "PASSED" },
              ],
              stdout: "test_submission.py::test_normal_input PASSED\n",
              stderr: "",
              elapsedMs: 12.5,
            },
          });
        }, 0);
      }
      terminate() {}
    }
    globalThis.Worker = MockWorker;

    const report = await runWasmSandboxTests("def f(x): return x", "def test_normal_input(): pass");
    expect(report.sandbox_available).toBe(true);
    expect(report.sandbox_mode).toBe("browser_wasm");
    expect(report.sandbox_status).toBe("passed");
    expect(report.total_tests).toBe(2);
    expect(report.passed_count).toBe(2);
    expect(report.test_cases[1].category).toBe("edge_case");
  });

  it("terminates worker and returns timeout status on infinite loop", async () => {
    vi.useFakeTimers();
    const terminateSpy = vi.fn();

    class HangingWorker {
      postMessage() {}
      terminate() {
        terminateSpy();
      }
    }
    globalThis.Worker = HangingWorker;

    const promise = runWasmSandboxTests("while True: pass", "def test_x(): pass", 5000);
    vi.advanceTimersByTime(5000);
    const report = await promise;

    expect(terminateSpy).toHaveBeenCalledTimes(1);
    expect(report.sandbox_status).toBe("timeout");
  });
});
