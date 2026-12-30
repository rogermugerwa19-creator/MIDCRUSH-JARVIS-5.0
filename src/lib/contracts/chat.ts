import { z } from "zod";

export const CHAT_MESSAGE_MAX_LENGTH = 4_000;

const interactionIdSchema = z
  .string()
  .trim()
  .min(8)
  .max(256)
  .regex(/^[^\s<>]+$/, "Invalid interaction ID.");

export const PendingDesktopActionSchema = z.strictObject({
  callId: interactionIdSchema,
  name: z.literal("open_supported_app"),
  arguments: z.strictObject({
    appId: z.enum(["notepad", "calculator", "browser"])
  })
});

export const PendingDesktopActionsSchema = z.array(PendingDesktopActionSchema).max(1);

const messageRequestSchema = z.strictObject({
  message: z.string().trim().min(1).max(CHAT_MESSAGE_MAX_LENGTH),
  previousInteractionId: interactionIdSchema.optional()
});

const functionResultSchema = z.strictObject({
  name: z.literal("open_supported_app"),
  callId: interactionIdSchema,
  result: z.string().trim().min(1).max(500)
});

const functionResultRequestSchema = z.strictObject({
  previousInteractionId: interactionIdSchema,
  functionResults: z.array(functionResultSchema).min(1).max(1)
});

export const ChatRequestSchema = z.union([
  messageRequestSchema,
  functionResultRequestSchema
]);

export type ChatRequest = z.infer<typeof ChatRequestSchema>;
export type PendingDesktopAction = z.infer<typeof PendingDesktopActionSchema>;
export type BrowserFunctionResult = z.infer<typeof functionResultSchema>;
