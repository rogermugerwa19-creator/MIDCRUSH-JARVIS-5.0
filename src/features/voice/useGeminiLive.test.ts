"use client";

import { describe, expect, it, vi } from "vitest";
import { createGeminiLiveController } from "./useGeminiLive";

function fakeSession() {
  let finish: (() => void) | undefined;
  const receive = async function* () {
    yield { event_type: "interaction.connected" };
    await new Promise<void>((resolve) => {
      finish = resolve;
    });
  };

  return {
    receive,
    cancel: vi.fn(async () => {
      finish?.();
    }),
    detach: vi.fn()
  };
}

describe("Gemini Live controller lifecycle", () => {
  it("shows a recoverable microphone permission error without creating a remote session", async () => {
    const requestSession = vi.fn();
    const connect = vi.fn();
    const controller = createGeminiLiveController({
      getUserMedia: async () => {
        throw Object.assign(new Error("Permission denied"), { name: "NotAllowedError" });
      },
      requestSession: async requestSession,
      connect: async connect
    });

    await controller.start();

    expect(controller.getSnapshot().status).toBe("error");
    expect(controller.getSnapshot().error?.toLowerCase()).toContain("microphone");
    expect(requestSession).not.toHaveBeenCalled();
    expect(connect).not.toHaveBeenCalled();
  });

  it("cancels the Live session and releases every microphone track on stop", async () => {
    const stopTrack = vi.fn();
    const stream = {
      getTracks: () => [{ stop: stopTrack, enabled: true }]
    };
    const session = fakeSession();
    const controller = createGeminiLiveController({
      getUserMedia: async () => stream,
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => session
    });

    await controller.start();
    await controller.stop();

    expect(session.cancel).toHaveBeenCalledTimes(1);
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(controller.getSnapshot().status).toBe("disconnected");
  });

  it("mutes and unmutes microphone tracks without ending the session", async () => {
    const track = { stop: vi.fn(), enabled: true };
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({ getTracks: () => [track] }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => fakeSession()
    });

    await controller.start();
    controller.setMuted(true);
    expect(track.enabled).toBe(false);
    controller.setMuted(false);
    expect(track.enabled).toBe(true);
    expect(controller.getSnapshot().status).not.toBe("disconnected");

    await controller.stop();
  });

  it("releases the microphone when the controller is disposed", async () => {
    const stopTrack = vi.fn();
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({ getTracks: () => [{ stop: stopTrack, enabled: true }] }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => fakeSession()
    });

    await controller.start();
    await controller.dispose();

    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(controller.getSnapshot().status).toBe("disconnected");
  });

  it("reconnects the same interaction without releasing the microphone", async () => {
    const stopTrack = vi.fn();
    const track = { stop: stopTrack, enabled: true };
    const stream = { getTracks: () => [track] };
    const firstDetached = vi.fn();
    let finishSecondConnection: (() => void) | undefined;
    const secondCancelled = vi.fn(async () => {
      finishSecondConnection?.();
    });
    const receivedConnections: Array<{ credentials: unknown; stream: unknown }> = [];
    let notifyReconnect: (() => void) | undefined;
    const reconnectStarted = new Promise<void>((resolve) => {
      notifyReconnect = resolve;
    });
    let connectCount = 0;

    const firstConnection = {
      async *receive() {
        yield { event_type: "interaction.requires_reconnection" };
      },
      cancel: vi.fn(async () => undefined),
      detach: firstDetached
    };
    const secondConnection = {
      async *receive() {
        notifyReconnect?.();
        await new Promise<void>((resolve) => {
          finishSecondConnection = resolve;
        });
      },
      cancel: secondCancelled,
      detach: vi.fn()
    };

    const controller = createGeminiLiveController({
      getUserMedia: async () => stream,
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async (credentials, receivedStream) => {
        connectCount += 1;
        receivedConnections.push({ credentials, stream: receivedStream });
        if (connectCount === 1) return firstConnection;
        return secondConnection;
      }
    });

    await controller.start();
    await reconnectStarted;

    expect(firstDetached).toHaveBeenCalledTimes(1);
    expect(connectCount).toBe(2);
    expect(receivedConnections[1]?.credentials).toEqual(receivedConnections[0]?.credentials);
    expect(receivedConnections[1]?.stream).toBe(stream);
    expect(stopTrack).not.toHaveBeenCalled();
    expect(controller.getSnapshot().status).toBe("connecting");

    await controller.stop();
    expect(secondCancelled).toHaveBeenCalledTimes(1);
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it("cancels a provider-failed session and releases the microphone", async () => {
    const stopTrack = vi.fn();
    const cancel = vi.fn(async () => undefined);
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({
        getTracks: () => [{ stop: stopTrack, enabled: true }]
      }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => ({
        async *receive() {
          yield {
            event_type: "error",
            error: { code: "quota_exceeded", message: "Provider quota reached." }
          };
        },
        cancel,
        detach: vi.fn()
      })
    });

    await controller.start();
    await vi.waitFor(() => {
      expect(cancel).toHaveBeenCalledTimes(1);
      expect(stopTrack).toHaveBeenCalledTimes(1);
      expect(controller.getSnapshot().status).toBe("error");
    });
    await controller.dispose();
  });

  it("holds an allowlisted voice app request for confirmation and replies on the live session", async () => {
    let finish: (() => void) | undefined;
    const send = vi.fn(async (_event: unknown) => undefined);
    const connection = {
      async *receive() {
        yield {
          event_type: "function_call",
          call_id: "call_voice_notepad_123",
          name: "open_supported_app",
          arguments: { appId: "notepad" }
        };
        await new Promise<void>((resolve) => { finish = resolve; });
      },
      send,
      cancel: vi.fn(async () => { finish?.(); }),
      detach: vi.fn()
    };
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({ getTracks: () => [{ stop: vi.fn(), enabled: true }] }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => connection
    });

    await controller.start();
    await vi.waitFor(() => {
      expect(controller.getSnapshot().pendingAction?.callId).toBe("call_voice_notepad_123");
    });
    expect(send).not.toHaveBeenCalled();

    await controller.respondToPendingAction("Notepad was opened successfully.");

    expect(send).toHaveBeenCalledWith({
      event_type: "function_result",
      call_id: "call_voice_notepad_123",
      name: "open_supported_app",
      is_error: false,
      result: "Notepad was opened successfully."
    });
    expect(controller.getSnapshot().pendingAction).toBeNull();
    await controller.stop();
  });

  it("automatically rejects an unsupported Live function call without executing it", async () => {
    let finish: (() => void) | undefined;
    const send = vi.fn(async (_event: unknown) => undefined);
    const connection = {
      async *receive() {
        yield {
          event_type: "function_call",
          call_id: "call_voice_shell_123",
          name: "run_powershell",
          arguments: { command: "calc.exe" }
        };
        await new Promise<void>((resolve) => { finish = resolve; });
      },
      send,
      cancel: vi.fn(async () => { finish?.(); }),
      detach: vi.fn()
    };
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({ getTracks: () => [{ stop: vi.fn(), enabled: true }] }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => connection
    });

    await controller.start();
    await vi.waitFor(() => {
      expect(send).toHaveBeenCalledTimes(1);
    });

    expect(controller.getSnapshot().pendingAction).toBeNull();
    expect(send).toHaveBeenCalledWith({
      event_type: "function_result",
      call_id: "call_voice_shell_123",
      name: "run_powershell",
      is_error: true,
      result: { error: "Blocked by JARVIS: this Live action is not registered. Nothing was executed." }
    });
    await controller.stop();
  });


  it("clears an unconfirmed desktop action when the Live receive stream fails", async () => {
    const stopTrack = vi.fn();
    const cancel = vi.fn(async () => undefined);
    const controller = createGeminiLiveController({
      getUserMedia: async () => ({ getTracks: () => [{ stop: stopTrack, enabled: true }] }),
      requestSession: async () => ({
        interactionId: "live_interaction_123",
        authToken: "temporary-token",
        model: "gemini-live-1"
      }),
      connect: async () => ({
        async *receive() {
          yield {
            event_type: "function_call",
            call_id: "call_voice_notepad_456",
            name: "open_supported_app",
            args: { appId: "notepad" }
          };
          throw new Error("Connection lost after function call.");
        },
        send: vi.fn(async () => undefined),
        cancel,
        detach: vi.fn()
      })
    });

    await controller.start();
    await vi.waitFor(() => {
      expect(controller.getSnapshot().status).toBe("error");
    });

    expect(controller.getSnapshot().pendingAction).toBeNull();
    expect(controller.getSnapshot().error).toContain("Connection lost");
    expect(cancel).toHaveBeenCalledTimes(1);
    expect(stopTrack).toHaveBeenCalledTimes(1);
    await controller.dispose();
  });

});

