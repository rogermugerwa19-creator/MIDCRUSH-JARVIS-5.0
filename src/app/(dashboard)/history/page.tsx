import { WorkspacePage } from "@/components/dashboard/WorkspacePage";

export default function HistoryPage() {
  return <WorkspacePage eyebrow="JARVIS / ACTIVITY LOG" title="History" description="Review what JARVIS has been asked to do and what actually happened." emptyTitle="No activity recorded yet" emptyDescription="Conversation and task history will appear here after the assistant services are connected." />;
}
