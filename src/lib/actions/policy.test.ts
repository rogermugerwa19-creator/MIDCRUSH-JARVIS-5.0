import { describe, expect, it } from "vitest";
import { classifyActionRisk, isActionAllowed } from "./policy";

describe("JARVIS action policy", () => {
  it("classifies registered read-only actions as read", () => {
    expect(classifyActionRisk("list_supported_apps")).toBe("read");
    expect(classifyActionRisk("get_system_status")).toBe("read");
  });

  it("classifies opening an allowlisted app as low risk", () => {
    expect(classifyActionRisk("open_supported_app")).toBe("low");
  });

  it("requires explicit approval for sensitive registered actions", () => {
    expect(classifyActionRisk("send_message")).toBe("sensitive");
    expect(isActionAllowed("send_message", false)).toBe(false);
    expect(isActionAllowed("send_message", true)).toBe(true);
  });

  it("never allows an unknown action, even when approval is claimed", () => {
    expect(classifyActionRisk("run_powershell")).toBe("unknown");
    expect(isActionAllowed("run_powershell", true)).toBe(false);
  });

  it("allows registered read and low-risk actions without extra approval", () => {
    expect(isActionAllowed("list_supported_apps", false)).toBe(true);
    expect(isActionAllowed("open_supported_app", false)).toBe(true);
  });
});
