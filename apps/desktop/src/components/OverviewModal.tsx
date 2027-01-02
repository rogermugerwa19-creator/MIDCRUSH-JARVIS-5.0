import { motion, AnimatePresence } from 'framer-motion';
import { Image, Minus, PenLine, Search, Send, Sparkles, X } from 'lucide-react';
import type { AccentTheme, AgentInfo, NavTab, OrbState } from '../types/jarvis';
import { ParticleOrb } from './ParticleOrb';

interface OverviewModalProps {
  open: boolean;
  onClose: () => void;
  greetingName: string;
  agents: AgentInfo[];
  orbState: OrbState;
  accent: AccentTheme;
  onLaunchAgent: (agentId: string, tab: NavTab) => void;
}

function agentIcon(name: string) {
  switch (name) {
    case 'image':
      return <Image size={18} />;
    case 'pen':
      return <PenLine size={18} />;
    case 'search':
      return <Search size={18} />;
    case 'send':
      return <Send size={18} />;
    default:
      return <Sparkles size={18} />;
  }
}

export function OverviewModal({
  open,
  onClose,
  greetingName,
  agents,
  orbState,
  accent,
  onLaunchAgent,
}: OverviewModalProps) {
  const hour = new Date().getHours();
  const timeGreeting = hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
  const readyCount = agents.filter((a) => a.status === 'ready').length;

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="overview-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
        >
          <motion.div
            className="overview-card"
            initial={{ opacity: 0, scale: 0.94, y: 16 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            transition={{ type: 'spring', stiffness: 320, damping: 28 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="overview-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <ParticleOrb size={28} state={orbState} accent={accent} showRings={false} />
                <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 15 }}>Jarvis</span>
                <span className="overview-pill">Overview</span>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <button className="pill-btn" onClick={onClose} aria-label="Minimise overview">
                  <Minus size={14} /> Minimise
                </button>
                <button
                  className="pill-btn"
                  style={{ padding: '7px 9px' }}
                  onClick={onClose}
                  aria-label="Close overview"
                >
                  <X size={14} />
                </button>
              </div>
            </div>

            <div className="overview-orb-wrap">
              <ParticleOrb size={196} state={orbState} accent={accent} showRings />
              <h1 className="overview-greeting">
                {timeGreeting}, {greetingName}.
              </h1>
              <p className="overview-sub">
                Jarvis and {agents.length} agents are standing by · {readyCount} ready for voice, workflows, and Windows control.
              </p>
            </div>

            <div className="grid-5">
              {agents.slice(0, 5).map((agent) => {
                const statusColor =
                  agent.status === 'ready' ? '#10b981' : agent.status === 'working' ? 'var(--accent-bright)' : '#f59e0b';
                return (
                  <button
                    key={agent.id}
                    id={`overview-agent-${agent.id}`}
                    className="agent-card"
                    onClick={() => onLaunchAgent(agent.id, agent.id === 'publisher' ? 'workflows' : 'assistant')}
                  >
                    <div className="agent-card-icon">{agentIcon(agent.icon)}</div>
                    <div className="agent-card-title">{agent.title}</div>
                    <div style={{ fontSize: 11.5, color: '#94a3b8', lineHeight: 1.35, minHeight: 32 }}>
                      {agent.role}
                    </div>
                    <div className="agent-card-status" style={{ color: statusColor }}>
                      <span
                        className={`status-dot ${
                          agent.status === 'ready' ? '' : agent.status === 'working' ? 'working' : 'warn'
                        }`}
                      />
                      <span style={{ textTransform: 'capitalize' }}>
                        {agent.status === 'waiting' ? 'Needs approval' : agent.status}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
