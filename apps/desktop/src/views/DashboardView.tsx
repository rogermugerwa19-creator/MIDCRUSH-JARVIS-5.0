import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { CheckCircle2, Cpu, HardDrive, MessageSquare, PlugZap, ShieldCheck, Workflow } from 'lucide-react';
import type { MetricsSummary, PreservedCapabilities, SystemTelemetry } from '../types/jarvis';

interface DashboardViewProps {
  metrics: MetricsSummary;
  telemetry: SystemTelemetry;
  capabilities: PreservedCapabilities;
}

const SAMPLE_SERIES = [
  { day: 'Mon', actions: 14, messages: 28 },
  { day: 'Tue', actions: 21, messages: 42 },
  { day: 'Wed', actions: 18, messages: 36 },
  { day: 'Thu', actions: 29, messages: 51 },
  { day: 'Fri', actions: 34, messages: 62 },
  { day: 'Sat', actions: 12, messages: 24 },
  { day: 'Sun', actions: 22, messages: 40 },
];

export function DashboardView({ metrics, telemetry, capabilities }: DashboardViewProps) {
  const kpis = [
    { label: 'Conversations', value: metrics.conversations, icon: MessageSquare },
    { label: 'Total Messages', value: metrics.messages, icon: MessageSquare },
    { label: 'Active Workflows', value: metrics.workflows, icon: Workflow },
    { label: 'Connected Links', value: metrics.active_connections, icon: PlugZap },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Dashboard</h1>
          <span className="topbar-kicker">
            Analytics · {telemetry.os} {telemetry.os_release} · Python {telemetry.python}
          </span>
        </div>
      </header>

      <div className="view-scroll" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div className="grid-4">
          {kpis.map(({ label, value, icon: Icon }) => (
            <div key={label} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', color: 'var(--text-muted)' }}>
                <span className="topbar-kicker">{label}</span>
                <Icon size={16} color="var(--accent)" />
              </div>
              <div style={{ fontFamily: 'var(--font-display)', fontSize: 30, fontWeight: 700 }}>{value}</div>
            </div>
          ))}
        </div>

        <div className="grid-2">
          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <span className="topbar-kicker">Weekly Assistant Activity</span>
            <div style={{ width: '100%', height: 220 }}>
              <ResponsiveContainer>
                <AreaChart data={SAMPLE_SERIES}>
                  <defs>
                    <linearGradient id="accentArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#ec4899" stopOpacity={0.45} />
                      <stop offset="95%" stopColor="#ec4899" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <XAxis dataKey="day" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      background: '#11111a',
                      border: '1px solid rgba(255,255,255,0.1)',
                      borderRadius: 10,
                      color: '#fff',
                    }}
                  />
                  <Area type="monotone" dataKey="messages" stroke="#ec4899" fill="url(#accentArea)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <span className="topbar-kicker">System Telemetry</span>
            {[
              { label: 'CPU Utilization', value: `${telemetry.cpu_percent}%`, pct: telemetry.cpu_percent, icon: Cpu },
              {
                label: 'Memory',
                value: telemetry.ram_total_gb ? `${telemetry.ram_used_gb} / ${telemetry.ram_total_gb} GB` : `${telemetry.ram_percent}%`,
                pct: telemetry.ram_percent,
                icon: ShieldCheck,
              },
              { label: 'Disk Space Used', value: `${telemetry.disk_percent}%`, pct: telemetry.disk_percent, icon: HardDrive },
            ].map((m) => (
              <div key={m.label} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 7, fontWeight: 600 }}>
                    <m.icon size={15} color="var(--accent)" /> {m.label}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: 12 }}>{m.value}</span>
                </div>
                <div style={{ height: 7, borderRadius: 999, background: 'var(--bg-surface-elevated)', overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${Math.max(2, Math.min(100, m.pct))}%`,
                      height: '100%',
                      background: 'linear-gradient(90deg, var(--accent), var(--accent-bright))',
                    }}
                  />
                </div>
              </div>
            ))}
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
              <span className="chip green">{capabilities.actions_count} OS Actions Preserved</span>
              <span className="chip green">{capabilities.plugins_count} Native Plugins Preserved</span>
            </div>
          </div>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <span className="topbar-kicker">Preserved MIDCRUSH-JARVIS Engine Capabilities</span>
            <span className="chip green">Zero Removed Features</span>
          </div>
          <div className="grid-4">
            {Object.entries(capabilities.features).map(([k, ok]) => (
              <div
                key={k}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                  padding: '9px 11px',
                  borderRadius: 10,
                  background: 'var(--bg-surface-elevated)',
                  fontSize: 12,
                }}
              >
                <CheckCircle2 size={14} color={ok ? '#10b981' : '#f59e0b'} />
                <span style={{ textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
