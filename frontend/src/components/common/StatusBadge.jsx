const STATUS_STYLES = {
  resolved: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  passed: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
  fixed_untested: "bg-blue-500/15 text-blue-400 border-blue-500/30",
  needs_review: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  unavailable: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  syntax_error: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  failed: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  timeout: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  error: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  critical: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  high: "bg-orange-500/15 text-orange-400 border-orange-500/30",
  medium: "bg-amber-500/15 text-amber-400 border-amber-500/30",
  low: "bg-sky-500/15 text-sky-400 border-sky-500/30",
  info: "bg-slate-500/15 text-slate-400 border-slate-500/30",
  hybrid_ai: "bg-violet-500/15 text-violet-400 border-violet-500/30",
  static_fallback: "bg-indigo-500/15 text-indigo-400 border-indigo-500/30",
};

const DEFAULT_LABELS = {
  resolved: "Fixed and Tested",
  fixed_untested: "Fixed (Not Tested)",
  needs_review: "Needs Review",
  syntax_error: "Syntax Error",
  hybrid_ai: "AI + Static AST",
  static_fallback: "Static AST Fallback",
};

export function StatusBadge({ status, label }) {
  const key = String(status || "info").toLowerCase();
  const classes = STATUS_STYLES[key] || STATUS_STYLES.info;
  const display = label || DEFAULT_LABELS[key] || String(status || "unknown").replaceAll("_", " ");
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium border ${classes}`}
    >
      {display}
    </span>
  );
}
