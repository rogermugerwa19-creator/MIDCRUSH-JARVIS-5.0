import { PendingDesktopActionSchema } from "@/lib/contracts/chat";
import type { PendingDesktopAction } from "@/lib/contracts/chat";

export type VoiceUiStatus =
  | "idle"
  | "requesting_permission"
  | "connecting"
  | "listening"
  | "thinking"
  | "speaking"
  | "disconnected"
  | "error";

export type TranscriptSource = "user" | "model" | null;

export type VoiceUiState = Readonly<{
  status: VoiceUiStatus;
  transcript: string;
  transcriptSource: TranscriptSource;
  transcriptId: string | null;
  error: string | null;
  muted: boolean;
  pendingAction: PendingDesktopAction | null;
}>;

export type GeminiLiveEvent = Readonly<{
  event_type?: string;
  status?: string;
  source?: string;
  transcript_id?: string;
  text?: string;
  call_id?: string;
  name?: string;
  arguments?: unknown;
  args?: unknown;
  error?: Readonly<{
    code?: string;
    message?: string;
  }>;
}>;

export function parseLiveDesktopAction(event: GeminiLiveEvent): PendingDesktopAction | null {
  if (event.event_type !== "function_call") return null;

  const parsed = PendingDesktopActionSchema.safeParse({
    callId: event.call_id,
    name: event.name,
    arguments: event.arguments ?? event.args
  });

  return parsed.success ? parsed.data : null;
}

export function createInitialVoiceState(): VoiceUiState {
  return {
    status: "idle",
    transcript: "",
    transcriptSource: null,
    transcriptId: null,
    error: null,
    muted: false,
    pendingAction: null
  };
}

function isTranscriptSource(value: string | undefined): value is Exclude<TranscriptSource, null> {
  return value === "user" || value === "model";
}

export function reduceLiveEvent(
  current: VoiceUiState,
  event: GeminiLiveEvent
): VoiceUiState {
  switch (event.event_type) {
    case "interaction.created":
      return { ...current, status: "connecting", error: null };

    case "interaction.connected":
      return { ...current, status: "listening", error: null };

    case "function_call": {
      const pendingAction = parseLiveDesktopAction(event);
      return pendingAction
        ? { ...current, status: "thinking", pendingAction, error: null }
        : { ...current, status: "thinking" };
    }

    case "interaction.status_update":
      switch (event.status) {
        case "in_progress":
        case "requires_action":
          return { ...current, status: "thinking", error: null };
        case "idle":
          return { ...current, status: "listening", error: null };
        case "failed":
          return { ...current, status: "error", error: "Gemini Live reported a session failure.", pendingAction: null };
        case "completed":
        case "cancelled":
          return { ...current, status: "disconnected", pendingAction: null };
        default:
          return current;
      }

    case "output.transcript.start": {
      const source = isTranscriptSource(event.source) ? event.source : null;
      return {
        ...current,
        status: source === "model" ? "speaking" : current.status === "connecting" ? "listening" : current.status,
        transcript: event.text ?? "",
        transcriptSource: source,
        transcriptId: event.transcript_id ?? null
      };
    }

    case "output.transcript.delta": {
      const source = isTranscriptSource(event.source) ? event.source : current.transcriptSource;
      const sameTranscript = Boolean(event.transcript_id)
        && event.transcript_id === current.transcriptId;
      return {
        ...current,
        status: source === "model" ? "speaking" : source === "user" ? "listening" : current.status,
        transcript: sameTranscript ? current.transcript + (event.text ?? "") : (event.text ?? current.transcript),
        transcriptSource: source,
        transcriptId: event.transcript_id ?? current.transcriptId
      };
    }

    case "output.transcript.stop":
      return current;

    case "output.audio.start":
    case "output.audio.append":
      return { ...current, status: "speaking" };

    case "output.audio.stop":
      return current;

    case "output.interrupted":
      return { ...current, status: "listening" };

    case "interaction.requires_reconnection":
      return { ...current, status: "connecting", error: null };

    case "interaction.completed":
    case "interaction.cancelled":
      return { ...current, status: "disconnected", pendingAction: null };

    case "error": {
      const code = event.error?.code;
      const message = code
        ? `Gemini Live error: ${code}`
        : event.error?.message || "Gemini Live connection error.";
      return { ...current, status: "error", error: message, pendingAction: null };
    }

    default:
      return current;
  }
}
