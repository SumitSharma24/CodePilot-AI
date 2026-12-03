import { Link } from "react-router-dom";
import { Menu, Monitor, Moon, Settings, Sun, User } from "lucide-react";

export function TopNav({ onOpenMenu, currentSessionId, theme, resolvedTheme, onCycleTheme, health }) {
  const ThemeIcon = theme === "light dark" ? Monitor : resolvedTheme === "dark" ? Moon : Sun;
  const themeLabel =
    theme === "light dark"
      ? `Theme: System (${resolvedTheme})`
      : `Theme: ${theme === "dark" ? "Dark" : "Light"}`;

  return (
    <header
      className="h-14 border-b cp-border px-4 flex items-center justify-between gap-3 shrink-0"
      style={{ backgroundColor: "var(--cp-surface)" }}
    >
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onOpenMenu}
          className="lg:hidden p-2 rounded-lg cp-btn-secondary cursor-pointer"
          aria-label="Open navigation sidebar"
        >
          <Menu className="w-4 h-4" />
        </button>

        <div className="flex items-center gap-2 min-w-0">
          <span className="font-semibold text-sm truncate">CodePilot AI Workspace</span>
          {currentSessionId ? (
            <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-md text-xs font-mono bg-indigo-500/10 text-indigo-400 border border-indigo-500/25 truncate max-w-[200px]">
              Session: {currentSessionId.slice(0, 8)}
            </span>
          ) : (
            <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-md text-xs cp-card-muted cp-text-muted">
              Ready
            </span>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2">
        {health && (
          <span
            className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs cp-card-muted"
            title={health.sandbox?.message || "System status"}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                health.database === "connected" ? "bg-emerald-400" : "bg-rose-400"
              }`}
            />
            <span>{health.llm?.configured ? `LLM: ${health.llm.model}` : "Static Fallback"}</span>
          </span>
        )}

        <button
          type="button"
          onClick={onCycleTheme}
          title={themeLabel}
          aria-label={themeLabel}
          className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
        >
          <ThemeIcon className="w-3.5 h-3.5" />
          <span className="hidden sm:inline">
            {theme === "light dark" ? "System" : theme === "dark" ? "Dark" : "Light"}
          </span>
        </button>

        <Link
          to="/settings"
          className="cp-btn-secondary p-2 rounded-lg"
          aria-label="Settings"
          title="Settings"
        >
          <Settings className="w-4 h-4" />
        </Link>

        <div className="hidden sm:flex items-center gap-2 pl-2 border-l cp-border">
          <div className="w-7 h-7 rounded-full bg-indigo-500/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <User className="w-3.5 h-3.5" />
          </div>
          <span className="text-xs font-medium">CSE Student</span>
        </div>
      </div>
    </header>
  );
}
