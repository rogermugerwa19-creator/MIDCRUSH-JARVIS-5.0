"use client";

import {
  GoogleGenAI,
  InteractionWebRTCTransport
} from "@google/genai";
import { createLiveConnectParameters } from "./live-transport";
import {
  useCallback,
  useEffect,
  useRef,
  useSyncExternalStore
} from "react";
import {
  createInitialVoiceState,
  parseLiveDesktopAction,
  reduceLiveEvent,
  type GeminiLiveEvent,
  type VoiceUiState
} from "./live-events";

type LiveSessionResponse = Readonly<{
  interactionId: string;
  authToken: string;
  model: string;
}>;

export type MediaTrackLike = {
  stop: () => void;
  enabled: boolean;
};

export type MediaStreamLike = {
  getTracks: () => MediaTrackLike[];
  getAudioTracks?: () => MediaTrackLike[];
};

export type LiveConnectionLike = {
  receive: () => AsyncIterable<unknown>;
  send?: (event: Readonly<Record<string, unknown>>) => Promise<void> | void;
  cancel: () => Promise<void>;
  detach: () => void | Promise<void>;
};

type GeminiLiveControllerDependencies = Readonly<{
  getUserMedia: () => Promise<MediaStreamLike>;
  requestSession: () => Promise<LiveSessionResponse>;
  connect: (
    credentials: LiveSessionResponse,
    mediaStream: MediaStreamLike,
    audioElement: HTMLAudioElement | null
  ) => Promise<LiveConnectionLike>;
}>;

function errorMessage(error: unknown): string {
  if (error instanceof Error && (error.name === "NotAllowedError" || error.name === "SecurityError")) {
    return "Microphone permission was denied. Allow microphone access in your browser, then try again.";
  }

  if (error instanceof Error && error.message.trim()) {
    return error.message;
  }

  return "The Gemini Live voice session could not start.";
}

function stopTracks(stream: MediaStreamLike | null): void {
  for (const track of stream?.getTracks() ?? []) {
    try {
      track.stop();
    } catch {
      // Continue releasing remaining tracks even if one browser track has closed.
    }
  }
}

