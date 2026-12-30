import { describe, expect, it } from "vitest";
import { createWorkflowStore, type WorkflowStorageLike } from "./workflow-store";

class MemoryStorage implements WorkflowStorageLike {
  private values = new Map<string, string>();

  getItem(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  setItem(key: string, value: string): void {
    this.values.set(key, value);
  }

  removeItem(key: string): void {
    this.values.delete(key);
  }
}

function idSequence() {
  let next = 0;
  return () => {
    next += 1;
    return `workflow_step_${String(next).padStart(8, "0")}`;
  };
}

describe("workflow draft store", () => {
  it("creates a manual draft with safe starter steps", () => {
    const store = createWorkflowStore(new MemoryStorage(), idSequence());
    const draft = store.createWorkflow("Morning setup");

    expect(draft).toMatchObject({
      name: "Morning setup",
      trigger: "manual"
    });
    expect(draft.steps.map((step) => step.type)).toEqual(["ask_gemini", "finish"]);
    expect(store.listWorkflows()).toHaveLength(1);
  });

  it("renames a draft and rejects blank names", () => {
    const store = createWorkflowStore(new MemoryStorage(), idSequence());
    const draft = store.createWorkflow("First draft");

    expect(store.renameWorkflow(draft.id, "Daily routine")).toBe(true);
    expect(store.getWorkflow(draft.id)?.name).toBe("Daily routine");
    expect(store.renameWorkflow(draft.id, "   ")).toBe(false);
  });

  it("adds and removes only supported workflow steps", () => {
    const store = createWorkflowStore(new MemoryStorage(), idSequence());
    const draft = store.createWorkflow();
    const added = store.addStep(draft.id, { type: "open_supported_app", appId: "notepad" });

    expect(added).toBe(true);
    expect(store.getWorkflow(draft.id)?.steps.map((step) => step.type)).toEqual([
      "ask_gemini",
      "finish",
      "open_supported_app"
    ]);

    const appStep = store.getWorkflow(draft.id)?.steps[2];
    expect(appStep).toBeDefined();
    expect(store.removeStep(draft.id, appStep!.id)).toBe(true);
    expect(store.getWorkflow(draft.id)?.steps.map((step) => step.type)).toEqual(["ask_gemini", "finish"]);
  });

  it("moves steps and preserves their order", () => {
    const store = createWorkflowStore(new MemoryStorage(), idSequence());
    const draft = store.createWorkflow();
    store.addStep(draft.id, { type: "request_approval" });

    expect(store.moveStep(draft.id, 2, 0)).toBe(true);
    expect(store.getWorkflow(draft.id)?.steps.map((step) => step.type)).toEqual([
      "request_approval",
      "ask_gemini",
      "finish"
    ]);
  });

  it("keeps versioned drafts across store instances without storing secrets", () => {
    const storage = new MemoryStorage();
    const store = createWorkflowStore(storage, idSequence());
    store.createWorkflow("Persisted draft");

    const raw = storage.getItem("midcrush-jarvis-workflows");
    expect(raw).not.toBeNull();
    expect(raw).not.toContain("companionToken");
    expect(raw).not.toContain("GEMINI_API_KEY");

    const restored = createWorkflowStore(storage, idSequence());
    expect(restored.listWorkflows()[0]?.name).toBe("Persisted draft");
  });

  it("ignores malformed or unsupported persisted data safely", () => {
    const storage = new MemoryStorage();
    storage.setItem("midcrush-jarvis-workflows", JSON.stringify({
      version: 88,
      workflows: [{ command: "powershell" }]
    }));

    const store = createWorkflowStore(storage, idSequence());
    expect(store.listWorkflows()).toEqual([]);
  });

  it("does not crash when browser storage access or writes fail", () => {
    const store = createWorkflowStore({
      getItem: () => { throw new Error("Storage blocked."); },
      setItem: () => { throw new Error("Storage blocked."); },
      removeItem: () => { throw new Error("Storage blocked."); }
    }, idSequence());

    const draft = store.createWorkflow();
    expect(draft.name).toBe("New workflow");
    expect(store.getWorkflow(draft.id)).toBeDefined();
  });
});
