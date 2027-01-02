import { Mic, MicOff, Phone, PhoneOff, Send, Volume2 } from 'lucide-react';
import { useState } from 'react';
import { ParticleOrb } from '../components/ParticleOrb';
import type { AccentTheme, OrbState } from '../types/jarvis';
import type { VoiceTranscriptEntry } from '../hooks/useVoiceSession';

interface TalkViewProps {
  active: boolean;
  muted: boolean;
  orbState: OrbState;
  audioLevel: number;
  accent: AccentTheme;
  voiceModel: string;
  transcript: VoiceTranscriptEntry[];
  error: string | null;
  onStart: () => void;
  onStop: () => void;
  onToggleMute: () => void;
  onSendUtterance: (text: string) => void;
}

const QUICK_PROMPTS = [
  'What can you control on my PC?',
  'Check my unread Gmail and draft a summary',
  'Open Google Calendar and review tomorrow',
  'Prepare an Instagram post from my latest file',
];

export function TalkView({
  active,
  muted,
  orbState,
  audioLevel,
  accent,
  voiceModel,
  transcript,
  error,
  onStart,
  onStop,
  onToggleMute,
  onSendUtterance,
}: TalkViewProps) {
  const [typed, setTyped] = useState('');

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typed.trim()) return;
    onSendUtterance(typed.trim());
    setTyped('');
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Talk</h1>
          <span className="topbar-kicker">
            Live Voice Call · {voiceModel}
          </span>
        </div>
        <div className="topbar-actions">
          <span className={`pill-btn ${active ? 'live' : ''}`}>
            <span className={`status-dot ${active ? '' : 'warn'}`} />
            {active ? orbState.toUpperCase() : 'STANDBY'}
          </span>
        </div>
      </header>

      <div
        className="view-scroll"
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 18,
          background: 'radial-gradient(circle at 50% 35%, rgba(var(--accent-rgb), 0.14), transparent 55%)',
        }}
      >
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 10 }}>
          <ParticleOrb size={250} state={orbState} audioLevel={audioLevel} accent={accent} showRings />

          {/* Audio-reactive waveform bars */}
          <div className="waveform-bars" aria-hidden="true">
            {Array.from({ length: 18 }).map((_, i) => {
              const wave = Math.abs(Math.sin((i + 1) * 0.55 + Date.now() * 0.002));
              const h = active
                ? Math.max(8, Math.round(10 + wave * (14 + audioLevel * 38)))
                : Math.max(6, Math.round(6 + wave * 6));
              return <span key={i} className="waveform-bar" style={{ height: h }} />;
            })}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            {!active ? (
              <button id="btn-start-call" className="pill-btn primary" style={{ padding: '12px 26px', fontSize: 14 }} onClick={onStart}>
                <Phone size={17} /> Start Live Call
              </button>
            ) : (
              <>
                <button className={`pill-btn ${muted ? 'danger' : ''}`} style={{ padding: '12px 18px' }} onClick={onToggleMute}>
                  {muted ? <MicOff size={17} /> : <Mic size={17} />} {muted ? 'Muted' : 'Mic On'}
                </button>
                <button id="btn-end-call" className="pill-btn danger" style={{ padding: '12px 22px' }} onClick={onStop}>
                  <PhoneOff size={17} /> End Call
                </button>
              </>
            )}
          </div>

          {error && (
            <div style={{ fontSize: 12, color: '#f59e0b', marginTop: 4 }}>{error}</div>
          )}
        </div>

        {/* Quick voice command pills */}
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 8, maxWidth: 760 }}>
          {QUICK_PROMPTS.map((q) => (
            <button key={q} className="pill-btn" onClick={() => onSendUtterance(q)}>
              <Volume2 size={13} color="var(--accent)" /> {q}
            </button>
          ))}
        </div>

        {/* Transcript & simulated voice input */}
        <div className="card" style={{ width: 'min(760px, 100%)', display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div style={{ maxHeight: 190, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 8 }}>
            {transcript.length === 0 ? (
              <div style={{ fontSize: 13, color: 'var(--text-muted)', textAlign: 'center', padding: 10 }}>
                Start a live voice call or speak/send a command below to test the voice pipeline.
              </div>
            ) : (
              transcript.map((entry) => (
                <div
                  key={entry.id}
                  style={{
                    alignSelf: entry.role === 'user' ? 'flex-end' : 'flex-start',
                    maxWidth: '82%',
                    padding: '9px 13px',
                    borderRadius: 12,
                    background: entry.role === 'user' ? 'var(--accent-soft)' : 'var(--bg-surface-elevated)',
                    fontSize: 13,
                    lineHeight: 1.45,
                  }}
                >
                  {entry.text}
                </div>
              ))
            )}
          </div>

          <form onSubmit={submit} style={{ display: 'flex', gap: 8 }}>
            <input
              className="input"
              placeholder="Or type a spoken command..."
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
            />
            <button type="submit" className="pill-btn primary">
              <Send size={14} /> Send
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
