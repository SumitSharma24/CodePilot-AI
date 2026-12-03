import { Cpu, Layers, Lock, Terminal, Workflow } from "lucide-react";

const AGENTS = [
  {
    num: "Agent 1",
    name: "Orchestrator Agent",
    desc: "Initializes DebuggingState, coordinates the LangGraph StateGraph, enforces the max 3 retry bound, and generates the final optimization report.",
  },
  {
    num: "Agent 2",
    name: "Bug Detection Agent",
    desc: "Runs deterministic Python compile(), AST visitors, and Pylint checks alongside optional LLM bug detection, tagging every finding by source.",
  },
  {
    num: "Agent 3",
    name: "Code Analysis Agent",
    desc: "Explains program intent, edge cases, and root causes in both standard engineering terminology and beginner-friendly English.",
  },
  {
    num: "Agent 4",
    name: "Code Fixing Agent",
    desc: "Produces intent-preserving Python repairs and reads structured failure feedback from the Validation Agent on retry attempts.",
  },
  {
    num: "Agent 5",
    name: "Testing Agent",
    desc: "Generates pytest suites covering normal, boundary, and edge-case inputs and dispatches them to the isolated Docker sandbox.",
  },
  {
    num: "Agent 6",
    name: "Validation Agent",
    desc: "Checks compilation, residual static issues, and sandbox test results, distinguishing syntax, execution, test, and logical verification.",
  },
];

export function DocsPage() {
  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight">System Documentation</h1>
        <p className="text-xs cp-text-muted">
          Architecture overview, LangGraph multi-agent workflow, Docker sandbox security model, and REST APIs.
        </p>
      </div>

      <section className="cp-card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Workflow className="w-4 h-4 text-indigo-400" />
          <h2>Six-Agent LangGraph Architecture</h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {AGENTS.map((a) => (
            <div key={a.num} className="cp-card-muted p-3.5 space-y-1">
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-400">
                  {a.num}
                </span>
                <span className="text-sm font-semibold">{a.name}</span>
              </div>
              <p className="text-xs cp-text-muted leading-relaxed">{a.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="cp-card p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Lock className="w-4 h-4 text-emerald-400" />
          <h2>Isolated Docker Execution Sandbox</h2>
        </div>
        <p className="text-xs cp-text-muted leading-relaxed">
          Untrusted user Python code is never executed via <code>exec()</code>, <code>eval()</code>, or a host{" "}
          <code>subprocess</code>. When Docker is available, tests run inside <code>codepilot-python-sandbox</code>{" "}
          with:
        </p>
        <ul className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs cp-text-muted">
          <li className="cp-card-muted p-2.5 font-mono">--network=none (no outbound/inbound traffic)</li>
          <li className="cp-card-muted p-2.5 font-mono">--user=10001:10001 (non-root execution)</li>
          <li className="cp-card-muted p-2.5 font-mono">--read-only &amp; -v workspace:ro</li>
          <li className="cp-card-muted p-2.5 font-mono">--cpus=0.5 --memory=128m --pids-limit=64</li>
          <li className="cp-card-muted p-2.5 font-mono">--cap-drop=ALL --security-opt=no-new-privileges</li>
          <li className="cp-card-muted p-2.5 font-mono">Strict timeout + docker rm -f cleanup</li>
        </ul>
      </section>

      <section className="cp-card p-5 space-y-3">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Terminal className="w-4 h-4 text-violet-400" />
          <h2>Backend REST API Endpoints</h2>
        </div>
        <div className="divide-y cp-border border cp-border rounded-lg overflow-hidden text-xs">
          {[
            ["GET", "/", "Backend root liveness check"],
            ["GET", "/api/health", "Database, LLM provider, and Docker sandbox availability"],
            ["POST", "/api/debug", "Run full 6-agent LangGraph debugging workflow & persist session"],
            ["POST", "/api/analyze", "Run deterministic AST + compile + Pylint static analysis"],
            ["POST", "/api/test", "Execute generated or custom pytest suite in Docker sandbox"],
            ["GET", "/api/sessions", "Retrieve debugging history and dashboard metrics"],
            ["GET", "/api/sessions/{session_id}", "Fetch full saved debugging session by ID"],
            ["DELETE", "/api/sessions/{session_id}", "Delete a saved debugging session from SQLite"],
          ].map(([method, path, desc]) => (
            <div key={path} className="px-3.5 py-2.5 flex flex-wrap items-center gap-3" style={{ backgroundColor: "var(--cp-surface-2)" }}>
              <span className="font-mono font-semibold text-indigo-400 w-14">{method}</span>
              <span className="font-mono w-52">{path}</span>
              <span className="cp-text-muted">{desc}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="cp-card p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Layers className="w-4 h-4 text-blue-400" />
          <h2>Verification Semantics</h2>
        </div>
        <p className="text-xs cp-text-muted leading-relaxed">
          CodePilot AI explicitly distinguishes between <strong>syntax validity</strong>,{" "}
          <strong>sandbox execution</strong>, <strong>generated test pass status</strong>, and{" "}
          <strong>logical verification</strong>. Passing automated tests increases confidence for covered scenarios
          but does not prove the absence of every subtle domain bug.
        </p>
      </section>
    </div>
  );
}
