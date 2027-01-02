import { CheckCircle2, KeyRound, Lock, Palette, Shield, Volume2 } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api } from '../services/api';
import type { AccentTheme, JarvisSettings, ThemeMode } from '../types/jarvis';

interface AccountViewProps {
  settings: JarvisSettings;
  onUpdateSettings: (updates: Partial<JarvisSettings>) => Promise<void>;
}

const ACCENTS: Array<{ id: AccentTheme; label: string; color: string }> = [
  { id: 'magenta', label: 'Electric Magenta', color: '#ec4899' },
  { id: 'cyan', label: 'Arc Cyan', color: '#06b6d4' },
  { id: 'emerald', label: 'Emerald Pulse', color: '#10b981' },
];

export function AccountView({ settings, onUpdateSettings }: AccountViewProps) {
  const [keyStatus, setKeyStatus] = useState({
    gemini: false,
    openai: false,
    composio: false,
    browserbase: false,
    supabase: false,
    dpapi_available: false,
  });
  const [geminiKey, setGeminiKey] = useState('');
  const [openaiKey, setOpenaiKey] = useState('');
  const [composioKey, setComposioKey] = useState('');
  const [browserbaseKey, setBrowserbaseKey] = useState('');
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  useEffect(() => {
    void api.providerKeysStatus().then(setKeyStatus).catch(() => {});
  }, []);

  const handleSaveKeys = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveMsg(null);
    try {
      const res = await api.saveProviderKeys({
        gemini_api_key: geminiKey || undefined,
        openai_api_key: openaiKey || undefined,
        composio_api_key: composioKey || undefined,
        browserbase_api_key: browserbaseKey || undefined,
      });
      setKeyStatus(res.status);
      setGeminiKey('');
      setOpenaiKey('');
      setComposioKey('');
      setBrowserbaseKey('');
      setSaveMsg(res.saved.length ? `Saved securely: ${res.saved.join(', ')}` : 'No new keys entered.');
    } catch (err) {
      setSaveMsg(`Failed to save keys: ${err instanceof Error ? err.message : String(err)}`);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Account &amp; Settings</h1>
          <span className="topbar-kicker">Local-First Desktop · Windows DPAPI Protected</span>
        </div>
      </header>

      <div className="view-scroll" style={{ display: 'flex', flexDirection: 'column', gap: 18, maxWidth: 920 }}>
        {/* Appearance & Theme */}
        <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 15 }}>
            <Palette size={17} color="var(--accent)" /> Appearance &amp; Dual Theme
          </div>
          <div className="grid-2">
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>Greeting Name</div>
              <input
                className="input"
                value={settings.user_greeting_name}
                onChange={(e) => void onUpdateSettings({ user_greeting_name: e.target.value })}
              />
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>Theme Polarity</div>
              <div style={{ display: 'flex', gap: 8 }}>
                {(['hybrid', 'dark', 'light'] as ThemeMode[]).map((mode) => (
                  <button
                    key={mode}
                    className={`pill-btn ${settings.theme_mode === mode ? 'primary' : ''}`}
                    style={{ textTransform: 'capitalize' }}
                    onClick={() => void onUpdateSettings({ theme_mode: mode })}
                  >
                    {mode}
                  </button>
                ))}
              </div>
            </div>
          </div>
          <div>
            <div className="topbar-kicker" style={{ marginBottom: 6 }}>Orb &amp; Accent Palette</div>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              {ACCENTS.map((a) => (
                <button
                  key={a.id}
                  className={`pill-btn ${settings.accent === a.id ? 'primary' : ''}`}
                  onClick={() => void onUpdateSettings({ accent: a.id })}
                >
                  <span style={{ width: 11, height: 11, borderRadius: 999, background: a.color, border: '1px solid rgba(255,255,255,0.4)' }} />
                  {a.label}
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Encrypted AI Provider Keys */}
        <form className="card" onSubmit={(e) => void handleSaveKeys(e)} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 15 }}>
              <Lock size={17} color="var(--accent)" /> AI Providers &amp; Encrypted Keys
            </div>
            <span className={`chip ${keyStatus.dpapi_available ? 'green' : ''}`}>
              {keyStatus.dpapi_available ? 'OS/DPAPI Active' : 'Local Secret Store Ready'}
            </span>
          </div>
          <div className="grid-2">
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>
                Google Gemini API Key {keyStatus.gemini && <CheckCircle2 size={11} color="#10b981" style={{ marginLeft: 4 }} />}
              </div>
              <input
                type="password"
                className="input"
                placeholder={keyStatus.gemini ? 'Configured (enter to replace)' : 'AIza...'}
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
              />
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>
                OpenAI API Key {keyStatus.openai && <CheckCircle2 size={11} color="#10b981" style={{ marginLeft: 4 }} />}
              </div>
              <input
                type="password"
                className="input"
                placeholder={keyStatus.openai ? 'Configured (enter to replace)' : 'sk-...'}
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
              />
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>
                Composio Key (150+ Apps) {keyStatus.composio && <CheckCircle2 size={11} color="#10b981" style={{ marginLeft: 4 }} />}
              </div>
              <input
                type="password"
                className="input"
                placeholder={keyStatus.composio ? 'Configured (enter to replace)' : 'Optional OAuth gateway key'}
                value={composioKey}
                onChange={(e) => setComposioKey(e.target.value)}
              />
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>
                Browserbase Key (Cloud Browser) {keyStatus.browserbase && <CheckCircle2 size={11} color="#10b981" style={{ marginLeft: 4 }} />}
              </div>
              <input
                type="password"
                className="input"
                placeholder={keyStatus.browserbase ? 'Configured (enter to replace)' : 'Optional cloud browser key'}
                value={browserbaseKey}
                onChange={(e) => setBrowserbaseKey(e.target.value)}
              />
            </div>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {saveMsg || 'Keys are stored locally in ignored config/api_keys.json via memory/config_manager.py and never returned to the UI.'}
            </span>
            <button type="submit" className="pill-btn primary">
              <KeyRound size={14} /> Save Encrypted Keys
            </button>
          </div>
        </form>

        {/* Voice & AI Providers */}
        <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 15 }}>
            <Volume2 size={17} color="var(--accent)" /> Voice Engine &amp; AI Models
          </div>
          <div className="grid-2">
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>Voice Engine</div>
              <select
                className="input"
                value={settings.voice_engine}
                onChange={(e) => void onUpdateSettings({ voice_engine: e.target.value })}
              >
                <option value="gemini_live">Gemini Live (Native Audio — Default)</option>
                <option value="openai_realtime">OpenAI Realtime API</option>
                <option value="local_whisper_piper">Local Offline (Whisper + Piper TTS)</option>
                <option value="elevenlabs">ElevenLabs + Multi-LLM</option>
              </select>
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>Voice Profile</div>
              <select
                className="input"
                value={settings.voice_name}
                onChange={(e) => void onUpdateSettings({ voice_name: e.target.value })}
              >
                <option value="Kore">Kore (Clear / Neutral)</option>
                <option value="Puck">Puck (Energetic)</option>
                <option value="Charon">Charon (Deep / JARVIS)</option>
                <option value="Aoede">Aoede (Warm)</option>
                <option value="alloy">OpenAI Alloy</option>
              </select>
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              className={`pill-btn ${settings.wake_word_enabled ? 'live' : ''}`}
              onClick={() => void onUpdateSettings({ wake_word_enabled: !settings.wake_word_enabled })}
            >
              Wake Word (&quot;Hey Jarvis&quot;): {settings.wake_word_enabled ? 'ON' : 'OFF'}
            </button>
            <button
              className={`pill-btn ${settings.ask_before_publishing ? 'live' : ''}`}
              onClick={() => void onUpdateSettings({ ask_before_publishing: !settings.ask_before_publishing })}
            >
              Ask Before Publishing: {settings.ask_before_publishing ? 'ON' : 'OFF'}
            </button>
          </div>
        </section>

        {/* Security & Optional Cloud Adapters */}
        <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: 15 }}>
            <Shield size={17} color="var(--accent)" /> Security, OS Permissions &amp; Optional Cloud
          </div>
          <div className="grid-2">
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>Windows OS Control Policy</div>
              <select
                className="input"
                value={settings.os_permission_mode}
                onChange={(e) => void onUpdateSettings({ os_permission_mode: e.target.value })}
              >
                <option value="ask_per_app">Ask before first access to each app (Recommended)</option>
                <option value="ask_every_action">Confirm every desktop action</option>
                <option value="read_only">Read-only screen inspection</option>
              </select>
            </div>
            <div>
              <div className="topbar-kicker" style={{ marginBottom: 6 }}>App Sync Interval (seconds)</div>
              <input
                type="number"
                min={15}
                max={300}
                className="input"
                value={settings.poll_interval_seconds}
                onChange={(e) => void onUpdateSettings({ poll_interval_seconds: Number(e.target.value) || 30 })}
              />
            </div>
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              className={`pill-btn ${settings.composio_enabled ? 'live' : ''}`}
              onClick={() => void onUpdateSettings({ composio_enabled: !settings.composio_enabled })}
            >
              <KeyRound size={13} /> Composio / OAuth Gateway: {settings.composio_enabled ? 'ON' : 'OFF'}
            </button>
            <button
              className={`pill-btn ${settings.browserbase_enabled ? 'live' : ''}`}
              onClick={() => void onUpdateSettings({ browserbase_enabled: !settings.browserbase_enabled })}
            >
              Browserbase Cloud: {settings.browserbase_enabled ? 'ON' : 'OFF'}
            </button>
            <button
              className={`pill-btn ${settings.supabase_sync_enabled ? 'live' : ''}`}
              onClick={() => void onUpdateSettings({ supabase_sync_enabled: !settings.supabase_sync_enabled })}
            >
              Supabase Cloud Sync: {settings.supabase_sync_enabled ? 'ON' : 'OFF'}
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}
