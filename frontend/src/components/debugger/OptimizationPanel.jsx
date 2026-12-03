import { Gauge, Sparkles } from "lucide-react";
import { StatusBadge } from "../common/StatusBadge";

export function OptimizationPanel({ optimizationReport }) {
  if (!optimizationReport) {
    return (
      <div className="cp-card-muted p-6 text-center text-sm cp-text-muted">
        Optimization recommendations will appear here after debugging finishes.
      </div>
    );
  }

  const { suggestions = [], overall_quality_note = "" } = optimizationReport;

  return (
    <div className="space-y-4">
      <div className="cp-card-muted p-3.5 flex items-start gap-2.5">
        <Sparkles className="w-4 h-4 text-violet-400 shrink-0 mt-0.5" />
        <p className="text-xs leading-relaxed">{overall_quality_note}</p>
      </div>

      {suggestions.length === 0 ? (
        <div className="cp-card-muted p-6 text-center text-xs cp-text-muted">
          No extra optimization anti-patterns found.
        </div>
      ) : (
        <div className="space-y-3">
          {suggestions.map((item, idx) => (
            <article key={`${item.title}-${idx}`} className="cp-card-muted p-3.5 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Gauge className="w-4 h-4 text-indigo-400" />
                  <span className="text-sm font-semibold">{item.title}</span>
                </div>
                <div className="flex items-center gap-2">
                  {item.line_number && (
                    <span className="text-xs font-mono px-1.5 py-0.5 rounded bg-slate-500/15 cp-text-muted">
                      Line {item.line_number}
                    </span>
                  )}
                  <StatusBadge status="info" label={item.category} />
                </div>
              </div>
              <p className="text-xs cp-text-muted">{item.explanation}</p>
              <div className="text-xs pt-1 border-t cp-border">
                <span className="font-medium text-indigo-400">Recommendation: </span>
                <span className="cp-text-muted">{item.recommendation}</span>
              </div>
              {item.complexity_note && (
                <div className="text-[11px] font-mono text-amber-300 bg-amber-500/10 border border-amber-500/20 px-2 py-1 rounded">
                  {item.complexity_note}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
