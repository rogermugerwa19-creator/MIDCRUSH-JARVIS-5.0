"use client";
import { ListTodo } from "lucide-react";
import { useTaskContext } from "@/features/tasks/TaskProvider";

export function TaskSummaryPanel() {
  const { tasks } = useTaskContext();
  const activeTasks = tasks.filter((task) =>
    task.status === "queued" || task.status === "running" || task.status === "awaiting_approval"
  );

  return (
    <section className="panel-card task-panel" aria-labelledby="task-queue-heading">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">EXECUTION</span><h2 id="task-queue-heading">Task queue</h2></div>
        <span className="panel-indicator">{activeTasks.length.toString().padStart(2, "0")} ACTIVE</span>
      </div>
      {activeTasks.length === 0 ? (
        <div className="empty-state empty-state--compact">
          <span className="empty-state-icon"><ListTodo size={19} aria-hidden="true" /></span>
          <strong>No active tasks</strong>
          <p>Tasks started from the companion or JARVIS will appear here.</p>
        </div>
      ) : (
        <div className="task-summary-list">
          {activeTasks.slice(0, 3).map((task) => (
            <div className="task-summary-row" key={task.id}>
              <span className={`task-status-dot task-status-dot--${task.status}`} aria-hidden="true" />
              <span><strong>{task.title}</strong><small>{task.status.replaceAll("_", " ")}</small></span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
