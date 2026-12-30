import { describe, expect, it, vi } from "vitest";
import {
  createLiveSessionWithClient,
  type LiveAuthTokenCreateParameters,
  type LiveInteractionCreateParameters,
  type LiveInteractionsClient
} from "./live-session";

describe("createLiveSessionWithClient", () => {
  it("creates a non-stored v1beta Live interaction and mints its scoped token", async () => {
    const createInteraction = vi.fn(async (_parameters: LiveInteractionCreateParameters) => ({
      id: "live_interaction_123"
    }));
    const createAuthToken = vi.fn(async (
      _interactionId: string,
      _parameters: LiveAuthTokenCreateParameters
    ) => ({
      auth_token: "auth_tokens/temporary-token"
    }));
    const client: LiveInteractionsClient = {
      interactions: {
        create: createInteraction,
        authTokens: {
          create: createAuthToken
        }
      }
    };

    const result = await createLiveSessionWithClient(client, "gemini-live-1");

    const interactionParameters = createInteraction.mock.calls[0]?.[0];
    expect(interactionParameters).toEqual(expect.objectContaining({
      model: "gemini-live-1",
      store: false,
      api_version: "v1beta"
    }));
    expect(interactionParameters).not.toHaveProperty("input");
    expect(interactionParameters?.system_instruction).toContain("JARVIS");
    expect(interactionParameters?.tools).toEqual([expect.objectContaining({
      type: "function",
      name: "open_supported_app"
    })]);
    expect(interactionParameters?.generation_config.speech_config).toEqual([
      { voice: "Charon", language: "en-US" }
    ]);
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
