import { Bug, GraduationCap, Info, ShieldAlert } from "lucide-react";
import { StatusBadge } from "../common/StatusBadge";

export function AnalysisPane({
  bugs = [],
  explanations,
  beginnerMode,
  onToggleBeginnerMode,
  verification,
  loading,
}) {
  const bugExplanations = explanations?.bug_explanations || [];

  return (
    <section className="cp-card flex flex-col overflow-hidden h-full">
      <div className="p-3 border-b cp-border flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Bug className="w-4 h-4 text-indigo-400" />
          <h2 className="text-sm font-semibold">AI &amp; Static Analysis</h2>
          <span className="px-2 py-0.5 rounded text-xs cp-card-muted">
            {bugs.length} {bugs.length === 1 ? "issue" : "issues"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {explanations?.analysis_mode && (
            <StatusBadge
              status={explanations.analysis_mode}
              label={explanations.analysis_mode === "hybrid_ai" ? "Hybrid AI + AST" : "Static Fallback"}
            />
          )}
          <button
            type="button"
            onClick={() => onToggleBeginnerMode(!beginnerMode)}
            className={`px-2.5 py-1 rounded-lg text-xs font-medium border flex items-center gap-1.5 cursor-pointer ${
              beginnerMode
                ? "bg-violet-500/20 text-violet-300 border-violet-500/40"
                : "cp-btn-secondary"
            }`}
          >
            <GraduationCap className="w-3.5 h-3.5" />
            <span>{beginnerMode ? "Beginner Mode ON" : "Beginner Mode"}</span>
          </button>
        </div>
      </div>

      <div className="p-4 space-y-4 overflow-y-auto max-h-[500px]">
        {loading && (
          <div className="cp-card-muted p-4 text-sm flex items-center gap-3">
            <div className="w-4 h-4 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
            <span>Coordinating LangGraph debugging agents...</span>
          </div>
        )}

        {!loading && !explanations && bugs.length === 0 && (
          <div className="cp-card-muted p-6 text-center space-y-2">
            <ShieldAlert className="w-8 h-8 mx-auto text-indigo-400 opacity-80" />
            <p className="text-sm font-medium">Ready to inspect your Python code</p>
            <p className="text-xs cp-text-muted max-w-md mx-auto">
              Click <strong>Debug Code</strong> to run all 6 agents (Detection, Analysis, Fixer, Sandbox Tests,
              Validation &amp; Optimization) or <strong>Static Scan</strong> for instant AST inspection.
            </p>
          </div>
        )}

        {explanations && (
          <div className="cp-card-muted p-3.5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
                {beginnerMode ? "Beginner-Friendly Summary" : "Analysis Summary"}
              </span>
              {verification && (
                <span className="text-[11px] cp-text-muted">
                  Syntax: {verification.syntax_valid ? "Valid" : "Invalid"} · Sandbox Tests:{" "}
                  {verification.tests_passed ? "Passed" : "Not Verified"}
                </span>
              )}
            </div>
            <p className="text-sm leading-relaxed">
              {beginnerMode ? explanations.beginner_summary : explanations.summary}
            </p>
            {bugs.length > 0 && (
              <div className="flex flex-wrap items-center gap-2 text-[11px]">
                <span className="px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/25">
                  Static AST: {bugs.filter((b) => b.source !== "ai_model").length}
                </span>
                <span className="px-2 py-0.5 rounded bg-violet-500/15 text-violet-300 border border-violet-500/25">
                  AI Model: {bugs.filter((b) => b.source === "ai_model").length}
                </span>
              </div>
            )}
            {verification?.verification_note && (
              <div className="text-[11px] cp-text-muted pt-1 border-t cp-border">
                {verification.verification_note}
              </div>
            )}
            {explanations.llm_status && (
              <div className="flex items-start gap-1.5 text-[11px] cp-text-muted pt-1 border-t cp-border">
                <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-indigo-400" />
                <span>{explanations.llm_status}</span>
              </div>
            )}
          </div>
        )}

        {bugs.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider cp-text-muted">
              Detected Issues ({bugs.length})
            </h3>
            {bugs.map((bug, idx) => {
              const matchedExp = bugExplanations[idx];
              return (
                <article key={`${bug.title}-${idx}`} className="cp-card-muted p-3.5 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={bug.severity} />
                      <span className="text-sm font-semibold">{bug.title}</span>
                    </div>
                    <div className="flex items-center gap-2 text-xs cp-text-muted">
                      {bug.line_number && (
                        <span className="font-mono px-1.5 py-0.5 rounded bg-slate-500/15">
                          Line {bug.line_number}
                        </span>
                      )}
                      <span className="px-1.5 py-0.5 rounded bg-indigo-500/10 text-indigo-300">
                        {bug.source === "ai_model" ? "AI" : "Static AST"}
                      </span>
                      <span>{Math.round((bug.confidence || 0.8) * 100)}% conf</span>
                    </div>
                  </div>

                  <p className="text-xs cp-text-muted leading-relaxed">
                    {beginnerMode && matchedExp
                      ? matchedExp.beginner_explanation
                      : bug.description}
                  </p>

                  {beginnerMode && matchedExp?.small_example && (
                    <div className="text-xs p-2 rounded bg-indigo-500/10 border border-indigo-500/20 text-indigo-200">
                      {matchedExp.small_example}
                    </div>
                  )}

                  <div className="text-xs pt-1 border-t cp-border">
                    <span className="font-medium text-emerald-400">Suggested Fix: </span>
                    <span className="cp-text-muted">{bug.suggested_resolution}</span>
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {explanations?.fix_changes_summary?.length > 0 && (
          <div className="cp-card-muted p-3.5 space-y-1.5">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
              Applied Corrections
            </h3>
            <ul className="list-disc pl-4 text-xs cp-text-muted space-y-1">
              {explanations.fix_changes_summary.map((item, i) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
