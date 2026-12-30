import { z } from "zod";

export const CHAT_MESSAGE_MAX_LENGTH = 4_000;

const interactionIdSchema = z
  .string()
  .trim()
  .min(8)
  .max(256)
  .regex(/^[^\s<>]+$/, "Invalid interaction ID.");

export const ChatRequestSchema = z.strictObject({
  message: z.string().trim().min(1).max(CHAT_MESSAGE_MAX_LENGTH),
  previousInteractionId: interactionIdSchema.optional()
});

export type ChatRequest = z.infer<typeof ChatRequestSchema>;
