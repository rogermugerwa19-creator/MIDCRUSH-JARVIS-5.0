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
}>;

export type GeminiLiveEvent = Readonly<{
  event_type?: string;
  status?: string;
  source?: string;
  transcript_id?: string;
  text?: string;
  error?: Readonly<{
    code?: string;
    message?: string;
  }>;
}>;

export function createInitialVoiceState(): VoiceUiState {
  return {
    status: "idle",
    transcript: "",
    transcriptSource: null,
    transcriptId: null,
    error: null,
    muted: false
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

    case "interaction.status_update":
      switch (event.status) {
        case "in_progress":
        case "requires_action":
          return { ...current, status: "thinking", error: null };
        case "idle":
          return { ...current, status: "listening", error: null };
        case "failed":
          return { ...current, status: "error", error: "Gemini Live reported a session failure." };
        case "completed":
        case "cancelled":
          return { ...current, status: "disconnected" };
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
      // On Gemini Live 1, wait for status_update: idle before returning to listening.
      return current;

    case "output.interrupted":
      return { ...current, status: "listening" };

    case "interaction.requires_reconnection":
      return { ...current, status: "connecting", error: null };

    case "interaction.completed":
    case "interaction.cancelled":
      return { ...current, status: "disconnected" };

    case "error": {
      const code = event.error?.code;
      const message = code
        ? `Gemini Live error: ${code}`
        : event.error?.message || "Gemini Live connection error.";
      return { ...current, status: "error", error: message };
    }

    default:
      return current;
  }
}
