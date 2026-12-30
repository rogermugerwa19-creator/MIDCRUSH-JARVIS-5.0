import "server-only";

import { createLiveSessionPostHandler } from "./handler";
import { createLiveSessionWithClient, type LiveInteractionsClient } from "@/lib/gemini/live-session";
import { getGeminiServerClient } from "@/lib/gemini/server-client";

export const runtime = "nodejs";

export const POST = createLiveSessionPostHandler({
  getApiKey: () => process.env.GEMINI_API_KEY,
  getModel: () => process.env.GEMINI_LIVE_MODEL?.trim() || "gemini-live-1",
  createSession: async ({ apiKey, model }) => {
    const client = getGeminiServerClient(apiKey);
    return createLiveSessionWithClient(
      client as unknown as LiveInteractionsClient,
      model
    );
  }
});
