import { WorkspacePage } from "@/components/dashboard/WorkspacePage";

export default function SettingsPage() {
  return <WorkspacePage eyebrow="JARVIS / PREFERENCES" title="Settings" description="Configure the assistant, voice experience, and local Windows companion." emptyTitle="Core setup is not connected yet" emptyDescription="Gemini API configuration and secure Windows companion pairing will be added in the next implementation steps. The light-theme switch is already available in the top bar." />;
}
