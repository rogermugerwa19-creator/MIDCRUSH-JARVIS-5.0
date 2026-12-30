"use client";

import { Clock3 } from "lucide-react";
import { useTaskContext } from "@/features/tasks/TaskProvider";

export function ActivityPanel() {
  const { tasks } = useTaskContext();
  const recentEvents = tasks
    .flatMap((task) => task.events.map((event) => ({ ...event, taskTitle: task.title })))
    .sort((left, right) => right.createdAt - left.createdAt)
    .slice(0, 4);

  return (
    <section className="panel-card activity-panel" aria-labelledby="recent-activity-heading">
      <div className="panel-heading">
        <div><span className="panel-eyebrow">AUDIT TRAIL</span><h2 id="recent-activity-heading">Recent activity</h2></div>
        <Clock3 size={18} className="panel-heading-icon" aria-hidden="true" />
      </div>
      {recentEvents.length === 0 ? (
        <div className="empty-state empty-state--compact">
          <span className="empty-state-icon"><Clock3 size={19} aria-hidden="true" /></span>
          <strong>Your activity log is clear</strong>
          <p>Requests, approvals, and completed actions will be recorded here.</p>
        </div>
      ) : (
        <div className="activity-list">
          {recentEvents.map((event) => (
            <div className="activity-row" key={event.id}>
              <span className="activity-row__dot" aria-hidden="true" />
              <span><strong>{event.taskTitle}</strong><small>{event.message}</small></span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
