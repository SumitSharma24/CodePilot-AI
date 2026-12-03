import { NavLink } from "react-router-dom";
import {
  BookOpen,
  BugPlay,
  Cpu,
  History,
  LayoutDashboard,
  Settings,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/debugger", label: "New Debug Session", icon: BugPlay },
  { to: "/history", label: "Debugging History", icon: History },
  { to: "/docs", label: "Documentation", icon: BookOpen },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar({ mobileOpen, onClose }) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 shrink-0 border-r cp-border flex flex-col transition-transform duration-200 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
        style={{ backgroundColor: "var(--cp-surface)" }}
      >
        <div className="h-14 px-4 flex items-center justify-between border-b cp-border">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-indigo-500 to-blue-500 flex items-center justify-center text-white shadow-sm">
              <Cpu className="w-4 h-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight">CodePilot AI</div>
              <div className="text-[11px] cp-text-muted leading-none">Multi-Agent Debugger</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="lg:hidden p-1.5 rounded-md cp-text-muted hover:text-white cursor-pointer"
            aria-label="Close navigation sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1" aria-label="Main navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-indigo-500/15 text-indigo-400 border border-indigo-500/30"
                    : "cp-text-muted hover:bg-indigo-500/5 hover:text-indigo-300 border border-transparent"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t cp-border">
          <div className="cp-card-muted p-3 text-xs space-y-1">
            <div className="font-semibold text-indigo-400">6-Agent LangGraph</div>
            <p className="cp-text-muted leading-relaxed">
              AST + AI Detection, Explanation, Fixer, Sandbox Tests &amp; Bounded Validation.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}
