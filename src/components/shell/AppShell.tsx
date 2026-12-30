import type { ReactNode } from "react";
import { ShieldCheck } from "lucide-react";
import { Sidebar } from "./Sidebar";

function TopBar() {
  return (
    <header className="topbar">
      <div className="topbar-context"><span className="topbar-kicker">PERSONAL ASSISTANT</span><span className="topbar-divider" aria-hidden="true">/</span><strong>CONTROL CENTER</strong></div>
      <div className="topbar-actions">
        <span className="topbar-secure"><ShieldCheck size={15} aria-hidden="true" /> LOCAL SESSION</span>
        <span className="topbar-status"><span className="status-dot status-dot--warning" aria-hidden="true" /> Gemini setup required</span>
        <label className="theme-toggle">
          <input className="theme-toggle__input" type="checkbox" aria-label="Use light theme" />
          <span className="theme-toggle__track" aria-hidden="true"><span className="theme-toggle__thumb" /></span>
          <span className="theme-toggle__label">Light</span>
        </label>
      </div>
    </header>
  );
}

export function AppShell({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="main-column">
        <TopBar />
        <main id="main-content" className="main-content">{children}</main>
        <footer className="app-footer"><span>MIDCRUSH JARVIS 5.0</span><span>Gemini-powered assistant · Local-first control room</span></footer>
      </div>
    </div>
  );
}
