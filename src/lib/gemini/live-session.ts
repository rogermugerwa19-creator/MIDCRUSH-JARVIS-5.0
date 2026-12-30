import { OPEN_SUPPORTED_APP_TOOL } from "./desktop-actions";
import { JARVIS_SYSTEM_INSTRUCTION } from "./system-instruction";

export type LiveInteractionCreateParameters = Readonly<{
  model: string;
  store: false;
  system_instruction: string;
  tools: readonly Readonly<Record<string, unknown>>[];
  generation_config: Readonly<{
    thinking_level: "low";
    speech_config: readonly Readonly<{
      voice: string;
      language: string;
    }>[];
  }>;
  api_version: "v1beta";
}>;

export type LiveAuthTokenCreateParameters = Readonly<{
  api_version: "v1beta";
}>;

export type LiveInteractionsClient = Readonly<{
  interactions: Readonly<{
    create: (parameters: LiveInteractionCreateParameters) => Promise<Readonly<{ id: string }>>;
    authTokens: Readonly<{
      create: (
        interactionId: string,
        parameters: LiveAuthTokenCreateParameters
      ) => Promise<Readonly<{ auth_token: string }>>;
    }>;
  }>;
}>;

export type LiveSessionCredentials = Readonly<{
  interactionId: string;
  authToken: string;
}>;

/**
 * Creates a non-stored Gemini Live interaction and mints its short-lived,
 * interaction-scoped browser token. The permanent API key never leaves the server.
 * The only desktop tool is a proposal: the browser must confirm it before launch.
 */
export async function createLiveSessionWithClient(
  client: LiveInteractionsClient,
  model: string
): Promise<LiveSessionCredentials> {
  const interaction = await client.interactions.create({
    model,
    store: false,
    system_instruction: JARVIS_SYSTEM_INSTRUCTION,
    tools: [OPEN_SUPPORTED_APP_TOOL],
    generation_config: {
      thinking_level: "low",
      speech_config: [{ voice: "Charon", language: "en-US" }]
    },
    api_version: "v1beta"
  });

  if (!interaction.id) {
    throw new Error("Gemini did not return a Live interaction ID.");
  }

  const token = await client.interactions.authTokens.create(
    interaction.id,
    { api_version: "v1beta" }
  );

  if (!token.auth_token) {
    throw new Error("Gemini did not return a Live interaction token.");
  }

  return {
    interactionId: interaction.id,
    authToken: token.auth_token
  };
}
