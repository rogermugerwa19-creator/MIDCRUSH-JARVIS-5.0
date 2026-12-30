import {
  ChatRequestSchema,
  PendingDesktopActionsSchema
} from "@/lib/contracts/chat";
import type { ChatRequest, PendingDesktopAction } from "@/lib/contracts/chat";

type CreateInteractionInput = Readonly<{
  apiKey: string;
  model: string;
  request: ChatRequest;
}>;

type CreateInteractionResult = Readonly<{
  text: string;
  interactionId: string;
  pendingActions?: readonly PendingDesktopAction[];
}>;

type ChatPostDependencies = Readonly<{
  getApiKey: () => string | undefined;
  getModel: () => string | undefined;
  createInteraction: (input: CreateInteractionInput) => Promise<CreateInteractionResult>;
}>;

function jsonResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store"
    }
  });
}

export function createChatPostHandler(dependencies: ChatPostDependencies) {
  return async function handleChatPost(request: Request): Promise<Response> {
    if (request.method !== "POST") {
      return jsonResponse({ error: "Method not allowed." }, 405);
    }

    const contentType = request.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase();
    if (contentType !== "application/json") {
      return jsonResponse({ error: "Content-Type must be application/json." }, 415);
    }

    let rawBody: string;
    try {
      rawBody = await request.text();
    } catch {
      return jsonResponse({ error: "Invalid request body." }, 400);
    }

    if (rawBody.length > 32_000) {
      return jsonResponse({ error: "Request body is too large." }, 413);
    }

    let body: unknown;
    try {
      body = JSON.parse(rawBody);
    } catch {
      return jsonResponse({ error: "Request body must be valid JSON." }, 400);
    }

    const parsed = ChatRequestSchema.safeParse(body);
    if (!parsed.success) {
      return jsonResponse({ error: "Invalid chat request." }, 400);
    }

    const apiKey = dependencies.getApiKey()?.trim();
    const model = dependencies.getModel()?.trim();

    if (!apiKey || !model) {
      return jsonResponse({ error: "Gemini is not configured on this server." }, 503);
    }

    try {
      const result = await dependencies.createInteraction({
        apiKey,
        model,
        request: parsed.data
      });

      if (
        typeof result.text !== "string" ||
        (typeof result.interactionId !== "string" || !result.interactionId.trim())
      ) {
        throw new Error("Gemini returned an incomplete interaction.");
      }

      const pendingParse = PendingDesktopActionsSchema.safeParse(result.pendingActions ?? []);
      if (!pendingParse.success) {
        throw new Error("Gemini returned an invalid desktop action proposal.");
      }

      if (!result.text.trim() && pendingParse.data.length === 0) {
        throw new Error("Gemini returned no text or approved action proposal.");
      }

      return jsonResponse({
        text: result.text.trim(),
        interactionId: result.interactionId,
        ...(pendingParse.data.length > 0 ? { pendingActions: pendingParse.data } : {})
      }, 200);
    } catch {
      // Do not return provider details, request contents, or credentials to the caller.
      return jsonResponse({ error: "Gemini could not complete this request." }, 502);
    }
  };
}
