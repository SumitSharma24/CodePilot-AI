import { useMemo, useState } from "react";
import { FolderOpen, Search, Trash2 } from "lucide-react";
import { StatusBadge } from "../components/common/StatusBadge";
import { ConfirmDialog } from "../components/common/ConfirmDialog";

export function HistoryPage({ sessionsData, loading, error, onOpenSession, onDeleteSession }) {
  const [query, setQuery] = useState("");
  const [pendingDeleteId, setPendingDeleteId] = useState(null);

  const sessions = sessionsData?.sessions || [];
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return sessions;
    return sessions.filter(
      (s) =>
        s.session_id.toLowerCase().includes(q) ||
        s.code_preview.toLowerCase().includes(q) ||
        s.status.toLowerCase().includes(q)
    );
  }, [query, sessions]);

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Debugging History</h1>
          <p className="text-xs cp-text-muted">
            Persisted SQLite sessions survive restarts. Reopen any session or remove entries permanently.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 cp-text-muted absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by session ID, code, status..."
            aria-label="Filter debugging sessions"
            className="w-full pl-9 pr-3 py-2 rounded-lg text-xs cp-card-muted focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg border border-rose-500/30 bg-rose-500/10 text-xs text-rose-300">
          {error}
        </div>
      )}

      <div className="cp-card overflow-hidden">
        {loading && sessions.length === 0 ? (
          <div className="p-8 text-center text-sm cp-text-muted">Loading debugging history...</div>
        ) : filtered.length === 0 ? (
          <div className="p-8 text-center text-sm cp-text-muted">
            {sessions.length === 0 ? "No sessions saved yet." : "No matching sessions found."}
          </div>
        ) : (
          <div className="divide-y cp-border">
            {filtered.map((session) => (
              <div
                key={session.session_id}
                className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={session.status} />
                    <span className="text-xs font-mono cp-text-muted">{session.session_id}</span>
                    <span className="text-xs cp-text-muted">
                      {new Date(session.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div className="text-xs font-mono truncate">{session.code_preview}</div>
                  <div className="flex flex-wrap items-center gap-3 text-xs cp-text-muted">
                    <span>Bugs: {session.bug_count}</span>
                    <span>
                      Tests: {session.tests_passed}/{session.tests_total}
                    </span>
                    <span>Mode: {session.analysis_mode}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => onOpenSession(session.session_id)}
                    className="cp-btn-secondary px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
                  >
                    <FolderOpen className="w-3.5 h-3.5" />
                    <span>Reopen</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setPendingDeleteId(session.session_id)}
                    className="px-3 py-1.5 rounded-lg text-xs font-medium border border-rose-500/30 bg-rose-500/10 text-rose-400 hover:bg-rose-500/20 flex items-center gap-1.5 cursor-pointer"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Delete</span>
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <ConfirmDialog
        open={Boolean(pendingDeleteId)}
        title="Delete debugging session?"
        message="This will permanently remove the saved code, bug report, and test output from SQLite."
        confirmLabel="Delete Session"
        onCancel={() => setPendingDeleteId(null)}
        onConfirm={() => {
          if (pendingDeleteId) {
            onDeleteSession(pendingDeleteId);
          }
          setPendingDeleteId(null);
        }}
      />
    </div>
  );
}
