import { describe, expect, it } from "vitest";
import { createLiveSessionPostHandler } from "./handler";

function request(body: unknown = {}): Request {
  return new Request("http://localhost/api/live/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
}

describe("POST /api/live/session", () => {
  it("does not create a session when the server API key is missing", async () => {
    let calls = 0;
    const handler = createLiveSessionPostHandler({
      getApiKey: () => undefined,
      getModel: () => "gemini-live-1",
      createSession: async () => {
        calls += 1;
        return {
          interactionId: "live_interaction_123",
          authToken: "temporary-token"
        };
      }
    });

    const response = await handler(request());

    expect(response.status).toBe(503);
    expect(calls).toBe(0);
  });

  it("does not create a session when the Live model is not configured", async () => {
    let calls = 0;
    const handler = createLiveSessionPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => undefined,
      createSession: async () => {
        calls += 1;
        return {
          interactionId: "live_interaction_123",
          authToken: "temporary-token"
        };
      }
    });

    const response = await handler(request());

    expect(response.status).toBe(503);
    expect(calls).toBe(0);
  });

  it("returns only an interaction-scoped token and the interaction metadata", async () => {
    const received: Array<{ apiKey: string; model: string }> = [];
    const handler = createLiveSessionPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-live-1",
      createSession: async (input) => {
        received.push(input);
        return {
          interactionId: "live_interaction_123",
          authToken: "auth_tokens/temporary-token"
        };
      }
    });

    const response = await handler(request());
    const body = await response.json();

    expect(response.status).toBe(200);
    expect(body).toEqual({
      interactionId: "live_interaction_123",
      authToken: "auth_tokens/temporary-token",
      model: "gemini-live-1"
    });
    expect(received).toEqual([{
      apiKey: "server-only-key",
      model: "gemini-live-1"
    }]);
    expect(JSON.stringify(body)).not.toContain("server-only-key");
  });

  it("rejects non-JSON requests before creating a session", async () => {
    let calls = 0;
    const handler = createLiveSessionPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-live-1",
      createSession: async () => {
        calls += 1;
        return {
          interactionId: "live_interaction_123",
          authToken: "temporary-token"
        };
      }
    });

    const response = await handler(new Request("http://localhost/api/live/session", {
      method: "POST",
      headers: { "content-type": "text/plain" },
      body: "{}"
    }));

    expect(response.status).toBe(415);
    expect(calls).toBe(0);
  });

  it("sanitizes provider failures", async () => {
    const handler = createLiveSessionPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-live-1",
      createSession: async () => {
        throw new Error("Google rejected server-only-key");
      }
    });

    const response = await handler(request());
    const body = await response.text();

    expect(response.status).toBe(502);
    expect(body).not.toContain("server-only-key");
    expect(body).not.toContain("Google rejected");
  });
  it("rejects cross-origin requests before minting a Live token", async () => {
    let calls = 0;
    const handler = createLiveSessionPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-live-1",
      createSession: async () => {
        calls += 1;
        return {
          interactionId: "live_interaction_123",
          authToken: "temporary-token"
        };
      }
    });

    const crossOriginRequest = new Request("http://localhost/api/live/session", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        origin: "https://untrusted.example"
      },
      body: "{}"
    });
    const response = await handler(crossOriginRequest);

    expect(response.status).toBe(403);
    expect(calls).toBe(0);
  });

});
