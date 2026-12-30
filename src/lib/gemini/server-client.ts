import "server-only";

import { GoogleGenAI } from "@google/genai";

/**
 * Creates a Gemini Developer API client for server-side use only.
 * The key is passed in by the route and is never serialized to the browser.
 */
export function getGeminiServerClient(apiKey: string | undefined = process.env.GEMINI_API_KEY): GoogleGenAI {
  const normalizedKey = apiKey?.trim();

  if (!normalizedKey) {
    throw new Error("Gemini API key is not configured.");
  }

  return new GoogleGenAI({
    apiKey: normalizedKey,
    httpOptions: {
      apiVersion: "v1beta",
      timeout: 30_000
    }
  });
}
