import { Check, ShieldAlert, X } from 'lucide-react';
import type { ApprovalItem } from '../types/jarvis';

interface ApprovalBannerProps {
  approvals: ApprovalItem[];
  onResolve: (id: string, approved: boolean) => void;
}

export function ApprovalBanner({ approvals, onResolve }: ApprovalBannerProps) {
  if (!approvals.length) return null;
  const item = approvals[0];

  return (
    <div className="approval-banner" role="alert">
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
        <ShieldAlert size={18} color="#f59e0b" style={{ flexShrink: 0 }} />
        <div style={{ minWidth: 0 }}>
          <div style={{ fontWeight: 700, fontSize: 13 }}>
            {item.title}
            {approvals.length > 1 ? ` (+${approvals.length - 1} more)` : ''}
          </div>
          <div style={{ fontSize: 12, opacity: 0.85 }}>{item.summary}</div>
        </div>
      </div>
      <div style={{ display: 'flex', gap: 8, flexShrink: 0 }}>
        <button id="btn-approve-action" className="pill-btn live" onClick={() => onResolve(item.id, true)}>
          <Check size={14} /> Confirm
        </button>
        <button id="btn-deny-action" className="pill-btn danger" onClick={() => onResolve(item.id, false)}>
          <X size={14} /> Deny
        </button>
      </div>
    </div>
  );
}
