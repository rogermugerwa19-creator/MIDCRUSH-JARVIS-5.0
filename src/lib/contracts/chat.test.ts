import { describe, expect, it } from "vitest";
import { ChatRequestSchema } from "./chat";

describe("ChatRequestSchema", () => {
  it("accepts a bounded message and a well-formed previous interaction ID", () => {
    const result = ChatRequestSchema.safeParse({
      message: "Hello JARVIS.",
      previousInteractionId: "interaction_12345678"
    });

    expect(result.success).toBe(true);
    if (result.success) {
      expect(result.data).toEqual({
        message: "Hello JARVIS.",
        previousInteractionId: "interaction_12345678"
      });
    }
  });

  it("rejects an empty or whitespace-only message", () => {
    expect(ChatRequestSchema.safeParse({ message: "   " }).success).toBe(false);
  });

  it("rejects messages longer than 4000 characters", () => {
    expect(ChatRequestSchema.safeParse({ message: "x".repeat(4001) }).success).toBe(false);
  });

  it("rejects malformed previous interaction IDs", () => {
    expect(ChatRequestSchema.safeParse({
      message: "Continue.",
      previousInteractionId: "not a valid id"
    }).success).toBe(false);
  });

  it("rejects unexpected request fields instead of silently accepting them", () => {
    expect(ChatRequestSchema.safeParse({
      message: "Hello.",
      apiKey: "should-not-be-sent"
    }).success).toBe(false);
  });
});
