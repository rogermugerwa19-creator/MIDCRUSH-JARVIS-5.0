import { describe, expect, it } from "vitest";
import { createInitialVoiceState, reduceLiveEvent } from "./live-events";

describe("Gemini Live event state", () => {
  it("moves from standby to listening when WebRTC connects", () => {
    const state = reduceLiveEvent(
      createInitialVoiceState(),
      { event_type: "interaction.connected" }
    );

    expect(state.status).toBe("listening");
    expect(state.error).toBeNull();
  });

  it("keeps user and model transcripts separate and appends transcript deltas", () => {
    let state = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "output.transcript.start",
      source: "user",
      transcript_id: "user-1"
    });
    state = reduceLiveEvent(state, {
      event_type: "output.transcript.delta",
      source: "user",
      transcript_id: "user-1",
      text: "Hello "
    });
    state = reduceLiveEvent(state, {
      event_type: "output.transcript.delta",
      source: "user",
      transcript_id: "user-1",
      text: "JARVIS."
    });

    expect(state.status).toBe("listening");
    expect(state.transcript).toBe("Hello JARVIS.");
    expect(state.transcriptSource).toBe("user");

    state = reduceLiveEvent(state, {
      event_type: "output.transcript.start",
      source: "model",
      transcript_id: "model-1"
    });
    state = reduceLiveEvent(state, {
      event_type: "output.transcript.delta",
      source: "model",
      transcript_id: "model-1",
      text: "Hello. How can I help?"
    });

    expect(state.status).toBe("speaking");
    expect(state.transcript).toBe("Hello. How can I help?");
    expect(state.transcriptSource).toBe("model");
  });

  it("maps audio and turn status events to the matching orb states", () => {
    let state = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "interaction.status_update",
      status: "in_progress"
    });
    expect(state.status).toBe("thinking");

    state = reduceLiveEvent(state, { event_type: "output.audio.start" });
    expect(state.status).toBe("speaking");

    state = reduceLiveEvent(state, { event_type: "output.interrupted" });
    expect(state.status).toBe("listening");

    state = reduceLiveEvent(state, {
      event_type: "interaction.status_update",
      status: "idle"
    });
    expect(state.status).toBe("listening");
  });

  it("exposes a recoverable error state for expired tokens and network failures", () => {
    const state = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "error",
      error: { code: "unauthenticated", message: "Token expired" }
    });

    expect(state.status).toBe("error");
    expect(state.error).toContain("unauthenticated");
  });

  it("moves to connecting for reconnection and to disconnected only for terminal events", () => {
    const reconnecting = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "interaction.requires_reconnection"
    });
    expect(reconnecting.status).toBe("connecting");

    for (const event_type of ["interaction.completed", "interaction.cancelled"]) {
      const state = reduceLiveEvent(createInitialVoiceState(), { event_type });
      expect(state.status).toBe("disconnected");
    }
  });

  it("exposes a validated allowlisted desktop action from a Live function call for confirmation", () => {
    const state = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "function_call",
      call_id: "call_voice_notepad_123",
      name: "open_supported_app",
      arguments: { appId: "notepad" }
    });

    expect(state.pendingAction).toEqual({
      callId: "call_voice_notepad_123",
      name: "open_supported_app",
      arguments: { appId: "notepad" }
    });
    expect(state.status).toBe("thinking");
  });

  it("does not expose unsupported app function calls as pending actions", () => {
    const state = reduceLiveEvent(createInitialVoiceState(), {
      event_type: "function_call",
      call_id: "call_voice_unsupported_123",
      name: "open_supported_app",
      arguments: { appId: "powershell" }
    });

    expect(state.pendingAction).toBeNull();
  });

  it("ignores unknown SDK events without breaking the session state", () => {
    const initial = createInitialVoiceState();
    const state = reduceLiveEvent(initial, {
      event_type: "future.event.from.sdk"
    });

    expect(state).toEqual(initial);
  });
});
