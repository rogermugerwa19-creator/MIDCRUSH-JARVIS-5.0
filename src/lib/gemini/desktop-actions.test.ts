import { describe, expect, it } from "vitest";
import { classifyDesktopFunctionSteps } from "./desktop-actions";

describe("Gemini desktop function-call validation", () => {
  it("returns one pending action only for the registered Notepad app request", () => {
    const result = classifyDesktopFunctionSteps([{
      type: "function_call",
      id: "call_open_notepad_123",
      name: "open_supported_app",
      arguments: { appId: "notepad" }
    }]);

    expect(result.pendingActions).toEqual([{
      callId: "call_open_notepad_123",
      name: "open_supported_app",
      arguments: { appId: "notepad" }
    }]);
    expect(result.rejectedFunctionResults).toEqual([]);
  });

  it("blocks unregistered function names without producing an executable action", () => {
    const result = classifyDesktopFunctionSteps([{
      type: "function_call",
      id: "call_unknown_123",
      name: "run_powershell",
      arguments: { command: "calc.exe" }
    }]);

    expect(result.pendingActions).toEqual([]);
    expect(result.rejectedFunctionResults).toEqual([{
      name: "run_powershell",
      callId: "call_unknown_123",
      result: "Blocked by JARVIS: this action is not registered. Nothing was executed."
    }]);
  });

  it("blocks invalid app IDs and extra model-supplied arguments", () => {
    for (const args of [
      { appId: "powershell" },
      { appId: "notepad", command: "calc.exe" },
      { appId: "C:/Windows/System32/notepad.exe" }
    ]) {
      const result = classifyDesktopFunctionSteps([{
        type: "function_call",
        id: "call_invalid_123",
        name: "open_supported_app",
        arguments: args
      }]);

      expect(result.pendingActions).toEqual([]);
      expect(result.rejectedFunctionResults).toHaveLength(1);
      expect(result.rejectedFunctionResults[0]?.result).toContain("not in JARVIS's app allowlist");
    }
  });

  it("blocks an entire batch if Gemini returns more than one desktop call at once", () => {
    const result = classifyDesktopFunctionSteps([
      {
        type: "function_call",
        id: "call_first_123",
        name: "open_supported_app",
        arguments: { appId: "notepad" }
      },
      {
        type: "function_call",
        id: "call_second_123",
        name: "open_supported_app",
        arguments: { appId: "calculator" }
      }
    ]);

    expect(result.pendingActions).toEqual([]);
    expect(result.rejectedFunctionResults).toHaveLength(2);
    expect(result.rejectedFunctionResults.every((item) =>
      item.result === "Blocked by JARVIS: only one desktop action may be confirmed per request. Nothing was executed."
    )).toBe(true);
  });

  it("ignores non-function steps and returns no pending action", () => {
    const result = classifyDesktopFunctionSteps([
      { type: "message", text: "I can explain how to open Notepad." },
      { type: "reasoning", summary: "No action needed." }
    ]);

    expect(result.pendingActions).toEqual([]);
    expect(result.rejectedFunctionResults).toEqual([]);
  });
});
