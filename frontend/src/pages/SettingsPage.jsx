import { CheckCircle2, Cpu, Database, RefreshCw } from "lucide-react";

export function SettingsPage({
  theme,
  systemScheme,
  onSetTheme,
  defaultBeginnerMode,
  onToggleDefaultBeginnerMode,
  health,
  onRefreshHealth,
}) {
  const themeOptions = [
    { value: "dark", label: "Dark", desc: "Deep charcoal developer workspace (default)" },
    { value: "light", label: "Light", desc: "High-contrast daylight surface" },
    {
      value: "light dark",
      label: `System (Currently ${systemScheme})`,
      desc: "Automatically matches your OS color scheme",
    },
  ];

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight">Settings &amp; Environment Status</h1>
        <p className="text-xs cp-text-muted">
          Configure workspace theme, learning defaults, and inspect backend LLM &amp; sandbox readiness.
        </p>
      </div>

      <section className="cp-card p-5 space-y-4">
        <h2 className="text-sm font-semibold">Appearance Theme</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {themeOptions.map((opt) => {
            const active = theme === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => onSetTheme(opt.value)}
                className={`text-left p-3.5 rounded-lg border transition-colors cursor-pointer ${
                  active
                    ? "border-indigo-500 bg-indigo-500/15"
                    : "cp-card-muted hover:border-indigo-500/50"
                }`}
              >
                <div className="text-sm font-semibold">{opt.label}</div>
                <div className="text-xs cp-text-muted mt-1">{opt.desc}</div>
              </button>
            );
          })}
        </div>
      </section>

      <section className="cp-card p-5 space-y-3">
        <h2 className="text-sm font-semibold">Learning Mode Default</h2>
        <label className="flex items-start gap-3 cursor-pointer">
          <input
            type="checkbox"
            checked={defaultBeginnerMode}
            onChange={(e) => onToggleDefaultBeginnerMode(e.target.checked)}
            className="mt-0.5 accent-indigo-500"
          />
          <div>
            <div className="text-sm font-medium">Enable &ldquo;Explain Like I&apos;m a Beginner&rdquo; by default</div>
            <p className="text-xs cp-text-muted">
              Uses plain English, small examples, and explains why original code failed and why the fix works.
            </p>
          </div>
        </label>
      </section>

      <section className="cp-card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold">Backend Diagnostics</h2>
          <button
            type="button"
            onClick={onRefreshHealth}
            className="cp-btn-secondary px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Re-check</span>
          </button>
        </div>

        {!health ? (
          <div className="text-xs cp-text-muted">Unable to reach backend /api/health endpoint.</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
            <div className="cp-card-muted p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 font-semibold">
                <Database className="w-4 h-4 text-emerald-400" />
                <span>SQLite Database</span>
              </div>
              <div className="cp-text-muted">Status: {health.database}</div>
            </div>

            <div className="cp-card-muted p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 font-semibold">
                <Cpu className="w-4 h-4 text-indigo-400" />
                <span>LLM Provider</span>
              </div>
              <div className="cp-text-muted">
                {health.llm?.configured
                  ? `Active (${health.llm.provider} / ${health.llm.model})`
                  : "No API key configured — Static Fallback active"}
              </div>
            </div>

            <div className="cp-card-muted p-3.5 space-y-1.5">
              <div className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Execution Sandbox</span>
              </div>
              <div className="cp-text-muted">
                {health.sandbox?.available
                  ? `Docker Ready (${health.sandbox.image})`
                  : "Browser WebAssembly Sandbox (Pyodide) Active · Docker unavailable on host"}
              </div>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
