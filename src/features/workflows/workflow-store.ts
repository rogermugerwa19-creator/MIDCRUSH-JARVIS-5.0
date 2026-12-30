import {
  WorkflowDraftSchema,
  WorkflowStepSchema,
  WorkflowStorageSchema
} from "./workflow-schema";
import type { WorkflowDraft, WorkflowStepDefinition } from "./workflow-schema";

export const WORKFLOW_STORAGE_KEY = "midcrush-jarvis-workflows";

export interface WorkflowStorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export type WorkflowStore = Readonly<{
  listWorkflows: () => WorkflowDraft[];
  getWorkflow: (id: string) => WorkflowDraft | null;
  createWorkflow: (name?: string) => WorkflowDraft;
  renameWorkflow: (id: string, name: string) => boolean;
  addStep: (workflowId: string, definition: WorkflowStepDefinition) => boolean;
  removeStep: (workflowId: string, stepId: string) => boolean;
  moveStep: (workflowId: string, fromIndex: number, toIndex: number) => boolean;
  deleteWorkflow: (id: string) => boolean;
}>;

function resolveBrowserStorage(): WorkflowStorageLike | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

function defaultId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replaceAll("-", "_");
  }
  return `workflow_${Date.now()}_${Math.random().toString(36).slice(2, 12)}`;
}

function cloneWorkflow(workflow: WorkflowDraft): WorkflowDraft {
  return {
    ...workflow,
    steps: workflow.steps.map((step) => ({ ...step }))
  };
}

export function createWorkflowStore(
  storage: WorkflowStorageLike | null = resolveBrowserStorage(),
  createId: () => string = defaultId
): WorkflowStore {
  let workflows: WorkflowDraft[] = [];

  if (storage) {
    try {
      const raw = storage.getItem(WORKFLOW_STORAGE_KEY);
      if (raw) {
        const parsed = WorkflowStorageSchema.safeParse(JSON.parse(raw));
        if (parsed.success) workflows = parsed.data.workflows.map(cloneWorkflow);
      }
    } catch {
      workflows = [];
    }
  }

  function persist(): void {
    if (!storage) return;
    const parsed = WorkflowStorageSchema.safeParse({ version: 1, workflows });
    if (!parsed.success) return;
    try {
      storage.setItem(WORKFLOW_STORAGE_KEY, JSON.stringify(parsed.data));
    } catch {
      // Drafts remain available in memory if browser storage is blocked or full.
    }
  }

  function listWorkflows(): WorkflowDraft[] {
    return workflows.map(cloneWorkflow);
  }

  function getWorkflow(id: string): WorkflowDraft | null {
    const workflow = workflows.find((item) => item.id === id);
    return workflow ? cloneWorkflow(workflow) : null;
  }

  function createWorkflow(name = "New workflow"): WorkflowDraft {
    const validatedName = name.trim().slice(0, 64) || "New workflow";
    const draft = WorkflowDraftSchema.parse({
      id: createId(),
      name: validatedName,
      trigger: "manual",
      steps: [
        { id: createId(), type: "ask_gemini" },
        { id: createId(), type: "finish" }
      ]
    });
    workflows = [draft, ...workflows];
    persist();
    return cloneWorkflow(draft);
  }

  function renameWorkflow(id: string, name: string): boolean {
    const index = workflows.findIndex((item) => item.id === id);
    if (index < 0) return false;
    const validatedName = name.trim();
    if (!validatedName || validatedName.length > 64) return false;
    const candidate = { ...workflows[index], name: validatedName };
    const parsed = WorkflowDraftSchema.safeParse(candidate);
    if (!parsed.success) return false;
    workflows = workflows.map((item, itemIndex) => itemIndex === index ? parsed.data : item);
    persist();
    return true;
  }

  function addStep(workflowId: string, definition: WorkflowStepDefinition): boolean {
    const index = workflows.findIndex((item) => item.id === workflowId);
    if (index < 0 || workflows[index].steps.length >= 12) return false;

    const parsedStep = WorkflowStepSchema.safeParse({ ...definition, id: createId() });
    if (!parsedStep.success || parsedStep.data.type === "finish") return false;

    const current = workflows[index];
    const steps = [...current.steps];
    const finishIndex = steps.findIndex((step) => step.type === "finish");
    steps.splice(finishIndex >= 0 ? finishIndex : steps.length, 0, parsedStep.data);

    const parsedWorkflow = WorkflowDraftSchema.safeParse({ ...current, steps });
    if (!parsedWorkflow.success) return false;

    workflows = workflows.map((item, itemIndex) => itemIndex === index ? parsedWorkflow.data : item);
    persist();
    return true;
  }

  function removeStep(workflowId: string, stepId: string): boolean {
    const index = workflows.findIndex((item) => item.id === workflowId);
    if (index < 0) return false;
    const current = workflows[index];
    const target = current.steps.find((step) => step.id === stepId);
    if (!target || target.type === "finish" || current.steps.length <= 2) return false;

    const steps = current.steps.filter((step) => step.id !== stepId);
    const parsed = WorkflowDraftSchema.safeParse({ ...current, steps });
    if (!parsed.success) return false;
    workflows = workflows.map((item, itemIndex) => itemIndex === index ? parsed.data : item);
    persist();
    return true;
  }

  function moveStep(workflowId: string, fromIndex: number, toIndex: number): boolean {
    const index = workflows.findIndex((item) => item.id === workflowId);
    if (index < 0) return false;
    const current = workflows[index];
    const steps = [...current.steps];
    const finishIndex = steps.findIndex((step) => step.type === "finish");

    if (
      !Number.isInteger(fromIndex) ||
      !Number.isInteger(toIndex) ||
      fromIndex < 0 ||
      toIndex < 0 ||
      fromIndex >= steps.length ||
      toIndex >= steps.length ||
      fromIndex === finishIndex ||
      toIndex >= finishIndex
    ) {
      return false;
    }

    const [moved] = steps.splice(fromIndex, 1);
    steps.splice(toIndex, 0, moved);
    const parsed = WorkflowDraftSchema.safeParse({ ...current, steps });
    if (!parsed.success) return false;
    workflows = workflows.map((item, itemIndex) => itemIndex === index ? parsed.data : item);
    persist();
    return true;
  }

  function deleteWorkflow(id: string): boolean {
    const next = workflows.filter((workflow) => workflow.id !== id);
    if (next.length === workflows.length) return false;
    workflows = next;
    persist();
    return true;
  }

  return {
    listWorkflows,
    getWorkflow,
    createWorkflow,
    renameWorkflow,
    addStep,
    removeStep,
    moveStep,
    deleteWorkflow
  };
}
