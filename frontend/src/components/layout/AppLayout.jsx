import { useState } from "react";
import { Sidebar } from "./Sidebar";
import { TopNav } from "./TopNav";

export function AppLayout({ children, currentSessionId, theme, resolvedTheme, onCycleTheme, health }) {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      <Sidebar mobileOpen={mobileOpen} onClose={() => setMobileOpen(false)} />
      <div className="flex-1 flex flex-col min-w-0">
        <TopNav
          onOpenMenu={() => setMobileOpen(true)}
          currentSessionId={currentSessionId}
          theme={theme}
          resolvedTheme={resolvedTheme}
          onCycleTheme={onCycleTheme}
          health={health}
        />
        <main className="flex-1 p-4 md:p-6 overflow-x-hidden">{children}</main>
      </div>
    </div>
  );
}
