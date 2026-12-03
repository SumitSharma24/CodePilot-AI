import { Link, useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Bug,
  CheckCircle2,
  FlaskConical,
  Play,
  RefreshCw,
} from "lucide-react";
import { StatusBadge } from "../components/common/StatusBadge";

export function DashboardPage({ sessionsData, loading, error, onRefresh, onOpenSession }) {
  const navigate = useNavigate();
  const {
    sessions = [],
    total_sessions = 0,
    total_bugs_detected = 0,
    successful_corrections = 0,
    test_success_rate = 0,
  } = sessionsData || {};

  const stats = [
    {
      label: "Total Debug Sessions",
      value: total_sessions,
      icon: Activity,
      accent: "text-indigo-400 bg-indigo-500/15",
    },
    {
      label: "Bugs Detected",
      value: total_bugs_detected,
      icon: Bug,
      accent: "text-rose-400 bg-rose-500/15",
    },
    {
      label: "Successful Corrections",
      value: successful_corrections,
      icon: CheckCircle2,
      accent: "text-emerald-400 bg-emerald-500/15",
    },
    {
      label: "Test Success Rate",
      value: `${test_success_rate}%`,
      icon: FlaskConical,
      accent: "text-violet-400 bg-violet-500/15",
    },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="cp-card p-6 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-400">
            Autonomous Multi-Agent Python Debugger
          </div>
          <h1 className="text-2xl font-bold tracking-tight">CodePilot AI Dashboard</h1>
          <p className="text-sm cp-text-muted max-w-2xl">
            Submit Python code to a 6-agent LangGraph pipeline combining deterministic AST/Pylint checks,
            LLM-guided repair, Docker sandbox testing, and bounded validation.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 shrink-0">
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading}
            className="cp-btn-secondary px-3.5 py-2.5 rounded-lg text-sm font-medium flex items-center gap-2 cursor-pointer"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            onClick={() => navigate("/debugger")}
            className="cp-btn-primary px-4 py-2.5 rounded-lg text-sm font-semibold flex items-center gap-2 cursor-pointer"
          >
            <Play className="w-4 h-4" />
            <span>Quick Start Debugging</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg border border-rose-500/30 bg-rose-500/10 text-xs text-rose-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {stats.map(({ label, value, icon: Icon, accent }) => (
          <div key={label} className="cp-card p-4 flex items-center justify-between">
            <div>
              <div className="text-xs cp-text-muted">{label}</div>
              <div className="text-2xl font-bold mt-1">{value}</div>
            </div>
            <div className={`p-2.5 rounded-lg ${accent}`}>
              <Icon className="w-5 h-5" />
            </div>
          </div>
        ))}
      </div>

      <section className="cp-card overflow-hidden">
        <div className="p-4 border-b cp-border flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold">Recent Debugging Sessions</h2>
            <p className="text-xs cp-text-muted">Click any session to reopen it inside the split-screen debugger.</p>
          </div>
          <Link to="/history" className="text-xs font-medium text-indigo-400 hover:underline flex items-center gap-1">
            <span>View All</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        {sessions.length === 0 ? (
          <div className="p-8 text-center space-y-2">
            <p className="text-sm font-medium">No debugging sessions recorded yet</p>
            <p className="text-xs cp-text-muted">
              Launch a new debug session to inspect AST issues, generate fixes, and persist results in SQLite.
            </p>
          </div>
        ) : (
          <div className="divide-y cp-border">
            {sessions.slice(0, 6).map((session) => (
              <button
                key={session.session_id}
                type="button"
                onClick={() => onOpenSession(session.session_id)}
                className="w-full text-left px-4 py-3 flex flex-wrap items-center justify-between gap-3 hover:bg-indigo-500/5 transition-colors cursor-pointer"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={session.status} />
                    <span className="text-xs font-mono cp-text-muted">
                      {session.session_id.slice(0, 8)}
                    </span>
                    <span className="text-xs cp-text-muted">
                      {new Date(session.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div className="text-xs font-mono truncate cp-text-muted">{session.code_preview}</div>
                </div>

                <div className="flex items-center gap-4 text-xs shrink-0">
                  <span>
                    <strong>{session.bug_count}</strong> bugs
                  </span>
                  <span>
                    Tests:{" "}
                    <strong>
                      {session.tests_passed}/{session.tests_total}
                    </strong>
                  </span>
                  <StatusBadge
                    status={session.analysis_mode}
                    label={session.analysis_mode === "hybrid_ai" ? "Hybrid AI" : "Static"}
                  />
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
