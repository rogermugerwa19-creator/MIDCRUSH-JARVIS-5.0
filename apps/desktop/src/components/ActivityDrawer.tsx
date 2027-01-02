import { AnimatePresence, motion } from 'framer-motion';
import { Activity, X } from 'lucide-react';
import type { ActivityItem } from '../types/jarvis';

interface ActivityDrawerProps {
  open: boolean;
  onClose: () => void;
  items: ActivityItem[];
}

function formatAge(ts: number): string {
  const sec = Math.max(0, Math.round(Date.now() / 1000 - ts));
  if (sec < 60) return `${sec}s ago`;
  if (sec < 3600) return `${Math.round(sec / 60)}m ago`;
  return `${Math.round(sec / 3600)}h ago`;
}

export function ActivityDrawer({ open, onClose, items }: ActivityDrawerProps) {
  return (
    <AnimatePresence>
      {open && (
        <motion.aside
          className="activity-drawer"
          initial={{ x: '100%' }}
          animate={{ x: 0 }}
          exit={{ x: '100%' }}
          transition={{ type: 'spring', stiffness: 320, damping: 32 }}
        >
          <div className="topbar" style={{ padding: '0 18px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <Activity size={17} color="var(--accent)" />
              <span style={{ fontWeight: 700, fontSize: 15 }}>Live Activity</span>
            </div>
            <button className="pill-btn" style={{ padding: '6px 8px' }} onClick={onClose} aria-label="Close activity">
              <X size={14} />
            </button>
          </div>
          <div style={{ flex: 1, overflowY: 'auto', padding: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
            {items.length === 0 ? (
              <div style={{ color: 'var(--text-muted)', fontSize: 13, padding: 16, textAlign: 'center' }}>
                No verified actions recorded yet.
              </div>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  style={{
                    padding: '11px 12px',
                    borderRadius: 12,
                    border: '1px solid var(--border-subtle)',
                    background: 'var(--bg-surface)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                    <span style={{ fontSize: 12.5, fontWeight: 600 }}>{item.title}</span>
                    <span className="topbar-kicker">{formatAge(item.created_at)}</span>
                  </div>
                  {item.detail && <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>{item.detail}</div>}
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 2 }}>
                    <span
                      className={`status-dot ${
                        item.status === 'ok' ? '' : item.status === 'running' ? 'working' : 'warn'
                      }`}
                    />
                    <span style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)', textTransform: 'uppercase' }}>
                      {item.category} · {item.source}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}