export function createGeminiLiveController(dependencies: GeminiLiveControllerDependencies) {
  let snapshot: VoiceUiState = createInitialVoiceState();
  let mediaStream: MediaStreamLike | null = null;
  let connection: LiveConnectionLike | null = null;
  let attempt = 0;
  const listeners = new Set<() => void>();

  const getSnapshot = (): VoiceUiState => snapshot;

  const publish = (next: VoiceUiState): void => {
    snapshot = next;
    for (const listener of listeners) {
      listener();
    }
  };

  const subscribe = (listener: () => void): (() => void) => {
    listeners.add(listener);
    return () => listeners.delete(listener);
  };

  const releaseAfterFailure = (stream: MediaStreamLike, activeAttempt: number, error: unknown): void => {
    if (activeAttempt !== attempt || mediaStream !== stream) return;
    connection = null;
    mediaStream = null;
    stopTracks(stream);
    publish({
      ...snapshot,
      status: "error",
      error: errorMessage(error),
      muted: false,
      pendingAction: null
    });
  };

  const consumeEvents = async (
    activeConnection: LiveConnectionLike,
    activeAttempt: number,
    credentials: LiveSessionResponse,
    activeStream: MediaStreamLike,
    audioElement: HTMLAudioElement | null
  ): Promise<void> => {
    try {
      for await (const rawEvent of activeConnection.receive()) {
        if (connection !== activeConnection || attempt !== activeAttempt) {
          return;
        }

        const event = rawEvent as GeminiLiveEvent;

        if (event.event_type === "function_call") {
          const callId = typeof event.call_id === "string" ? event.call_id : "";
          const name = typeof event.name === "string" ? event.name : "";
          const action = parseLiveDesktopAction(event);

          if (!callId || !name || !activeConnection.send) {
            publish({
              ...snapshot,
              status: "error",
              error: "JARVIS received a Live tool request it could not safely answer.",
              pendingAction: null
            });
            continue;
          }

          if (!action || snapshot.pendingAction) {
            const reason = snapshot.pendingAction
              ? "Blocked by JARVIS: finish or cancel the current desktop confirmation first. Nothing was executed."
              : "Blocked by JARVIS: this Live action is not registered or has invalid arguments. Nothing was executed.";
            await activeConnection.send({
              event_type: "function_result",
              call_id: callId,
              name,
              is_error: true,
              result: { error: reason }
            });
            continue;
          }

          publish({ ...snapshot, status: "thinking", pendingAction: action, error: null });
          continue;
        }

        const nextState = reduceLiveEvent(snapshot, event);
        const providerFailure = event.event_type === "error"
          || (event.event_type === "interaction.status_update" && event.status === "failed");

        if (providerFailure) {
          try {
            await activeConnection.cancel();
          } catch {
            // Release local capture even if the remote session has already failed.
          }

          if (
            connection !== activeConnection ||
            activeAttempt !== attempt ||
            mediaStream !== activeStream
          ) {
            return;
          }

          connection = null;
          mediaStream = null;
          stopTracks(activeStream);
          publish({ ...nextState, muted: false, pendingAction: null });
          return;
        }

        publish(nextState);

        if (event.event_type === "interaction.requires_reconnection") {
          // The server asks this browser transport to reconnect. Keep the
          // microphone stream alive and resume the same interaction/token.
          await activeConnection.detach();

          if (connection === activeConnection) {
            connection = null;
          }
          if (activeAttempt !== attempt || mediaStream !== activeStream) {
            return;
          }

          publish({ ...snapshot, status: "connecting", error: null });
          const reconnected = await dependencies.connect(credentials, activeStream, audioElement);

          if (activeAttempt !== attempt || mediaStream !== activeStream) {
            await reconnected.cancel().catch(() => undefined);
            return;
          }

          connection = reconnected;
          void consumeEvents(
            reconnected,
            activeAttempt,
            credentials,
            activeStream,
            audioElement
          );
          return;
        }
      }

      if (connection === activeConnection && attempt === activeAttempt) {
        connection = null;
        if (mediaStream === activeStream) {
          mediaStream = null;
          stopTracks(activeStream);
        }

        if (snapshot.status !== "error") {
          publish({ ...snapshot, status: "disconnected", muted: false, pendingAction: null });
        }
      }
    } catch (error) {
      if (activeAttempt === attempt && mediaStream === activeStream) {
        try {
          await activeConnection.cancel();
        } catch {
          // Local microphone release remains mandatory after a network failure.
        }
        releaseAfterFailure(activeStream, activeAttempt, error);
      }
    }
  };

  const start = async (audioElement: HTMLAudioElement | null = null): Promise<void> => {
    if (
      snapshot.status === "requesting_permission" ||
      snapshot.status === "connecting" ||
      snapshot.status === "listening" ||
      snapshot.status === "thinking" ||
      snapshot.status === "speaking"
    ) {
      return;
    }

    const thisAttempt = ++attempt;
    publish({
      ...snapshot,
      status: "requesting_permission",
      transcript: "",
      transcriptSource: null,
      transcriptId: null,
      error: null,
      muted: false,
      pendingAction: null
    });

    let acquiredStream: MediaStreamLike | null = null;

    try {
      acquiredStream = await dependencies.getUserMedia();

      if (thisAttempt !== attempt) {
        stopTracks(acquiredStream);
        return;
      }

      mediaStream = acquiredStream;
      publish({ ...snapshot, status: "connecting", error: null });

      const credentials = await dependencies.requestSession();

      if (thisAttempt !== attempt) {
        stopTracks(acquiredStream);
        if (mediaStream === acquiredStream) {
          mediaStream = null;
        }
        return;
      }

      const createdConnection = await dependencies.connect(
        credentials,
        acquiredStream,
        audioElement
      );

      if (thisAttempt !== attempt) {
        await createdConnection.cancel().catch(() => undefined);
        stopTracks(acquiredStream);
        if (mediaStream === acquiredStream) {
          mediaStream = null;
        }
        return;
      }

      connection = createdConnection;
      void consumeEvents(
        createdConnection,
        thisAttempt,
        credentials,
        acquiredStream,
        audioElement
      );
    } catch (error) {
      if (thisAttempt === attempt) {
        if (mediaStream === acquiredStream) {
          mediaStream = null;
        }
        stopTracks(acquiredStream);
        publish({ ...snapshot, status: "error", error: errorMessage(error), muted: false });
      }
    }
  };

  const stop = async (): Promise<void> => {
    attempt += 1;
    const activeConnection = connection;
    const activeStream = mediaStream;
    connection = null;
    mediaStream = null;

    try {
      await activeConnection?.cancel();
    } catch {
      // The microphone still must be released if the remote session has already expired.
    } finally {
      stopTracks(activeStream);
      publish({ ...snapshot, status: "disconnected", muted: false, pendingAction: null });
    }
  };

  const respondToPendingAction = async (result: string, isError = false): Promise<void> => {
    const action = snapshot.pendingAction;
    const activeConnection = connection;
    if (!action) {
      throw new Error("There is no pending voice action to answer.");
    }
    if (!activeConnection || !activeConnection.send) {
      throw new Error("The Gemini Live connection is not available to return the action result.");
    }

    await activeConnection.send({
      event_type: "function_result",
      call_id: action.callId,
      name: action.name,
      is_error: isError,
      result: isError ? { error: result } : result
    });

    if (connection === activeConnection && snapshot.pendingAction?.callId === action.callId) {
      publish({ ...snapshot, pendingAction: null, status: "thinking", error: null });
    }
  };

  const setMuted = (muted: boolean): void => {
    const tracks = mediaStream?.getAudioTracks?.() ?? mediaStream?.getTracks() ?? [];
    for (const track of tracks) {
      track.enabled = !muted;
    }
    publish({ ...snapshot, muted });
  };

  const dispose = (): Promise<void> => stop();

  return {
    getSnapshot,
    subscribe,
    start,
    stop,
    setMuted,
    respondToPendingAction,
    dispose
  };
}

