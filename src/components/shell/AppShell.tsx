import type { ReactNode } from "react";
import {
  Activity, Bot, History, LayoutDashboard, ListTodo, PlugZap, Settings2, ShieldCheck, Workflow
} from "lucide-react";

const destinations = [
  { href: "/", label: "Overview", Icon: LayoutDashboard },
  { href: "/agents", label: "Agents", Icon: Bot },
  { href: "/workflows", label: "Workflows", Icon: Workflow },
  { href: "/connections", label: "Connections", Icon: PlugZap },
  { href: "/tasks", label: "Tasks", Icon: ListTodo },
  { href: "/history", label: "History", Icon: History },
  { href: "/settings", label: "Settings", Icon: Settings2 }
];

function Sidebar() {
  return (
    <aside className="sidebar">
      <a className="brand" href="/" aria-label="MIDCRUSH JARVIS home">
        <span className="brand-mark" aria-hidden="true">M</span>
        <span className="brand-copy"><strong>MIDCRUSH</strong><small>JARVIS <span>5.0</span></small></span>
      </a>
      <details className="sidebar-navigation" open>
        <summary>Workspace navigation</summary>
        <div className="sidebar-section-label">WORKSPACE</div>
        <nav aria-label="Primary navigation">
          <ul className="navigation-list">
            {destinations.map(({ href, label, Icon }) => (
              <li key={href}><a className="navigation-link" href={href}><Icon size={18} strokeWidth={1.8} aria-hidden="true" /><span>{label}</span></a></li>
            ))}
          </ul>
        </nav>
      </details>
      <div className="sidebar-bottom">
        <div className="sidebar-section-label">LOCAL SYSTEM</div>
        <div className="companion-status">
          <span className="status-dot status-dot--muted" aria-hidden="true" />
          <span><strong>Windows companion</strong><small>Not paired</small></span>
        </div>
        <div className="sidebar-version"><Activity size={14} aria-hidden="true" /><span>FIRST RELEASE · BUILD 01</span></div>
      </div>
    </aside>
  );
}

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
