import {
  Activity,
  Bot,
  FolderOpen,
  GitBranch,
  LayoutDashboard,
  Mic,
  Moon,
  Network,
  PlugZap,
  Plus,
  Settings,
  Sun,
} from 'lucide-react';
import type { AccentTheme, NavTab, OrbState, ThemeMode } from '../types/jarvis';
import { ParticleOrb } from './ParticleOrb';

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  onNewConversation: () => void;
  onOpenOverview: () => void;
  orbState: OrbState;
  accent: AccentTheme;
  themeMode: ThemeMode;
  onCycleTheme: () => void;
  engineOnline: boolean;
  activeLinks: number;
  totalLinks: number;
  pendingApprovals: number;
}

const NAV_ITEMS: Array<{ id: NavTab; label: string; icon: typeof Network }> = [
  { id: 'network', label: 'Network', icon: Network },
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'talk', label: 'Talk', icon: Mic },
  { id: 'workflows', label: 'Workflows', icon: GitBranch },
  { id: 'files', label: 'Files', icon: FolderOpen },
  { id: 'connections', label: 'Connections', icon: PlugZap },
  { id: 'assistant', label: 'Assistant', icon: Bot },
  { id: 'account', label: 'Account', icon: Settings },
];

export function Sidebar({
  activeTab,
  onSelectTab,
  onNewConversation,
  onOpenOverview,
  orbState,
  accent,
  themeMode,
  onCycleTheme,
  engineOnline,
  activeLinks,
  totalLinks,
  pendingApprovals,
}: SidebarProps) {
  return (
    <aside className="sidebar" aria-label="Main navigation">
      <div className="sidebar-brand" onClick={onOpenOverview} title="Open Overview">
        <ParticleOrb size={34} state={orbState} accent={accent} showRings={false} />
        <div className="brand-name">
          <span>Jarvis</span>
          <span className="brand-version">5.0</span>
        </div>
      </div>

      <button id="btn-new-conversation" className="btn-new-conv" onClick={onNewConversation}>
        <Plus size={16} strokeWidth={2.6} />
        <span>New Conversation</span>
      </button>

      <nav className="nav-list">
        {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            id={`nav-${id}`}
            className={`nav-item ${activeTab === id ? 'active' : ''}`}
            onClick={() => onSelectTab(id)}
          >
            <div className="nav-item-left">
              <Icon size={16} />
              <span>{label}</span>
            </div>
            {id === 'network' && (
              <span className="nav-badge">
                {activeLinks}/{totalLinks}
              </span>
            )}
            {id === 'workflows' && pendingApprovals > 0 && (
              <span className="nav-badge" style={{ color: '#f59e0b' }}>
                {pendingApprovals}
              </span>
            )}
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <button className="pill-btn" style={{ width: '100%', justifyContent: 'space-between' }} onClick={onCycleTheme}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7 }}>
            {themeMode === 'light' ? <Sun size={14} /> : themeMode === 'dark' ? <Moon size={14} /> : <Activity size={14} />}
            Theme
          </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, textTransform: 'uppercase', opacity: 0.8 }}>
            {themeMode}
          </span>
        </button>

        <div className="engine-status-pill" title={engineOnline ? 'Local Python engine connected' : 'UI standalone preview mode'}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7 }}>
            <span className={`status-dot ${engineOnline ? '' : 'warn'}`} />
            <span>{engineOnline ? 'Engine Live' : 'Offline Mode'}</span>
          </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10 }}>WIN/OS</span>
        </div>
      </div>
    </aside>
  );
}
