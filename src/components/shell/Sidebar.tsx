"use client";

import {
  Bot, History, LayoutDashboard, ListTodo, PlugZap, Settings2, Workflow
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CompanionStatusRow } from "@/features/companion/CompanionStatusRow";

const destinations = [
  { href: "/", label: "Overview", Icon: LayoutDashboard },
  { href: "/agents", label: "Agents", Icon: Bot },
  { href: "/workflows", label: "Workflows", Icon: Workflow },
  { href: "/connections", label: "Connections", Icon: PlugZap },
  { href: "/tasks", label: "Tasks", Icon: ListTodo },
  { href: "/history", label: "History", Icon: History },
  { href: "/settings", label: "Settings", Icon: Settings2 }
];

function isDestinationActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname() ?? "/";

  return (
    <aside className="sidebar">
      <Link className="brand" href="/" aria-label="MIDCRUSH JARVIS home">
        <span className="brand-mark" aria-hidden="true">M</span>
        <span className="brand-copy"><strong>MIDCRUSH</strong><small>JARVIS <span>5.0</span></small></span>
      </Link>
      <details className="sidebar-navigation" open>
        <summary>Workspace navigation</summary>
        <div className="sidebar-section-label">WORKSPACE</div>
        <nav aria-label="Primary navigation">
          <ul className="navigation-list">
            {destinations.map(({ href, label, Icon }) => {
              const active = isDestinationActive(pathname, href);
              return (
                <li key={href}>
                  <Link
                    className={`navigation-link${active ? " navigation-link--active" : ""}`}
                    href={href}
                    aria-current={active ? "page" : undefined}
                  >
                    <Icon size={18} strokeWidth={1.8} aria-hidden="true" />
                    <span>{label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </details>
      <div className="sidebar-bottom">
        <div className="sidebar-section-label">LOCAL SYSTEM</div>
        <CompanionStatusRow />
        <div className="sidebar-version"><span>FIRST RELEASE · BUILD 01</span></div>
      </div>
    </aside>
  );
}
