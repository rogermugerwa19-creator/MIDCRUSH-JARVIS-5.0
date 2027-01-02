import { Camera, LayoutPanelLeft, Minimize2, Monitor, Send, Sparkles } from 'lucide-react';
import { useState } from 'react';
import type { AgentInfo, ConversationItem, MessageItem } from '../types/jarvis';

interface AssistantViewProps {
  conversations: ConversationItem[];
  activeConversationId: string;
  messages: MessageItem[];
  agents: AgentInfo[];
  selectedAgentId: string;
  onSelectConversation: (id: string) => void;
  onSelectAgent: (id: string) => void;
  onSendMessage: (content: string) => Promise<void>;
  onOsAction: (action: string, target?: string) => Promise<void>;
}

const OS_SHORTCUTS = [
  { label: 'List Windows', action: 'list_windows', icon: Monitor },
  { label: 'Minimize Active', action: 'minimize_window', icon: Minimize2 },
  { label: 'Snap Left', action: 'snap_left', icon: LayoutPanelLeft },
  { label: 'Capture Screen', action: 'screenshot', icon: Camera },
];

export function AssistantView({
  conversations,
  activeConversationId,
  messages,
  agents,
  selectedAgentId,
  onSelectConversation,
  onSelectAgent,
  onSendMessage,
  onOsAction,
}: AssistantViewProps) {
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim() || sending) return;
    const text = draft.trim();
    setDraft('');
    setSending(true);
    try {
      await onSendMessage(text);
    } finally {
      setSending(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Assistant</h1>
          <span className="topbar-kicker">Multi-Agent Chat &amp; Windows OS Control</span>
        </div>
        <div className="topbar-actions" style={{ flexWrap: 'wrap' }}>
          {OS_SHORTCUTS.map(({ label, action, icon: Icon }) => (
            <button key={action} className="pill-btn" onClick={() => void onOsAction(action)}>
              <Icon size={13} color="var(--accent)" /> {label}
            </button>
          ))}
        </div>
      </header>

      <div style={{ display: 'flex', flex: 1, minHeight: 0, overflow: 'hidden' }}>
        {/* Conversation list */}
        <aside
          style={{
            width: 240,
            minWidth: 240,
            borderRight: '1px solid var(--border-subtle)',
            background: 'var(--bg-sidebar)',
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            overflowY: 'auto',
          }}
        >
          <span className="topbar-kicker" style={{ padding: '4px 6px' }}>
            Conversations ({conversations.length})
          </span>
          {conversations.map((c) => (
            <button
              key={c.id}
              onClick={() => onSelectConversation(c.id)}
              style={{
                padding: '9px 10px',
                borderRadius: 10,
                border: `1px solid ${c.id === activeConversationId ? 'var(--accent)' : 'transparent'}`,
                background: c.id === activeConversationId ? 'var(--accent-soft)' : 'transparent',
                textAlign: 'left',
                fontSize: 12.5,
              }}
            >
              <div style={{ fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                {c.title}
              </div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: 'var(--text-muted)' }}>
                {c.message_count} msgs
              </div>
            </button>
          ))}
        </aside>

        {/* Message stream */}
        <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
          <div style={{ padding: '10px 20px', display: 'flex', gap: 7, flexWrap: 'wrap', borderBottom: '1px solid var(--border-subtle)' }}>
            {agents.map((a) => (
              <button
                key={a.id}
                className={`chip ${selectedAgentId === a.id ? 'active' : ''}`}
                onClick={() => onSelectAgent(a.id)}
              >
                <Sparkles size={11} /> {a.title}
              </button>
            ))}
          </div>

          <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 14 }}>
            {messages.map((m) => (
              <div
                key={m.id}
                style={{
                  alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '76%',
                  padding: '12px 16px',
                  borderRadius: 16,
                  background: m.role === 'user' ? 'linear-gradient(135deg, var(--accent), var(--accent-deep))' : 'var(--bg-surface)',
                  color: m.role === 'user' ? '#ffffff' : 'var(--text-primary)',
                  border: m.role === 'user' ? 'none' : '1px solid var(--border-subtle)',
                  fontSize: 13.5,
                  lineHeight: 1.55,
                  whiteSpace: 'pre-wrap',
                }}
              >
                <div>{m.content}</div>
                {m.tool_calls && m.tool_calls.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
                    {m.tool_calls.map((tc, i) => (
                      <span key={i} className="chip green" style={{ fontSize: 10 }}>
                        {tc.tool} · {tc.status}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form
            onSubmit={handleSubmit}
            style={{
              padding: '14px 20px',
              borderTop: '1px solid var(--border-subtle)',
              background: 'var(--bg-sidebar)',
              display: 'flex',
              gap: 10,
            }}
          >
            <input
              id="input-assistant-chat"
              className="input"
              placeholder={`Message ${agents.find((a) => a.id === selectedAgentId)?.title || 'Assistant'}...`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
            />
            <button id="btn-assistant-send" type="submit" className="pill-btn primary" disabled={sending}>
              <Send size={14} /> {sending ? 'Thinking...' : 'Send'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
