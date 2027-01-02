import {
  Activity,
  BookOpen,
  Calendar,
  FileText,
  FolderOpen,
  Github,
  Globe,
  HardDrive,
  Instagram,
  Linkedin,
  Mail,
  MessageSquare,
  Mic,
  Monitor,
  PlugZap,
  RefreshCw,
} from 'lucide-react';
import { useState } from 'react';
import { ParticleOrb } from '../components/ParticleOrb';
import type { AccentTheme, ConnectorApp, NavTab, NetworkSnapshot, OrbState } from '../types/jarvis';

interface NetworkViewProps {
  network: NetworkSnapshot;
  orbState: OrbState;
  accent: AccentTheme;
  pulsingNodeId: string | null;
  onSync: () => void;
  onOpenActivity: () => void;
  onNavigate: (tab: NavTab) => void;
  onToggleConnect: (app: ConnectorApp) => void;
}

function nodeIcon(id: string) {
  switch (id) {
    case 'voice':
      return <Mic size={22} />;
    case 'chat':
      return <MessageSquare size={22} />;
    case 'windows_os':
      return <Monitor size={22} />;
    case 'browser':
    case 'web_search':
      return <Globe size={22} />;
    case 'files':
      return <FolderOpen size={22} />;
    case 'gmail':
      return <Mail size={22} />;
    case 'google_calendar':
      return <Calendar size={22} />;
    case 'google_drive':
      return <HardDrive size={22} />;
    case 'google_docs':
      return <FileText size={22} />;
    case 'github':
      return <Github size={22} />;
    case 'notion':
      return <BookOpen size={22} />;
    case 'instagram':
      return <Instagram size={22} />;
    case 'linkedin':
      return <Linkedin size={22} />;
    default:
      return <PlugZap size={22} />;
  }
}

