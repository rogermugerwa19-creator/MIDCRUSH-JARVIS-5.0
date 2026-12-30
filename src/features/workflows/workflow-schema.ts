import { z } from "zod";

const workflowIdSchema = z.string().trim().min(8).max(64).regex(/^[a-zA-Z0-9_-]+$/);
const stepIdSchema = z.string().trim().min(8).max(64).regex(/^[a-zA-Z0-9_-]+$/);

export const WorkflowStepSchema = z.discriminatedUnion("type", [
  z.strictObject({
    id: stepIdSchema,
    type: z.literal("ask_gemini")
  }),
  z.strictObject({
    id: stepIdSchema,
    type: z.literal("request_approval")
  }),
  z.strictObject({
    id: stepIdSchema,
    type: z.literal("open_supported_app"),
    appId: z.enum(["notepad", "calculator", "browser"])
  }),
  z.strictObject({
    id: stepIdSchema,
    type: z.literal("finish")
  })
]);

export const WorkflowDraftSchema = z.strictObject({
  id: workflowIdSchema,
  name: z.string().trim().min(1).max(64),
  trigger: z.literal("manual"),
  steps: z.array(WorkflowStepSchema).min(2).max(12)
}).superRefine((draft, context) => {
  const ids = new Set<string>();
  for (const [index, step] of draft.steps.entries()) {
    if (ids.has(step.id)) {
      context.addIssue({
        code: "custom",
        path: ["steps", index, "id"],
        message: "Workflow step IDs must be unique."
      });
    }
    ids.add(step.id);
  }

  const finishSteps = draft.steps.filter((step) => step.type === "finish");
  if (finishSteps.length !== 1 || draft.steps[draft.steps.length - 1]?.type !== "finish") {
    context.addIssue({
      code: "custom",
      path: ["steps"],
      message: "A workflow must have exactly one final Finish step."
    });
  }
});

export const WorkflowStorageSchema = z.strictObject({
  version: z.literal(1),
  workflows: z.array(WorkflowDraftSchema).max(100)
}).superRefine((store, context) => {
  const ids = new Set<string>();
  for (const [index, workflow] of store.workflows.entries()) {
    if (ids.has(workflow.id)) {
      context.addIssue({
        code: "custom",
        path: ["workflows", index, "id"],
        message: "Workflow IDs must be unique."
      });
    }
    ids.add(workflow.id);
  }
});

export type WorkflowStep = z.infer<typeof WorkflowStepSchema>;
export type WorkflowStepDefinition = WorkflowStep extends infer T
  ? T extends { id: string } ? Omit<T, "id"> : never
  : never;
export type WorkflowDraft = z.infer<typeof WorkflowDraftSchema>;
