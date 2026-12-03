/* Isolated Web Worker running Python via Pyodide WebAssembly */

let pyodideInstance = null;
let pyodideReadyPromise = null;

async function getPyodide() {
  if (pyodideInstance) return pyodideInstance;
  if (!pyodideReadyPromise) {
    pyodideReadyPromise = (async () => {
      importScripts("https://cdn.jsdelivr.net/pyodide/v0.27.2/full/pyodide.js");
      const py = await loadPyodide({
        indexURL: "https://cdn.jsdelivr.net/pyodide/v0.27.2/full/",
      });
      pyodideInstance = py;
      return py;
    })();
  }
  return pyodideReadyPromise;
}

const PYTEST_SHIM = `
import math

class _Approx:
    def __init__(self, expected, rel=1e-6, abs=1e-12):
        self.expected = expected
        self.rel = rel
        self.abs = abs

    def __eq__(self, actual):
        if isinstance(self.expected, (list, tuple)) and isinstance(actual, (list, tuple)):
            if len(self.expected) != len(actual):
                return False
            return all(_Approx(e, self.rel, self.abs) == a for e, a in zip(self.expected, actual))
        try:
            return math.isclose(float(actual), float(self.expected), rel_tol=self.rel, abs_tol=self.abs)
        except (TypeError, ValueError):
            return actual == self.expected

    def __repr__(self):
        return f"approx({self.expected!r})"

def approx(expected, rel=1e-6, abs=1e-12):
    return _Approx(expected, rel=rel, abs=abs)

class _RaisesContext:
    def __init__(self, expected_exc):
        self.expected_exc = expected_exc
        self.value = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is None:
            raise AssertionError(f"DID NOT RAISE {self.expected_exc}")
        if issubclass(exc_type, self.expected_exc):
            self.value = exc_val
            return True
        return False

def raises(expected_exc):
    return _RaisesContext(expected_exc)

def fail(msg=""):
    raise AssertionError(msg or "pytest.fail()")

class _Skipped(Exception):
    pass

def skip(msg=""):
    raise _Skipped(msg)
`;

const RUNNER_SCRIPT = `
import contextlib
import importlib
import io
import json
import sys
import time
import traceback

for mod_name in ("submission", "test_submission", "pytest"):
    sys.modules.pop(mod_name, None)

if "/home/pyodide" not in sys.path:
    sys.path.insert(0, "/home/pyodide")

importlib.invalidate_caches()

results = []
stdout_buf = io.StringIO()
stderr_buf = io.StringIO()

try:
    test_mod = importlib.import_module("test_submission")
    test_funcs = [
        (name, obj)
        for name, obj in vars(test_mod).items()
        if name.startswith("test_") and callable(obj)
    ]

    for name, fn in test_funcs:
        t0 = time.perf_counter()
        case_out = io.StringIO()
        case_err = io.StringIO()
        try:
            with contextlib.redirect_stdout(case_out), contextlib.redirect_stderr(case_err):
                fn()
            dur = round((time.perf_counter() - t0) * 1000, 2)
            results.append({"name": name, "status": "passed", "duration_ms": dur, "message": "PASSED"})
            stdout_buf.write(f"test_submission.py::{name} PASSED ({dur} ms)\\n")
        except AssertionError as exc:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            msg = str(exc) or "AssertionError"
            results.append({"name": name, "status": "failed", "duration_ms": dur, "message": msg})
            stdout_buf.write(f"test_submission.py::{name} FAILED\\n")
            stderr_buf.write(f"FAILED {name}: {traceback.format_exc()}\\n")
        except Exception as exc:
            dur = round((time.perf_counter() - t0) * 1000, 2)
            if type(exc).__name__ == "_Skipped":
                results.append({"name": name, "status": "skipped", "duration_ms": dur, "message": str(exc)})
                stdout_buf.write(f"test_submission.py::{name} SKIPPED\\n")
            else:
                results.append({"name": name, "status": "error", "duration_ms": dur, "message": f"{type(exc).__name__}: {exc}"})
                stdout_buf.write(f"test_submission.py::{name} ERROR\\n")
                stderr_buf.write(f"ERROR {name}: {traceback.format_exc()}\\n")

        if case_out.getvalue():
            stdout_buf.write(case_out.getvalue())
        if case_err.getvalue():
            stderr_buf.write(case_err.getvalue())
except Exception as exc:
    stderr_buf.write(traceback.format_exc())

json.dumps({
    "results": results,
    "stdout": stdout_buf.getvalue(),
    "stderr": stderr_buf.getvalue(),
})
`;

self.onmessage = async (event) => {
  const { code, testCode } = event.data || {};
  const started = performance.now();
  try {
    const py = await getPyodide();
    py.FS.writeFile("/home/pyodide/pytest.py", PYTEST_SHIM);
    py.FS.writeFile("/home/pyodide/submission.py", code || "");
    py.FS.writeFile("/home/pyodide/test_submission.py", testCode || "");

    const rawJson = await py.runPythonAsync(RUNNER_SCRIPT);
    const parsed = JSON.parse(rawJson);
    const elapsedMs = Math.round((performance.now() - started) * 100) / 100;
    self.postMessage({
      ok: true,
      results: parsed.results || [],
      stdout: parsed.stdout || "",
      stderr: parsed.stderr || "",
      elapsedMs,
    });
  } catch (err) {
    self.postMessage({
      ok: false,
      error: err?.message || String(err),
      elapsedMs: Math.round((performance.now() - started) * 100) / 100,
    });
  }
};
