type GeminiRuntimeEnvironment = Readonly<{
  GEMINI_API_KEY?: string;
  GEMINI_TEXT_MODEL?: string;
  GEMINI_LIVE_MODEL?: string;
}>;

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store"
    }
  });
}

export function createRuntimeStatusHandler(
  getEnvironment: () => GeminiRuntimeEnvironment
) {
  return async function handleRuntimeStatus(): Promise<Response> {
    const environment = getEnvironment();
    const apiKeyConfigured = Boolean(environment.GEMINI_API_KEY?.trim());
    const textConfigured = apiKeyConfigured && Boolean(environment.GEMINI_TEXT_MODEL?.trim());
    const liveConfigured = apiKeyConfigured && Boolean(
      environment.GEMINI_LIVE_MODEL?.trim() || "gemini-live-1"
    );

    return jsonResponse({
      geminiTextConfigured: textConfigured,
      geminiLiveConfigured: liveConfigured
    });
  };
}