type GeminiLiveController = ReturnType<typeof createGeminiLiveController>;

async function requestLiveSession(): Promise<LiveSessionResponse> {
  const response = await fetch("/api/live/session", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: "{}",
    cache: "no-store"
  });

  const raw: unknown = await response.json().catch(() => null);
  const body = typeof raw === "object" && raw !== null && !Array.isArray(raw)
    ? raw as Record<string, unknown>
    : null;

  if (!response.ok) {
    throw new Error(typeof body?.error === "string"
      ? body.error
      : "Gemini Live could not start a voice session.");
  }

  if (
    typeof body?.interactionId !== "string" ||
    typeof body.authToken !== "string" ||
    typeof body.model !== "string"
  ) {
    throw new Error("The Gemini Live session response was incomplete.");
  }

  return {
    interactionId: body.interactionId,
    authToken: body.authToken,
    model: body.model
  };
}

/**
 * Starts browser WebRTC only after an explicit button press. The browser receives
 * an interaction-scoped token, never the permanent Gemini API key.
 */
export function useGeminiLive() {
  const controllerRef = useRef<GeminiLiveController | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  if (controllerRef.current === null) {
    controllerRef.current = createGeminiLiveController({
      getUserMedia: async () => {
        if (!navigator.mediaDevices?.getUserMedia) {
          throw new Error("Microphone access requires a secure browser context.");
        }

        return navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
            autoGainControl: true
          }
        });
      },
      requestSession: requestLiveSession,
      connect: async (credentials, mediaStream, audioElement) => {
        const client = new GoogleGenAI({
          apiKey: credentials.authToken,
          apiVersion: "v1beta"
        });
        const transport = new InteractionWebRTCTransport({
          mediaStream: mediaStream as MediaStream,
          audioElement: audioElement ?? undefined
        });

        const liveConnection = await client.interactions.connect(
          credentials.interactionId,
          createLiveConnectParameters(transport),
          { timeout_ms: 30_000 }
        );

        return liveConnection as unknown as LiveConnectionLike;
      }
    });
  }

  const controller = controllerRef.current;
  const snapshot = useSyncExternalStore(
    controller.subscribe,
    controller.getSnapshot,
    controller.getSnapshot
  );

  useEffect(() => () => {
    void controller.dispose();
  }, [controller]);

  const start = useCallback(() => controller.start(audioRef.current), [controller]);
  const stop = useCallback(() => controller.stop(), [controller]);
  const setMuted = useCallback((muted: boolean) => controller.setMuted(muted), [controller]);
  const respondToPendingAction = useCallback(
    (result: string, isError = false) => controller.respondToPendingAction(result, isError),
    [controller]
  );

  return {
    ...snapshot,
    audioRef,
    start,
    stop,
    setMuted,
    respondToPendingAction
  };
}
