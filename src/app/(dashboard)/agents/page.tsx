import { AgentOverview } from "@/features/agents/AgentOverview";

export default function AgentsPage() {
  const apiKeyConfigured = Boolean(process.env.GEMINI_API_KEY?.trim());
  const textConfigured = apiKeyConfigured && Boolean(process.env.GEMINI_TEXT_MODEL?.trim());
  const liveConfigured = apiKeyConfigured && Boolean(process.env.GEMINI_LIVE_MODEL?.trim() || "gemini-live-1");

  return <AgentOverview textConfigured={textConfigured} liveConfigured={liveConfigured} />;
}
