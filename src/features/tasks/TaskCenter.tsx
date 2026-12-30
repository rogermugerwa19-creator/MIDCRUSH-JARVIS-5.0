"use client";

import { CircleCheck, Clock3, ListTodo, XCircle } from "lucide-react";
import { ApprovalCenter } from "../actions/ApprovalCenter";
import { useTaskContext } from "./TaskProvider";
import type { TaskStatus } from "./task-store";

const statusLabels: Record<TaskStatus, string> = {
  queued: "Queued",
  running: "Running",
  awaiting_approval: "Awaiting approval",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled"
};

export function TaskCenter() {
  const { tasks, cancelTask, storageReady } = useTaskContext();

  return (
    <div className="task-center-page">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / OPERATIONS</span>
          <h1>Tasks and approvals</h1>
          <p>Follow each action from request to completion and review any sensitive operation before it proceeds.</p>
        </div>
        <span className="workspace-badge">{tasks.length.toString().padStart(2, "0")} RECORDED</span>
      </header>

      <div className="task-center-grid">
        <section className="panel-card task-list-panel" aria-labelledby="task-history-heading">
          <div className="panel-heading">
            <div>
              <span className="panel-eyebrow">TASK HISTORY</span>
              <h2 id="task-history-heading">Recent tasks</h2>
            </div>
            <ListTodo size={18} className="panel-heading-icon" aria-hidden="true" />
          </div>

          {!storageReady ? (
            <div className="empty-state empty-state--compact">
              <Clock3 size={20} aria-hidden="true" />
              <strong>Loading local task history…</strong>
            </div>
          ) : tasks.length === 0 ? (
            <div className="empty-state empty-state--compact">
              <span className="empty-state-icon"><ListTodo size={19} aria-hidden="true" /></span>
              <strong>No tasks recorded yet</strong>
              <p>Actions started through the companion will be recorded here.</p>
            </div>
          ) : (
            <div className="task-list">
              {tasks.map((task) => (
                <article className="task-card" key={task.id}>
                  <div className="task-card__top">
                    <div>
                      <h3>{task.title}</h3>
                      <span className={`task-status task-status--${task.status}`}>
                        {task.status === "completed" ? <CircleCheck size={12} aria-hidden="true" /> : <span className="task-status__dot" aria-hidden="true" />}
                        {statusLabels[task.status]}
                      </span>
                    </div>
                    {["queued", "running", "awaiting_approval"].includes(task.status) && (
                      <button
                        type="button"
                        className="task-cancel-button"
                        onClick={() => cancelTask(task.id)}
                        aria-label={`Cancel ${task.title}`}
                      >
                        <XCircle size={15} aria-hidden="true" />
                        Cancel
                      </button>
                    )}
                  </div>
                  <ol className="task-event-list">
                    {task.events.slice(-4).map((event) => (
                      <li key={event.id}>{event.message}</li>
                    ))}
                  </ol>
                </article>
              ))}
            </div>
          )}
        </section>

        <ApprovalCenter />
      </div>
    </div>
  );
}
