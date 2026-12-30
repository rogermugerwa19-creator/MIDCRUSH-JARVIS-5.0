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

  it("accepts a function result only for the registered desktop app tool", () => {
    const result = ChatRequestSchema.safeParse({
      previousInteractionId: "interaction_12345678",
      functionResults: [{
        name: "open_supported_app",
        callId: "call_12345678",
        result: "Notepad was opened successfully."
      }]
    });

    expect(result.success).toBe(true);
  });

  it("rejects function results for unregistered tools and arbitrary result fields", () => {
    expect(ChatRequestSchema.safeParse({
      previousInteractionId: "interaction_12345678",
      functionResults: [{
        name: "run_powershell",
        callId: "call_12345678",
        result: "anything"
      }]
    }).success).toBe(false);

    expect(ChatRequestSchema.safeParse({
      previousInteractionId: "interaction_12345678",
      functionResults: [{
        name: "open_supported_app",
        callId: "call_12345678",
        result: "opened",
        command: "powershell"
      }]
    }).success).toBe(false);
  });

  it("does not accept a new message and function results in the same request", () => {
    expect(ChatRequestSchema.safeParse({
      message: "Open Notepad.",
      previousInteractionId: "interaction_12345678",
      functionResults: [{
        name: "open_supported_app",
        callId: "call_12345678",
        result: "opened"
      }]
    }).success).toBe(false);
  });

});