export function NetworkView({
  network,
  orbState,
  accent,
  pulsingNodeId,
  onSync,
  onOpenActivity,
  onNavigate,
  onToggleConnect,
}: NetworkViewProps) {
  const [selected, setSelected] = useState<ConnectorApp | null>(null);
  const nodes = network.nodes;

  const positions = nodes.map((n, idx) => {
    const angle = (idx / Math.max(1, nodes.length)) * Math.PI * 2 - Math.PI / 2;
    const rx = idx % 2 === 0 ? 36 : 29;
    const ry = idx % 2 === 0 ? 37 : 31;
    return {
      node: n,
      x: 50 + Math.cos(angle) * rx,
      y: 50 + Math.sin(angle) * ry,
    };
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Network</h1>
          <span className="topbar-kicker">
            Neural Network / {network.active_links} of {network.total_links} links active
          </span>
        </div>
        <div className="topbar-actions">
          <button id="btn-network-sync" className="pill-btn" onClick={onSync}>
            <RefreshCw size={14} /> Sync
          </button>
          <span className="pill-btn live">
            <span className="status-dot" /> LIVE
          </span>
          <button id="btn-open-activity" className="pill-btn" onClick={onOpenActivity}>
            <Activity size={14} /> Activity
          </button>
        </div>
      </header>

      <div className="network-stage" onClick={() => setSelected(null)}>
        {/* Glowing radial spoke lines */}
        <svg className="network-svg" viewBox="0 0 100 100" preserveAspectRatio="none">
          <defs>
            {positions.map(({ node, x, y }) => (
              <linearGradient
                key={`grad-${node.id}`}
                id={`spoke-grad-${node.id}`}
                gradientUnits="userSpaceOnUse"
                x1="50"
                y1="50"
                x2={x}
                y2={y}
              >
                <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.7" />
                <stop offset="100%" stopColor="#10b981" stopOpacity="0.82" />
              </linearGradient>
            ))}
          </defs>
          {positions.map(({ node, x, y }) => {
            const isConn = node.status === 'connected';
            const isPulse = pulsingNodeId === node.id;
            return (
              <line
                key={node.id}
                x1={50}
                y1={50}
                x2={x}
                y2={y}
                stroke={isPulse ? 'var(--accent)' : isConn ? `url(#spoke-grad-${node.id})` : 'rgba(148,163,184,0.22)'}
                strokeWidth={isPulse ? 0.55 : isConn ? 0.3 : 0.16}
                strokeDasharray={isConn ? undefined : '1 1.2'}
              />
            );
          })}
        </svg>

        {/* Central Particle Orb */}
        <button
          onClick={(e) => {
            e.stopPropagation();
            onNavigate('talk');
          }}
          title="Click to start Live Voice Call"
          style={{
            position: 'absolute',
            left: '50%',
            top: '50%',
            transform: 'translate(-50%, -50%)',
            background: 'transparent',
            border: 'none',
            padding: 0,
            zIndex: 4,
          }}
        >
          <ParticleOrb size={215} state={orbState} accent={accent} showRings />
        </button>

        {/* Radial Connected App / Channel Nodes */}
        {positions.map(({ node, x, y }) => {
          const isConn = node.status === 'connected';
          const isPulse = pulsingNodeId === node.id;
          return (
            <button
              key={node.id}
              id={`net-node-${node.id}`}
              className={`network-node ${isConn ? 'connected' : ''} ${isPulse ? 'pulsing' : ''}`}
              style={{ left: `${x}%`, top: `${y}%`, zIndex: 5 }}
              onClick={(e) => {
                e.stopPropagation();
                setSelected(node);
              }}
            >
              <div className="network-node-circle">
                {nodeIcon(node.id)}
                {node.item_count > 0 && <span className="network-node-badge">{node.item_count}</span>}
              </div>
              <span className="network-node-label">{node.name}</span>
            </button>
          );
        })}

        {/* Selected Node Quick Inspector */}
        {selected && (
          <div
            className="card"
            onClick={(e) => e.stopPropagation()}
            style={{
              position: 'absolute',
              bottom: 22,
              left: 22,
              width: 320,
              zIndex: 10,
              display: 'flex',
              flexDirection: 'column',
              gap: 10,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 9 }}>
                {nodeIcon(selected.id)}
                <div>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>{selected.name}</div>
                  <div className="topbar-kicker">{selected.category}</div>
                </div>
              </div>
              <span className={`chip ${selected.status === 'connected' ? 'green' : ''}`}>
                <span className={`status-dot ${selected.status === 'connected' ? '' : 'warn'}`} />
                {selected.status}
              </span>
            </div>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--text-secondary)', lineHeight: 1.45 }}>
              {selected.description}
            </p>
            <div style={{ display: 'flex', gap: 8 }}>
              {selected.backend !== 'native' && (
                <button className="pill-btn primary" style={{ flex: 1, justifyContent: 'center' }} onClick={() => onToggleConnect(selected)}>
                  {selected.status === 'connected' ? 'Disconnect' : 'Connect'}
                </button>
              )}
              <button className="pill-btn" style={{ flex: 1, justifyContent: 'center' }} onClick={() => onNavigate('connections')}>
                Manage Apps
              </button>
            </div>
          </div>
        )}

        {/* Bottom-right catalog summary badge */}
        <div
          style={{
            position: 'absolute',
            bottom: 22,
            right: 22,
            padding: '10px 14px',
            borderRadius: 14,
            background: 'var(--node-bg)',
            border: '1px solid var(--border-subtle)',
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            fontSize: 12,
            zIndex: 6,
          }}
        >
          <span>
            <strong>{network.total_connected_apps}</strong> connected
          </span>
          <span style={{ opacity: 0.3 }}>|</span>
          <span>
            <strong>{network.total_catalog_apps}+</strong> catalog apps
          </span>
          <button className="pill-btn" style={{ padding: '4px 10px', fontSize: 11 }} onClick={() => onNavigate('connections')}>
            Explore
          </button>
        </div>
      </div>
    </div>
  );
}
