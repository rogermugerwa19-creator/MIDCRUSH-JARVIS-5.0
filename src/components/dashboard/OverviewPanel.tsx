import { ArrowUpRight, Bot, Mic2, ShieldCheck, Sparkles } from "lucide-react";
import { VoiceControls } from "./VoiceControls";
import { ChatPanel } from "./ChatPanel";
import { TaskSummaryPanel } from "./TaskSummaryPanel";
import { ActivityPanel } from "./ActivityPanel";
import { ApprovalCenter } from "@/features/actions/ApprovalCenter";
import { CompanionStatusRow } from "@/features/companion/CompanionStatusRow";

const modules = [
  { label: "Gemini reasoning", detail: "AI brain", status: "Configuration required", Icon: Bot },
  { label: "Gemini Live voice", detail: "Voice engine", status: "Not connected", Icon: Mic2 },
];

function AgentStatusPanel() {
  return (
    <section className="panel-card agent-panel" aria-labelledby="agent-status-heading">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">SYSTEM MODULES</span><h2 id="agent-status-heading">Agent status</h2></div>
        <span className="panel-indicator">03 MODULES</span>
      </div>
      <div className="module-list">
        {modules.map(({ label, detail, status, Icon }) => (
          <div className="module-row" key={label}>
            <span className="module-icon"><Icon size={17} strokeWidth={1.8} aria-hidden="true" /></span>
            <span className="module-copy"><strong>{label}</strong><small>{detail}</small></span>
            <span className="module-state">{status}</span>
          </div>
        ))}
        <CompanionStatusRow />
      </div>
    </section>
  );
}

export function OverviewPanel() {
  return (
    <div className="overview-page">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / OVERVIEW</span>
          <h1>Your command center</h1>
          <p>One place to talk to your assistant, supervise work, and control connected tools.</p>
        </div>
        <div className="system-ready-pill"><span className="status-dot status-dot--warning" aria-hidden="true" />Core setup in progress</div>
      </header>

      <section className="overview-hero" aria-label="JARVIS assistant status">
        <div className="hero-copy">
          <span className="hero-label"><Sparkles size={14} aria-hidden="true" /> YOUR AI ASSISTANT</span>
          <h2>Intelligence at your command.</h2>
          <p>Gemini will power JARVIS reasoning and real-time voice. The control room is in place; the assistant connections are the next step.</p>
          <div className="hero-meta">
            <span><span className="status-dot status-dot--warning" aria-hidden="true" /> GEMINI NOT CONNECTED</span>
            <span><ArrowUpRight size={13} aria-hidden="true" /> FIRST RELEASE</span>
            <span><ShieldCheck size={13} aria-hidden="true" /> APPROVAL-FIRST</span>
          </div>
        </div>
        <div className="orb-stage">
          <VoiceControls />
          <span className="orb-stage-caption">REAL-TIME VOICE · GEMINI LIVE</span>
        </div>
      </section>

      <ChatPanel />
      <ApprovalCenter />

      <div className="overview-panels">
        <AgentStatusPanel />
        <TaskSummaryPanel />
        <ActivityPanel />
      </div>
      <p className="overview-footnote"><span className="footnote-line" />Only registered local app actions are available in this first release; other actions remain blocked.</p>
    </div>
  );
}
