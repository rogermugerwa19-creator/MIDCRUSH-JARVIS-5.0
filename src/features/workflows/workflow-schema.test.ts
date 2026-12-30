import { describe, expect, it } from "vitest";
import { WorkflowDraftSchema, WorkflowStepSchema, WorkflowStorageSchema } from "./workflow-schema";

describe("workflow schemas", () => {
  it("accepts a manual workflow draft with a Gemini step and finish step", () => {
    const result = WorkflowDraftSchema.safeParse({
      id: "workflow_12345678",
      name: "Morning setup",
      trigger: "manual",
      steps: [
        { id: "step_12345678", type: "ask_gemini" },
        { id: "step_23456789", type: "finish" }
      ]
    });

    expect(result.success).toBe(true);
  });

  it("accepts only the fixed local app allowlist", () => {
    expect(WorkflowStepSchema.safeParse({
      id: "step_12345678",
      type: "open_supported_app",
      appId: "notepad"
    }).success).toBe(true);

    expect(WorkflowStepSchema.safeParse({
      id: "step_12345678",
      type: "open_supported_app",
      appId: "powershell"
    }).success).toBe(false);
  });

  it("rejects extra fields and malformed workflow steps", () => {
    expect(WorkflowStepSchema.safeParse({
      id: "step_12345678",
      type: "ask_gemini",
      prompt: "run a shell command"
    }).success).toBe(false);

    expect(WorkflowDraftSchema.safeParse({
      id: "workflow_12345678",
      name: "Unsafe draft",
      trigger: "manual",
      steps: [
        { id: "step_12345678", type: "run_command", command: "cmd.exe" }
      ]
    }).success).toBe(false);
  });

  it("rejects duplicate step IDs, invalid names, and excessive step counts", () => {
    expect(WorkflowDraftSchema.safeParse({
      id: "workflow_12345678",
      name: "   ",
      trigger: "manual",
      steps: [
        { id: "step_12345678", type: "ask_gemini" },
        { id: "step_12345678", type: "finish" }
      ]
    }).success).toBe(false);

    expect(WorkflowDraftSchema.safeParse({
      id: "workflow_12345678",
      name: "Too many",
      trigger: "manual",
      steps: Array.from({ length: 13 }, (_, index) => ({
        id: `step_${String(index).padStart(8, "0")}`,
        type: "ask_gemini"
      }))
    }).success).toBe(false);
  });

  it("strictly validates the versioned persisted storage envelope", () => {
    expect(WorkflowStorageSchema.safeParse({
      version: 1,
      workflows: []
    }).success).toBe(true);

    expect(WorkflowStorageSchema.safeParse({
      version: 99,
      workflows: [],
      companionToken: "never-store-this"
    }).success).toBe(false);
  });
});
