import { WorkspacePage } from "@/components/dashboard/WorkspacePage";

export default function AgentsPage() {
  return <WorkspacePage eyebrow="JARVIS / ORCHESTRATION" title="Agents" description="Task-focused capabilities will run on the same Gemini brain." emptyTitle="No agents running" emptyDescription="Agent activity will appear here after the Gemini reasoning layer is connected." />;
}
