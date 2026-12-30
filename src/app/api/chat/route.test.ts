import { describe, expect, it } from "vitest";
import { createChatPostHandler } from "./handler";

function jsonRequest(body: unknown): Request {
  return new Request("http://localhost/api/chat", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
}

describe("POST /api/chat", () => {
  it("returns 503 and does not call Gemini when the server API key is missing", async () => {
    let calls = 0;
    const handler = createChatPostHandler({
      getApiKey: () => undefined,
      getModel: () => "gemini-4-hydrogen",
      createInteraction: async () => {
        calls += 1;
        return { text: "unreachable", interactionId: "interaction_12345678" };
      }
    });

    const response = await handler(jsonRequest({ message: "Hello." }));

    expect(response.status).toBe(503);
    expect(calls).toBe(0);
  });

  it("returns 400 for an invalid request without calling Gemini", async () => {
    let calls = 0;
    const handler = createChatPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-4-hydrogen",
      createInteraction: async () => {
        calls += 1;
        return { text: "unreachable", interactionId: "interaction_12345678" };
      }
    });

    const response = await handler(jsonRequest({ message: "   " }));

    expect(response.status).toBe(400);
    expect(calls).toBe(0);
  });

  it("returns a sanitized 502 when Gemini fails", async () => {
    const handler = createChatPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-4-hydrogen",
      createInteraction: async () => {
        throw new Error("upstream rejected key server-only-key");
      }
    });

    const response = await handler(jsonRequest({ message: "Hello." }));
    const body = await response.text();

    expect(response.status).toBe(502);
    expect(body).not.toContain("server-only-key");
    expect(body).not.toContain("upstream rejected key");
  });

  it("returns only the assistant text and interaction ID on success", async () => {
    const received: Array<{ apiKey: string; model: string; message: string; previousInteractionId?: string }> = [];
    const handler = createChatPostHandler({
      getApiKey: () => "server-only-key",
      getModel: () => "gemini-4-hydrogen",
      createInteraction: async (input) => {
        received.push(input);
        return {
          text: "Hello. I am JARVIS.",
          interactionId: "interaction_abcdefgh"
        };
      }
    });

    const response = await handler(jsonRequest({
      message: "Hello.",
      previousInteractionId: "interaction_12345678"
    }));
    const body = await response.json();

    expect(response.status).toBe(200);
    expect(body).toEqual({
      text: "Hello. I am JARVIS.",
      interactionId: "interaction_abcdefgh"
    });
    expect(received).toEqual([{
      apiKey: "server-only-key",
      model: "gemini-4-hydrogen",
      message: "Hello.",
      previousInteractionId: "interaction_12345678"
    }]);
    expect(JSON.stringify(body)).not.toContain("server-only-key");
  });
});
