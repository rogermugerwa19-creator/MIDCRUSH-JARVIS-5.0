import { ConnectionsHub } from "@/features/connections/ConnectionsHub";

export default function ConnectionsPage() {
  const apiKeyConfigured = Boolean(process.env.GEMINI_API_KEY?.trim());
  const geminiTextConfigured = apiKeyConfigured && Boolean(process.env.GEMINI_TEXT_MODEL?.trim());
  const geminiLiveConfigured = apiKeyConfigured && Boolean(process.env.GEMINI_LIVE_MODEL?.trim() || "gemini-live-1");

  return (
    <ConnectionsHub
      geminiTextConfigured={geminiTextConfigured}
      geminiLiveConfigured={geminiLiveConfigured}
    />
  );
}
