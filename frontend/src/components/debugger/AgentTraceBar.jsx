import { CheckCircle2, RefreshCw, Workflow } from "lucide-react";
import { StatusBadge } from "../common/StatusBadge";

export function AgentTraceBar({ agentTrace = [], attemptsUsed = 1, maxAttempts = 3, verification }) {
  if (!agentTrace.length) return null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 cp-card-muted p-3.5">
        <div className="flex items-center gap-2 text-xs font-semibold">
          <Workflow className="w-4 h-4 text-indigo-400" />
          <span>LangGraph Multi-Agent Execution Trace</span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30">
            <RefreshCw className="w-3 h-3" />
            Attempts: {attemptsUsed} / {maxAttempts}
          </span>
        </div>
      </div>

      {verification && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
          {[
            { label: "Syntax Valid", ok: verification.syntax_valid },
            { label: "Sandbox Executed", ok: verification.execution_succeeded },
            { label: "Tests Passed", ok: verification.tests_passed },
            { label: "Verified Fix", ok: verification.logically_verified },
          ].map((item) => (
            <div key={item.label} className="cp-card-muted p-2.5 flex items-center justify-between">
              <span className="cp-text-muted">{item.label}</span>
              <span className={item.ok ? "text-emerald-400 font-semibold" : "text-amber-400 font-semibold"}>
                {item.ok ? "Yes" : "No"}
              </span>
            </div>
          ))}
        </div>
      )}

      <ol className="space-y-2">
        {agentTrace.map((step, idx) => (
          <li key={idx} className="cp-card-muted p-3 flex items-start gap-3 text-xs">
            <CheckCircle2 className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
            <div className="flex-1 min-w-0">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{step.agent_name}</span>
                <div className="flex items-center gap-2">
                  <span className="cp-text-muted">Attempt {step.attempt}</span>
                  <StatusBadge status={step.status} />
                </div>
              </div>
              <p className="cp-text-muted mt-1">{step.summary}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
