import { WorkspacePage } from "@/components/dashboard/WorkspacePage";

export default function TasksPage() {
  return <WorkspacePage eyebrow="JARVIS / OPERATIONS" title="Tasks" description="Track active work, approvals, completed actions, and errors." emptyTitle="Nothing in the task queue" emptyDescription="When JARVIS begins a task, its progress and approval requests will be listed here." />;
}
