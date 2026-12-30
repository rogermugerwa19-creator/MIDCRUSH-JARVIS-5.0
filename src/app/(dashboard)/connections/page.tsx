import { WorkspacePage } from "@/components/dashboard/WorkspacePage";

export default function ConnectionsPage() {
  return <WorkspacePage eyebrow="JARVIS / INTEGRATIONS" title="Connections" description="Manage the services JARVIS is allowed to work with." emptyTitle="No services connected" emptyDescription="A service will appear here only after its real integration and authorization are configured." />;
}
