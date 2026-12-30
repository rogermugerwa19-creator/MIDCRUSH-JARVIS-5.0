import { describe, expect, it, vi } from "vitest";
import { performConfirmedVoiceDesktopAction } from "./voice-desktop-action";

describe("confirmed Gemini Live desktop action", () => {
  it("records the app launch as completed even when the Live reply cannot be sent", async () => {
    const respond = vi.fn(async () => {
      throw new Error("Live connection closed.");
    });
    const open = vi.fn(async () => ({
      appId: "notepad" as const,
      status: "started" as const
    }));

    const result = await performConfirmedVoiceDesktopAction({
      appId: "notepad",
      token: "paired-token",
      openApp: open,
      respond
    });

    expect(open).toHaveBeenCalledWith({ appId: "notepad", token: "paired-token" });
    expect(respond).toHaveBeenCalledWith("Notepad was opened successfully.", false);
    expect(result).toEqual({
      status: "completed",
      message: "Notepad was opened successfully.",
      replyError: "Live connection closed."
    });
  });

  it("reports the desktop failure back to Gemini and keeps the task failed", async () => {
    const respond = vi.fn(async () => undefined);
    const open = vi.fn(async () => {
      throw new Error("Companion unavailable.");
    });

    const result = await performConfirmedVoiceDesktopAction({
      appId: "calculator",
      token: "paired-token",
      openApp: open,
      respond
    });

    expect(respond).toHaveBeenCalledWith(
      "The Windows companion could not open Calculator: Companion unavailable.",
      true
    );
    expect(result).toEqual({
      status: "failed",
      message: "The Windows companion could not open Calculator: Companion unavailable."
    });
  });

  it("keeps the app failure result if Gemini cannot receive that error", async () => {
    const respond = vi.fn(async () => {
      throw new Error("Voice channel unavailable.");
    });
    const open = vi.fn(async () => {
      throw new Error("Windows rejected the request.");
    });

    const result = await performConfirmedVoiceDesktopAction({
      appId: "browser",
      token: "paired-token",
      openApp: open,
      respond
    });

    expect(result).toEqual({
      status: "failed",
      message: "The Windows companion could not open your default browser: Windows rejected the request.",
      replyError: "Voice channel unavailable."
    });
  });
});
