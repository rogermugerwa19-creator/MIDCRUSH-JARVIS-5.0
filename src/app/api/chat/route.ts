import { createChatPostHandler } from "./handler";
import { getGeminiServerClient } from "@/lib/gemini/server-client";
import { JARVIS_SYSTEM_INSTRUCTION } from "@/lib/gemini/system-instruction";
import { classifyDesktopFunctionSteps, OPEN_SUPPORTED_APP_TOOL } from "@/lib/gemini/desktop-actions";
import type { ChatRequest } from "@/lib/contracts/chat";

export const runtime = "nodejs";

const tools = [OPEN_SUPPORTED_APP_TOOL] as const;

type InteractionLike = Readonly<{
  id: string;
  output_text?: string;
  steps?: readonly unknown[];
}>;

type GeminiFunctionResultInput = Readonly<{
  type: "function_result";
  name: string;
  call_id: string;
  result: string;
}>;

async function createGeminiInteraction(
  client: ReturnType<typeof getGeminiServerClient>,
  model: string,
  request: ChatRequest
): Promise<InteractionLike> {
  if ("message" in request) {
    return client.interactions.create({
      model,
      input: request.message,
      previous_interaction_id: request.previousInteractionId,
      store: true,
      system_instruction: JARVIS_SYSTEM_INSTRUCTION,
      tools: [...tools],
      generation_config: {
        max_output_tokens: 1_200,
        temperature: 0.7
      }
    });
  }

  const functionResults: GeminiFunctionResultInput[] = request.functionResults.map((item) => ({
    type: "function_result",
    name: item.name,
    call_id: item.callId,
    result: item.result
  }));

  return client.interactions.create({
    model,
    previous_interaction_id: request.previousInteractionId,
    input: functionResults,
    store: true,
    tools: [...tools],
    generation_config: {
      max_output_tokens: 1_200,
      temperature: 0.7
    }
  });
}

export const POST = createChatPostHandler({
  getApiKey: () => process.env.GEMINI_API_KEY,
  getModel: () => process.env.GEMINI_TEXT_MODEL,
  createInteraction: async ({ apiKey, model, request }) => {
    const client = getGeminiServerClient(apiKey);
    const interaction = await createGeminiInteraction(client, model, request);
    const classification = classifyDesktopFunctionSteps(interaction.steps ?? []);

    if (classification.rejectedFunctionResults.length > 0) {
      const blockedResults: GeminiFunctionResultInput[] = classification.rejectedFunctionResults.map((item) => ({
        type: "function_result",
        name: item.name,
        call_id: item.callId,
        result: item.result
      }));

      const blockedFollowUp = await client.interactions.create({
        model,
        previous_interaction_id: interaction.id,
        input: blockedResults,
        store: true,
        tools: [...tools],
        generation_config: {
          max_output_tokens: 1_200,
          temperature: 0.7
        }
      });

      return {
        text: blockedFollowUp.output_text ?? "That desktop action was blocked. Nothing was opened.",
        interactionId: blockedFollowUp.id
      };
    }

    return {
      text: interaction.output_text ?? "",
      interactionId: interaction.id,
      ...(classification.pendingActions.length > 0
        ? { pendingActions: classification.pendingActions }
        : {})
    };
  }
});
