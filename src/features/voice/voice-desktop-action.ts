import type { AppId } from "@/features/companion/types";
import { openCompanionApp } from "@/features/companion/companion-client";

type OpenApp = (input: {
  appId: AppId;
  token: string;
}) => Promise<{ appId: AppId; status: "started" | "already_running" }>;

type SendFunctionResult = (result: string, isError?: boolean) => Promise<void>;

export type ConfirmedVoiceDesktopActionResult = Readonly<{
  status: "completed" | "failed";
  message: string;
  replyError?: string;
}>;

const APP_LABELS: Record<AppId, string> = {
  notepad: "Notepad",
  calculator: "Calculator",
  browser: "your default browser"
};

function describeError(error: unknown): string {
  return error instanceof Error ? error.message : "An unexpected error occurred.";
}

/**
 * Performs a previously confirmed desktop action and reports its result to Gemini Live.
 * A failure to report the result does not rewrite a successful local app launch as failed.
 */
export async function performConfirmedVoiceDesktopAction({
  appId,
  token,
  openApp = openCompanionApp,
  respond
}: {
  appId: AppId;
  token: string;
  openApp?: OpenApp;
  respond: SendFunctionResult;
}): Promise<ConfirmedVoiceDesktopActionResult> {
  const appName = APP_LABELS[appId];

  try {
    const opened = await openApp({ appId, token });
    const message = opened.status === "already_running"
      ? `${appName} was already running.`
      : `${appName} was opened successfully.`;

    try {
      await respond(message, false);
      return { status: "completed", message };
    } catch (error) {
      return {
        status: "completed",
        message,
        replyError: describeError(error)
      };
    }
  } catch (error) {
    const message = `The Windows companion could not open ${appName}: ${describeError(error)}`;
    try {
      await respond(message, true);
      return { status: "failed", message };
    } catch (replyError) {
      return {
        status: "failed",
        message,
        replyError: describeError(replyError)
      };
    }
  }
}
