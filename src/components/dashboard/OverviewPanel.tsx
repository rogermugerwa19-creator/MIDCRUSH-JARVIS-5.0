import { ArrowUpRight, Bot, Clock3, ListTodo, Mic2, Monitor, ShieldCheck, Sparkles } from "lucide-react";
import { JarvisOrb } from "../orb/JarvisOrb";
import { ChatPanel } from "./ChatPanel";

const modules = [
  { label: "Gemini reasoning", detail: "AI brain", status: "Configuration required", Icon: Bot },
  { label: "Gemini Live voice", detail: "Voice engine", status: "Not connected", Icon: Mic2 },
  { label: "Windows companion", detail: "Desktop bridge", status: "Not paired", Icon: Monitor }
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
      </div>
    </section>
  );
}

function TaskSummaryPanel() {
  return (
    <section className="panel-card task-panel" aria-labelledby="task-queue-heading">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">EXECUTION</span><h2 id="task-queue-heading">Task queue</h2></div>
        <ListTodo size={18} className="panel-heading-icon" aria-hidden="true" />
      </div>
      <div className="empty-state empty-state--compact">
        <span className="empty-state-icon"><ListTodo size={19} aria-hidden="true" /></span>
        <strong>No active tasks</strong>
        <p>Tasks will appear here when the Gemini control layer is connected.</p>
      </div>
    </section>
  );
}

function ActivityPanel() {
  return (
    <section className="panel-card activity-panel" aria-labelledby="recent-activity-heading">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">AUDIT TRAIL</span><h2 id="recent-activity-heading">Recent activity</h2></div>
        <Clock3 size={18} className="panel-heading-icon" aria-hidden="true" />
      </div>
      <div className="empty-state empty-state--compact">
        <span className="empty-state-icon"><Clock3 size={19} aria-hidden="true" /></span>
        <strong>Your activity log is clear</strong>
        <p>Requests, approvals, and completed actions will be recorded here.</p>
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
          <JarvisOrb state="idle" />
          <span className="orb-stage-caption">VOICE INTERFACE · STANDBY</span>
        </div>
      </section>

      <ChatPanel />

      <div className="overview-panels">
        <AgentStatusPanel />
        <TaskSummaryPanel />
        <ActivityPanel />
      </div>
      <p className="overview-footnote"><span className="footnote-line" />Actions remain disabled until the Gemini and Windows companion services are connected.</p>
    </div>
  );
}
