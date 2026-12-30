import { createChatPostHandler } from "./handler";
import { getGeminiServerClient } from "@/lib/gemini/server-client";
import { JARVIS_SYSTEM_INSTRUCTION } from "@/lib/gemini/system-instruction";

export const runtime = "nodejs";

export const POST = createChatPostHandler({
  getApiKey: () => process.env.GEMINI_API_KEY,
  getModel: () => process.env.GEMINI_TEXT_MODEL,
  createInteraction: async ({ apiKey, model, message, previousInteractionId }) => {
    const client = getGeminiServerClient(apiKey);
    const interaction = await client.interactions.create({
      model,
      input: message,
      previous_interaction_id: previousInteractionId,
      store: true,
      system_instruction: JARVIS_SYSTEM_INSTRUCTION,
      generation_config: {
        max_output_tokens: 1_200,
        temperature: 0.7
      }
    });

    return {
      text: interaction.output_text ?? "",
      interactionId: interaction.id
    };
  }
});
