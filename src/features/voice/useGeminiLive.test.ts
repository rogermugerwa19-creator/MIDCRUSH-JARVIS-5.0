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
    })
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

});
