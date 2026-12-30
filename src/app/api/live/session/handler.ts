type CreateLiveSessionInput = Readonly<{
  apiKey: string;
  model: string;
}>;

type CreateLiveSessionResult = Readonly<{
  interactionId: string;
  authToken: string;
}>;

type LiveSessionPostDependencies = Readonly<{
  getApiKey: () => string | undefined;
  getModel: () => string | undefined;
  createSession: (input: CreateLiveSessionInput) => Promise<CreateLiveSessionResult>;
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

function isEmptyRequestObject(value: unknown): boolean {
  return typeof value === "object"
    && value !== null
    && !Array.isArray(value)
    && Object.keys(value).length === 0;
}

export function createLiveSessionPostHandler(dependencies: LiveSessionPostDependencies) {
  return async function handleLiveSessionPost(request: Request): Promise<Response> {
    if (request.method !== "POST") {
      return jsonResponse({ error: "Method not allowed." }, 405);
    }

    const origin = request.headers.get("origin");
    if (origin) {
      try {
        if (new URL(origin).origin !== new URL(request.url).origin) {
          return jsonResponse({ error: "Cross-origin Live session requests are not allowed." }, 403);
        }
      } catch {
        return jsonResponse({ error: "Invalid request origin." }, 403);
      }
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

    if (rawBody.length > 1_024) {
      return jsonResponse({ error: "Request body is too large." }, 413);
    }

    let body: unknown;
    try {
      body = JSON.parse(rawBody);
    } catch {
      return jsonResponse({ error: "Request body must be valid JSON." }, 400);
    }

    if (!isEmptyRequestObject(body)) {
      return jsonResponse({ error: "The Live session request must be an empty JSON object." }, 400);
    }

    const apiKey = dependencies.getApiKey()?.trim();
    const model = dependencies.getModel()?.trim();

    if (!apiKey || !model) {
      return jsonResponse({ error: "Gemini Live is not configured on this server." }, 503);
    }

    try {
      const session = await dependencies.createSession({ apiKey, model });

      if (
        typeof session.interactionId !== "string" ||
        !session.interactionId.trim() ||
        typeof session.authToken !== "string" ||
        !session.authToken.trim()
      ) {
        throw new Error("Gemini returned an incomplete Live session.");
      }

      return jsonResponse({
        interactionId: session.interactionId,
        authToken: session.authToken,
        model
      }, 200);
    } catch {
      // Provider errors and server credentials are never returned to the browser.
      return jsonResponse({ error: "Gemini Live could not start a voice session." }, 502);
    }
  };
}
