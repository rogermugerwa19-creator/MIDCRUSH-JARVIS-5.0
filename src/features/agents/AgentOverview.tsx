"use client";

import { Activity, AudioLines, Bot, Circle, Monitor, ShieldCheck, Workflow } from "lucide-react";
import { useTaskContext } from "@/features/tasks/TaskProvider";
import { deriveAgentStatuses, type AgentModuleStatus } from "./agent-state";

type AgentOverviewProps = Readonly<{ textConfigured: boolean; liveConfigured: boolean }>;

const ICONS = {
  "gemini-brain": Bot,
  "gemini-live": AudioLines,
  "windows-companion": Monitor,
  "task-orchestrator": Workflow
} as const;

function statusClass(status: string): string {
  return status.toLowerCase().replaceAll(" ", "-");
}

function AgentCard({ agent }: Readonly<{ agent: AgentModuleStatus }>) {
  const Icon = ICONS[agent.id];
  return (
    <article className={`agent-card agent-card--${statusClass(agent.status)}`}>
      <div className="agent-card__top">
        <span className="agent-card__icon"><Icon size={19} strokeWidth={1.7} aria-hidden="true" /></span>
        <span className={`agent-status agent-status--${statusClass(agent.status)}`}>
          <span className="status-dot" aria-hidden="true" />{agent.status}
        </span>
      </div>
      <h2>{agent.name}</h2>
      <p className="agent-card__role">{agent.role}</p>
      <p className="agent-card__detail">{agent.detail}</p>
    </article>
  );
}

function AgentGraph({ agents, activeTaskCount }: { agents: AgentModuleStatus[]; activeTaskCount: number }) {
  const byId = new Map(agents.map((agent) => [agent.id, agent]));
  const order = ["gemini-brain", "gemini-live", "task-orchestrator", "windows-companion"] as const;
  return (
    <section className="panel-card agent-graph-panel" aria-labelledby="agent-graph-title">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">SYSTEM TOPOLOGY</span><h2 id="agent-graph-title">Agent activity graph</h2></div>
        <span className="panel-indicator">LIVE STATE MAP</span>
      </div>
      <div className="agent-graph__canvas" role="img" aria-label="Agent activity graph">
        <svg className="agent-graph__links" viewBox="0 0 900 320" preserveAspectRatio="none" aria-hidden="true">
          <path d="M 235 82 C 320 82, 335 150, 430 150" />
          <path d="M 235 238 C 320 238, 335 170, 430 170" />
          <path d="M 535 160 C 635 160, 635 160, 720 160" />
          <circle cx="430" cy="160" r="5" />
          <circle cx="720" cy="160" r="5" />
        </svg>
        <div className="agent-graph__nodes">
          {order.map((id) => {
            const agent = byId.get(id);
            if (!agent) return null;
            const Icon = ICONS[id];
            return (
              <div className={`agent-graph-node agent-graph-node--${id} agent-graph-node--${statusClass(agent.status)}`} key={id}>
                <span className="agent-graph-node__icon"><Icon size={17} aria-hidden="true" /></span>
                <span className="agent-graph-node__copy"><strong>{agent.name}</strong><small>{agent.status}</small></span>
              </div>
            );
          })}
        </div>
      </div>
      <div className="agent-graph__footnote">
        {activeTaskCount > 0 ? <Activity size={14} aria-hidden="true" /> : <Circle size={14} aria-hidden="true" />}
        {activeTaskCount > 0
          ? `${activeTaskCount} ${activeTaskCount === 1 ? "task is" : "tasks are"} currently moving through the task orchestrator.`
          : "No active execution path. Start a text or Live session to see real task activity here."}
      </div>
    </section>
  );
}

export function AgentOverview({ textConfigured, liveConfigured }: AgentOverviewProps) {
  const { tasks, approvals, companionState } = useTaskContext();
  const activeTaskCount = tasks.filter((task) => task.status === "queued" || task.status === "running").length;
  const taskApprovalCount = tasks.filter((task) => task.status === "awaiting_approval").length;
  const approvalCount = approvals.filter((approval) => approval.status === "pending").length;
  const pendingApprovalCount = Math.max(taskApprovalCount, approvalCount);
  const agents = deriveAgentStatuses({ textConfigured, liveConfigured, companionState, activeTaskCount, pendingApprovalCount });
  const recentTasks = tasks.slice(0, 4);

  return (
    <div className="agent-overview">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / AGENTS</span>
          <h1>Agent control room</h1>
          <p>Monitor the Gemini brain, Live voice, local Windows bridge, and the tasks moving between them.</p>
        </div>
        <span className="workspace-badge">4 CORE MODULES</span>
      </header>
      <div className="agent-metrics">
        <div className="agent-metric"><span>Gemini services configured</span><strong>{Number(textConfigured) + Number(liveConfigured)}<small> / 2</small></strong></div>
        <div className="agent-metric"><span>Windows devices paired</span><strong>{Number(companionState === "connected")}<small> / 1</small></strong></div>
        <div className="agent-metric"><span>Active tasks</span><strong>{activeTaskCount}</strong></div>
        <div className="agent-metric"><span>Awaiting approval</span><strong>{pendingApprovalCount}</strong></div>
      </div>
      <section className="agent-module-grid" aria-label="JARVIS system modules">
        {agents.map((agent) => <AgentCard agent={agent} key={agent.id} />)}
      </section>
      <AgentGraph agents={agents} activeTaskCount={activeTaskCount} />
      <section className="panel-card agent-activity-panel" aria-labelledby="agent-activity-heading">
        <div className="panel-heading">
          <div><span className="panel-eyebrow">RECENT EXECUTION</span><h2 id="agent-activity-heading">Agent activity</h2></div>
          <Activity size={18} className="panel-heading-icon" aria-hidden="true" />
        </div>
        {recentTasks.length === 0 ? (
          <div className="empty-state empty-state--compact">
            <span className="empty-state-icon"><ShieldCheck size={19} aria-hidden="true" /></span>
            <strong>No agent activity recorded</strong>
            <p>When JARVIS receives a text or voice request, task progress and companion results will appear here.</p>
          </div>
        ) : (
          <div className="agent-activity-list">
            {recentTasks.map((task) => (
              <article className="agent-activity-row" key={task.id}>
                <span className="agent-activity-row__marker" aria-hidden="true" />
                <span className="agent-activity-row__copy">
                  <strong>{task.title}</strong>
                  <small>{task.events[task.events.length - 1]?.message ?? "Task created"}</small>
                </span>
                <span className={`task-status task-status--${task.status}`}>{task.status.replaceAll("_", " ")}</span>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
