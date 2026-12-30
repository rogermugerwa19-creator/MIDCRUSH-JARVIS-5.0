import { z } from "zod";
import { PendingDesktopActionSchema } from "@/lib/contracts/chat";
import type { PendingDesktopAction } from "@/lib/contracts/chat";

const OpenSupportedAppArgumentsSchema = z.strictObject({
  appId: z.enum(["notepad", "calculator", "browser"])
});

export const OPEN_SUPPORTED_APP_TOOL = {
  type: "function" as const,
  name: "open_supported_app",
  description: "Request to open exactly one supported app on the user's paired Windows PC. Use only when the user explicitly asks to open the app. The browser will ask the user to confirm before running it.",
  parameters: {
    type: "object",
    properties: {
      appId: {
        type: "string",
        enum: ["notepad", "calculator", "browser"],
        description: "The fixed ID for Notepad, Calculator, or the default browser."
      }
    },
    required: ["appId"],
    additionalProperties: false
  }
};

export type RejectedFunctionResult = Readonly<{
  name: string;
  callId: string;
  result: string;
}>;

export type DesktopFunctionClassification = Readonly<{
  pendingActions: PendingDesktopAction[];
  rejectedFunctionResults: RejectedFunctionResult[];
}>;

type FunctionCallCandidate = Readonly<{
  type: "function_call";
  id: string;
  name: string;
  arguments: unknown;
}>;

function readFunctionCall(value: unknown): FunctionCallCandidate | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const record = value as Record<string, unknown>;
  if (
    record.type !== "function_call" ||
    typeof record.id !== "string" ||
    record.id.trim().length < 8 ||
    record.id.length > 256 ||
    /\s/.test(record.id) ||
    typeof record.name !== "string" ||
    !record.name.trim() ||
    record.name.length > 128
  ) {
    return null;
  }
  return {
    type: "function_call",
    id: record.id,
    name: record.name,
    arguments: record.arguments
  };
}

/**
 * Classifies model-proposed desktop calls. This function never executes an action.
 * One valid allowlisted call may be surfaced to the browser for explicit confirmation.
 * If Gemini returns a batch or any unregistered/invalid call, the complete batch is rejected.
 */
export function classifyDesktopFunctionSteps(steps: unknown): DesktopFunctionClassification {
  if (!Array.isArray(steps)) {
    return { pendingActions: [], rejectedFunctionResults: [] };
  }

  const calls = steps
    .map(readFunctionCall)
    .filter((call): call is FunctionCallCandidate => call !== null);

  if (calls.length === 0) {
    return { pendingActions: [], rejectedFunctionResults: [] };
  }

  const makeRejected = (call: FunctionCallCandidate, reason: string): RejectedFunctionResult => ({
    name: call.name,
    callId: call.id,
    result: reason
  });

  if (calls.length > 1) {
    return {
      pendingActions: [],
      rejectedFunctionResults: calls.map((call) => makeRejected(
        call,
        "Blocked by JARVIS: only one desktop action may be confirmed per request. Nothing was executed."
      ))
    };
  }

  const [call] = calls;
  if (call.name !== "open_supported_app") {
    return {
      pendingActions: [],
      rejectedFunctionResults: [makeRejected(
        call,
        "Blocked by JARVIS: this action is not registered. Nothing was executed."
      )]
    };
  }

  const args = OpenSupportedAppArgumentsSchema.safeParse(call.arguments);
  if (!args.success) {
    return {
      pendingActions: [],
      rejectedFunctionResults: [makeRejected(
        call,
        "Blocked by JARVIS: the requested app is not in JARVIS's app allowlist. Nothing was executed."
      )]
    };
  }

  const pending = PendingDesktopActionSchema.safeParse({
    callId: call.id,
    name: call.name,
    arguments: args.data
  });

  if (!pending.success) {
    return { pendingActions: [], rejectedFunctionResults: [makeRejected(call, "Blocked by JARVIS: the desktop action failed validation. Nothing was executed.")] };
  }

  return {
    pendingActions: [pending.data],
    rejectedFunctionResults: []
  };
}
