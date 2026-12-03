import { AlertCircle, CheckCircle2, Play, ShieldAlert, Terminal, XCircle } from "lucide-react";
import { StatusBadge } from "../common/StatusBadge";

export function TestResultsPanel({ testResults, onRerunTests, rerunning }) {
  if (!testResults) {
    return (
      <div className="cp-card-muted p-6 text-center text-sm cp-text-muted">
        Run <strong>Debug Code</strong> to generate automated test cases and inspect sandbox execution results.
      </div>
    );
  }

  const {
    sandbox_available,
    sandbox_mode,
    sandbox_status,
    sandbox_message,
    total_tests = 0,
    passed_count = 0,
    failed_count = 0,
    error_count = 0,
    test_cases = [],
    generated_test_code = "",
    stdout = "",
    stderr = "",
    execution_time_ms = 0,
  } = testResults;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 cp-card-muted p-3.5">
        <div className="flex items-center gap-3">
          {sandbox_status === "passed" ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
          ) : sandbox_status === "unavailable" || sandbox_status === "skipped" ? (
            <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0" />
          ) : (
            <XCircle className="w-5 h-5 text-rose-400 shrink-0" />
          )}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-semibold">Sandbox Execution Status</span>
              <StatusBadge status={sandbox_status} />
              {sandbox_mode === "browser_wasm" && (
                <span className="px-2 py-0.5 rounded text-[11px] font-medium bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
                  Browser WebAssembly (Pyodide)
                </span>
              )}
              {execution_time_ms > 0 && (
                <span className="text-xs cp-text-muted">{execution_time_ms} ms</span>
              )}
            </div>
            <p className="text-xs cp-text-muted mt-0.5">{sandbox_message}</p>
          </div>
        </div>

        {onRerunTests && (
          <button
            type="button"
            disabled={rerunning}
            onClick={onRerunTests}
            className="cp-btn-secondary px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            <span>{rerunning ? "Running..." : "Re-run in Sandbox"}</span>
          </button>
        )}
      </div>

      {rerunning && (
        <div className="p-3 rounded-lg border border-indigo-500/30 bg-indigo-500/10 text-xs flex items-center gap-2.5">
          <div className="w-3.5 h-3.5 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin shrink-0" />
          <span>Running generated pytest suite in isolated sandbox...</span>
        </div>
      )}

      {!sandbox_available && !rerunning && (
        <div className="p-3.5 rounded-lg border border-amber-500/30 bg-amber-500/10 text-xs flex items-start gap-2.5">
          <AlertCircle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div className="space-y-1">
            <div className="font-semibold text-amber-300">
              Isolated Docker Sandbox Not Active on Host
            </div>
            <p className="cp-text-muted">
              For security, CodePilot AI never runs arbitrary user Python code on the backend host via{" "}
              <code>exec()</code>, <code>eval()</code>, or host <code>subprocess</code>. Build{" "}
              <code>docker/Dockerfile.sandbox</code> and start Docker to execute the generated pytest suite below.
            </p>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="cp-card-muted p-3">
          <div className="text-xs cp-text-muted">Total Tests</div>
          <div className="text-xl font-bold mt-0.5">{total_tests}</div>
        </div>
        <div className="cp-card-muted p-3">
          <div className="text-xs cp-text-muted">Passed</div>
          <div className="text-xl font-bold text-emerald-400 mt-0.5">{passed_count}</div>
        </div>
        <div className="cp-card-muted p-3">
          <div className="text-xs cp-text-muted">Failed</div>
          <div className="text-xl font-bold text-rose-400 mt-0.5">{failed_count}</div>
        </div>
        <div className="cp-card-muted p-3">
          <div className="text-xs cp-text-muted">Errors</div>
          <div className="text-xl font-bold text-amber-400 mt-0.5">{error_count}</div>
        </div>
      </div>

      {test_cases.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider cp-text-muted">
            Individual Test Cases
          </h3>
          <div className="divide-y cp-border border cp-border rounded-lg overflow-hidden">
            {test_cases.map((tc, idx) => (
              <div
                key={`${tc.name}-${idx}`}
                className="px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
                style={{ backgroundColor: "var(--cp-surface-2)" }}
              >
                <div className="flex items-center gap-2 font-mono">
                  <StatusBadge status={tc.status} />
                  <span>{tc.name}</span>
                </div>
                <span className="px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-300 capitalize">
                  {String(tc.category || "normal").replace("_", " ")}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {(stdout || stderr) && (
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider cp-text-muted">
            <Terminal className="w-3.5 h-3.5" />
            <span>Sandbox Output</span>
          </div>
          <pre className="p-3 rounded-lg bg-black/50 border cp-border text-xs font-mono overflow-x-auto max-h-56 text-slate-200 whitespace-pre-wrap">
            {[stdout, stderr].filter(Boolean).join("\n--- STDERR ---\n")}
          </pre>
        </div>
      )}

      {generated_test_code && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider cp-text-muted">
            Generated Pytest Suite (test_submission.py)
          </h3>
          <pre className="p-3 rounded-lg bg-black/40 border cp-border text-xs font-mono overflow-x-auto max-h-64 text-indigo-200 whitespace-pre">
            {generated_test_code}
          </pre>
        </div>
      )}
    </div>
  );
}
