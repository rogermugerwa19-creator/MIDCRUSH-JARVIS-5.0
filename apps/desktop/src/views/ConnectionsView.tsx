import {
  CheckCircle2,
  PlugZap,
  Plus,
  RefreshCw,
  Search,
  Server,
  Trash2,
} from 'lucide-react';
import { useState } from 'react';
import type { ConnectorApp, McpServerItem } from '../types/jarvis';

interface ConnectionsViewProps {
  apps: ConnectorApp[];
  categories: string[];
  mcpServers: McpServerItem[];
  onSync: () => Promise<void>;
  onToggleConnect: (app: ConnectorApp) => Promise<void>;
  onAddMcp: (payload: { name: string; transport: string; command_or_url: string; args?: string[] }) => Promise<void>;
  onDeleteMcp: (serverId: string) => Promise<void>;
}

function formatSync(ts: number | null): string {
  if (!ts) return 'Not connected';
  const min = Math.max(0, Math.round((Date.now() / 1000 - ts) / 60));
  if (min < 1) return 'Synced just now';
  if (min < 60) return `Synced ${min}m ago`;
  return `Synced ${Math.round(min / 60)}h ago`;
}

export function ConnectionsView({
  apps,
  categories,
  mcpServers,
  onSync,
  onToggleConnect,
  onAddMcp,
  onDeleteMcp,
}: ConnectionsViewProps) {
  const [query, setQuery] = useState('');
  const [activeCategory, setActiveCategory] = useState('All');
  const [showMcpForm, setShowMcpForm] = useState(false);
  const [mcpName, setMcpName] = useState('');
  const [mcpTransport, setMcpTransport] = useState('stdio');
  const [mcpTarget, setMcpTarget] = useState('');
  const [syncing, setSyncing] = useState(false);

  const googleApps = apps.filter((a) => a.category === 'Google Workspace');
  const googleConnected = googleApps.filter((a) => a.status === 'connected').length;

  const filtered = apps.filter((app) => {
    const matchCat = activeCategory === 'All' || app.category === activeCategory;
    const q = query.trim().toLowerCase();
    const matchQ =
      !q ||
      app.name.toLowerCase().includes(q) ||
      app.description.toLowerCase().includes(q) ||
      app.category.toLowerCase().includes(q);
    return matchCat && matchQ;
  });

  const handleSync = async () => {
    setSyncing(true);
    try {
      await onSync();
    } finally {
      setSyncing(false);
    }
  };

  const handleCreateMcp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mcpName.trim() || !mcpTarget.trim()) return;
    await onAddMcp({ name: mcpName.trim(), transport: mcpTransport, command_or_url: mcpTarget.trim() });
    setMcpName('');
    setMcpTarget('');
    setShowMcpForm(false);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Connections</h1>
          <span className="topbar-kicker">
            Apps · {apps.filter((a) => a.status === 'connected').length} connected / {apps.length} catalog apps
          </span>
        </div>
        <div className="topbar-actions">
          <button className="pill-btn" onClick={() => setShowMcpForm((v) => !v)}>
            <Server size={14} /> Add MCP Server
          </button>
          <button id="btn-connections-sync" className="pill-btn primary" onClick={() => void handleSync()} disabled={syncing}>
            <RefreshCw size={14} /> {syncing ? 'Syncing...' : 'Sync All'}
          </button>
        </div>
      </header>

      <div className="view-scroll" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        {/* Optional Add MCP Server Form */}
        {showMcpForm && (
          <form className="card" onSubmit={handleCreateMcp} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div style={{ fontWeight: 700, fontSize: 14 }}>Register Model Context Protocol (MCP) Server</div>
            <div className="grid-3">
              <input className="input" placeholder="Server name (e.g. Notion MCP)" value={mcpName} onChange={(e) => setMcpName(e.target.value)} />
              <select className="input" value={mcpTransport} onChange={(e) => setMcpTransport(e.target.value)}>
                <option value="stdio">stdio (local command)</option>
                <option value="sse">SSE / HTTP URL</option>
              </select>
              <input className="input" placeholder="npx -y @notionhq/mcp-server or URL" value={mcpTarget} onChange={(e) => setMcpTarget(e.target.value)} />
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              <button type="button" className="pill-btn" onClick={() => setShowMcpForm(false)}>Cancel</button>
              <button type="submit" className="pill-btn primary"><Plus size={14} /> Register</button>
            </div>
          </form>
        )}

        {/* Google Workspace Highlight Section matching reference video */}
        {activeCategory === 'All' && !query && googleApps.length > 0 && (
          <section>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
              <span className="topbar-kicker" style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
                Google Workspace {googleConnected}/{googleApps.length} connected
              </span>
              <span className="chip green">
                <CheckCircle2 size={12} /> Native OAuth Plugin Ready
              </span>
            </div>
            <div className="grid-5">
              {googleApps.map((app) => (
                <div key={app.id} className="card" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                    <PlugZap size={18} color="var(--accent)" />
                    <span className={`status-dot ${app.status === 'connected' ? '' : 'warn'}`} />
                  </div>
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 13.5 }}>{app.name}</div>
                    <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2 }}>{formatSync(app.last_synced_at)}</div>
                  </div>
                  <button
                    className={`pill-btn ${app.status === 'connected' ? 'live' : 'primary'}`}
                    style={{ width: '100%', justifyContent: 'center', fontSize: 11.5 }}
                    onClick={() => void onToggleConnect(app)}
                  >
                    {app.status === 'connected' ? 'Connected' : 'Connect'}
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Registered MCP Servers */}
        {mcpServers.length > 0 && (
          <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <span className="topbar-kicker">MCP Servers ({mcpServers.length})</span>
            {mcpServers.map((s) => (
              <div
                key={s.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '10px 12px',
                  borderRadius: 10,
                  background: 'var(--bg-surface-elevated)',
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{s.name}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-muted)' }}>
                    {s.transport} · {s.command_or_url}
                  </div>
                </div>
                <button className="pill-btn danger" style={{ padding: '5px 9px' }} onClick={() => void onDeleteMcp(s.id)}>
                  <Trash2 size={13} />
                </button>
              </div>
            ))}
          </section>
        )}

        {/* Search & Category Filters */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ position: 'relative', maxWidth: 420 }}>
            <Search size={15} style={{ position: 'absolute', left: 12, top: 11, color: 'var(--text-muted)' }} />
            <input
              id="input-connections-search"
              className="input"
              style={{ paddingLeft: 36 }}
              placeholder={`Search ${apps.length}+ apps (Notion, Instagram, Slack, Stripe...)`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7 }}>
            {['All', ...categories].map((cat) => (
              <button
                key={cat}
                className={`chip ${activeCategory === cat ? 'active' : ''}`}
                onClick={() => setActiveCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        {/* Full Catalog Grid */}
        <div className="grid-4">
          {filtered.map((app) => (
            <div key={app.id} className="card" style={{ padding: 15, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 8 }}>
                <div>
                  <div style={{ fontWeight: 700, fontSize: 13.5 }}>{app.name}</div>
                  <div className="topbar-kicker" style={{ fontSize: 9.5 }}>{app.category}</div>
                </div>
                <span className={`chip ${app.status === 'connected' ? 'green' : ''}`} style={{ fontSize: 10 }}>
                  <span className={`status-dot ${app.status === 'connected' ? '' : 'warn'}`} />
                  {app.status === 'connected' ? 'Live' : 'Off'}
                </span>
              </div>
              <p style={{ margin: 0, fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.4, flex: 1 }}>
                {app.description}
              </p>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)' }}>
                  {app.backend === 'native_plugin'
                    ? 'NATIVE PLUGIN'
                    : app.backend === 'native'
                      ? 'LOCAL CORE'
                      : app.backend === 'mcp_or_composio'
                        ? 'MCP / OAUTH'
                        : 'COMPOSIO / OAUTH'}
                </span>
                {app.backend !== 'native' && (
                  <button
                    className={`pill-btn ${app.status === 'connected' ? '' : 'primary'}`}
                    style={{ padding: '5px 11px', fontSize: 11 }}
                    onClick={() => void onToggleConnect(app)}
                  >
                    {app.status === 'connected' ? 'Disconnect' : 'Connect'}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
