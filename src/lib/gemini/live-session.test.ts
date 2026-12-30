import { describe, expect, it, vi } from "vitest";
import { createLiveSessionWithClient } from "./live-session";

describe("createLiveSessionWithClient", () => {
  it("creates a non-stored v1beta Live interaction and mints its scoped token", async () => {
    const createInteraction = vi.fn().mockResolvedValue({
      id: "live_interaction_123"
    });
    const createAuthToken = vi.fn().mockResolvedValue({
      auth_token: "auth_tokens/temporary-token"
    });
    const client = {
      interactions: {
        create: createInteraction,
        authTokens: {
          create: createAuthToken
        }
      }
    };

    const result = await createLiveSessionWithClient(
      client,
      "gemini-live-1"
    );

    expect(createInteraction).toHaveBeenCalledWith(expect.objectContaining({
      model: "gemini-live-1",
      store: false,
      api_version: "v1beta"
    }));
    expect(createInteraction.mock.calls[0][0]).not.toHaveProperty("input");
    expect(createInteraction.mock.calls[0][0].system_instruction).toContain("JARVIS");
    expect(createAuthToken).toHaveBeenCalledWith(
      "live_interaction_123",
      { api_version: "v1beta" }
    );
    expect(result).toEqual({
      interactionId: "live_interaction_123",
      authToken: "auth_tokens/temporary-token"
    });
  });
});
