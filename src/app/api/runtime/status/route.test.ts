import { describe, expect, it } from "vitest";
import { createRuntimeStatusHandler } from "./handler";

describe("GET /api/runtime/status", () => {
  it("reports Gemini setup as missing without returning secret values", async () => {
    const handler = createRuntimeStatusHandler(() => ({
      GEMINI_API_KEY: undefined,
      GEMINI_TEXT_MODEL: undefined,
      GEMINI_LIVE_MODEL: undefined
    }));
    const response = await handler();
    const body = await response.json();

    expect(response.status).toBe(200);
    expect(body).toEqual({
      geminiTextConfigured: false,
      geminiLiveConfigured: false
    });
    expect(JSON.stringify(body)).not.toContain("GEMINI_API_KEY");
  });

  it("returns configuration booleans only when the required Gemini settings exist", async () => {
    const handler = createRuntimeStatusHandler(() => ({
      GEMINI_API_KEY: "server-secret-value",
      GEMINI_TEXT_MODEL: "gemini-text-model",
      GEMINI_LIVE_MODEL: "gemini-live-1"
    }));
    const response = await handler();
    const body = await response.json();

    expect(body).toEqual({
      geminiTextConfigured: true,
      geminiLiveConfigured: true
    });
    expect(JSON.stringify(body)).not.toContain("server-secret-value");
    expect(JSON.stringify(body)).not.toContain("gemini-text-model");
  });

  it("keeps Live setup false when only the text model is configured without an API key", async () => {
    const handler = createRuntimeStatusHandler(() => ({
      GEMINI_API_KEY: "",
      GEMINI_TEXT_MODEL: "gemini-text-model",
      GEMINI_LIVE_MODEL: "gemini-live-1"
    }));
    const response = await handler();

    expect(await response.json()).toEqual({
      geminiTextConfigured: false,
      geminiLiveConfigured: false
    });
  });
});
